import os
import time
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, ToolMessage
from tools import TOOLS, TOOL_REGISTRY, calculate, get_local_datetime, create_user_search_notes_tool
from reliability import is_retryable, retry_delay
from monitoring import record_usage
from schemas import RequestClassification
from limits import UsageLimitReached

load_dotenv()
MODEL_NAME = "openai/gpt-oss-120b"
MAX_TOOL_ROUNDS = 4
MAX_RETRIES = 2
TOOL_TIMEOUT = 10

if not os.getenv("GROQ_API_KEY"):
    raise ValueError("GROQ_API_KEY is missing from .env")

llm = ChatGroq(model=MODEL_NAME, temperature=0, timeout=30, max_retries=0, max_tokens=400)
llm_with_tools = llm.bind_tools(TOOLS)
classifier = llm.with_structured_output(RequestClassification, method="json_schema", strict=True)


def create_user_toolkit(user_client, user_id):
    """Build tools whose notes-search capability is limited to one authenticated user."""
    private_search_tool = create_user_search_notes_tool(user_client, user_id)
    user_tools = [calculate, private_search_tool, get_local_datetime]
    return llm.bind_tools(user_tools), {item.name: item for item in user_tools}


def classify_request(question, reserve_call=None):
    if reserve_call is not None and not reserve_call():
        raise UsageLimitReached("Daily API usage limit reached.")
    return classifier.invoke(f"""Classify this student's question.
Question: {question}
Choose: calculation, notes, date_time, or general.
Set requires_tool to true if a tool is needed.""")


prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a helpful study and productivity assistant.
1. Use calculate for mathematical calculations.
2. Use search_notes when the user asks about their saved notes or uploaded documents.
3. Use get_local_datetime for the current date or time.
4. Do not invent tool results. Explain results clearly and simply.
5. Never claim a tool was used if it was not.
6. Ask for clarification when required information is missing.
7. Saved notes belong only to the currently signed-in user.

PERSONAL NOTES AND DOCUMENT RETRIEVAL RULES:

1. You have access to a search_notes tool that searches the
   authenticated user's saved notes and uploaded documents.

2. Whenever the user asks an educational question, asks for
   an explanation, summary, comparison, or information that
   could be answered using their saved notes or documents,
   automatically call search_notes before answering.

3. Do not ask the user to explicitly say "search my notes"
   or "search my uploaded documents".

4. Use the retrieved content as the primary source when
   answering questions about the user's materials.

5. If relevant information is found, answer using that
   information and explain it clearly.

6. If no relevant information is found, tell the user that
   the requested information was not found in their saved
   materials. You may then offer a general explanation,
   clearly distinguishing it from their notes.

7. Do not call search_notes for unrelated tasks such as
   greetings, creative writing, or general conversation.

8. Never retrieve another user's notes or documents.
"""),
    MessagesPlaceholder(variable_name="history")
])


def execute_one_tool(tool_call, tool_registry=None):
    registry = tool_registry or TOOL_REGISTRY
    selected_tool = registry.get(tool_call["name"])
    if selected_tool is None:
        return "Error: Tool is not available."
    try:
        validated = selected_tool.args_schema.model_validate(tool_call["args"])
        return str(selected_tool.invoke(validated.model_dump()))
    except Exception as error:
        return f"Tool error: {type(error).__name__}: {error}"


def execute_tools(tool_calls, tool_registry=None):
    results = [None] * len(tool_calls)
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {i: executor.submit(execute_one_tool, call, tool_registry) for i, call in enumerate(tool_calls)}
        for i, future in futures.items():
            try:
                results[i] = future.result(timeout=TOOL_TIMEOUT)
            except TimeoutError:
                future.cancel()
                results[i] = "Tool error: execution timed out."
            except Exception as error:
                results[i] = f"Tool error: {type(error).__name__}: {error}"
    return results


def stream_model_response(messages, response_placeholder=None, reserve_call=None, model_with_tools=None):
    selected_model = model_with_tools or llm_with_tools
    retries = 0
    while True:
        if reserve_call is not None and not reserve_call():
            raise UsageLimitReached("Daily API usage limit reached. Try again tomorrow.")
        received_chunk = False
        full_response = None
        streamed_text = ""
        try:
            for chunk in selected_model.stream(messages):
                received_chunk = True
                full_response = chunk if full_response is None else full_response + chunk
                if chunk.text:
                    streamed_text += chunk.text
                    if response_placeholder is not None:
                        response_placeholder.markdown(streamed_text + "▌")
                    else:
                        print(chunk.text, end="", flush=True)
            if response_placeholder is not None:
                response_placeholder.markdown(streamed_text)
            return full_response, retries
        except Exception as error:
            if is_retryable(error) and not received_chunk and retries < MAX_RETRIES:
                delay = retry_delay(retries)
                retries += 1
                if response_placeholder is not None:
                    response_placeholder.info(f"Temporary API issue. Retrying in {delay}s...")
                time.sleep(delay)
                continue
            raise


def main():
    history = []
    print("Study Assistant is ready! Type 'exit' to quit.\n")
    while True:
        user_input = input("\nYou: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if not user_input:
            continue
        if user_input.startswith("/classify "):
            try:
                result = classify_request(user_input[len("/classify "):].strip())
                print("\nClassification:\n", result.model_dump_json(indent=2))
            except Exception as error:
                print(f"Classification failed: {error}")
            continue
        formatted = prompt.invoke({"history": history})
        messages = list(formatted.messages) + [HumanMessage(content=user_input)]
        request_start = time.perf_counter()
        total_retries = total_tool_calls = 0
        total_usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        print("\nAssistant: ", end="", flush=True)
        try:
            for round_number in range(MAX_TOOL_ROUNDS + 1):
                response, retries = stream_model_response(messages)
                total_retries += retries
                if response is None:
                    print("\nNo response received.")
                    break
                usage = response.usage_metadata or {}
                for key in total_usage:
                    total_usage[key] += usage.get(key, 0)
                messages.append(response)
                if not response.tool_calls:
                    break
                if round_number == MAX_TOOL_ROUNDS:
                    print("\nTool-round limit reached.")
                    break
                tool_calls = response.tool_calls
                total_tool_calls += len(tool_calls)
                for call, result in zip(tool_calls, execute_tools(tool_calls)):
                    messages.append(ToolMessage(content=result, tool_call_id=call["id"], name=call["name"]))
            history = messages[1:]
        except Exception as error:
            print(f"\nRequest failed: {type(error).__name__}: {error}")
        finally:
            record_usage(model=MODEL_NAME, usage=total_usage, latency=time.perf_counter()-request_start,
                         retries=total_retries, tool_calls=total_tool_calls)


if __name__ == "__main__":
    main()
