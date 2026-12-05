import os
import time
from concurrent.futures import ThreadPoolExecutor
import groq
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, ToolMessage
from tools import TOOLS, TOOL_REGISTRY
from reliability import is_retryable, retry_delay
from monitoring import record_usage
from schemas import RequestClassification


load_dotenv()

MODEL_NAME = "openai/gpt-oss-120b"
MAX_TOOL_ROUNDS = 4
MAX_RETRIES = 2
TOOL_TIMEOUT = 10

if not os.getenv("GROQ_API_KEY"):
    raise ValueError("GROQ_API_KEY is missing from .env")


llm = ChatGroq(
    model = MODEL_NAME,
    temperature= 0 ,
    timeout= 30,
    max_retries= 0
)


llm_with_tools = llm.bind_tools(TOOLS)

classifier = llm.with_structured_output(
    RequestClassification,
    method="json_schema",
    strict=True
)


def classify_request(question):
    return classifier.invoke(
        f"""
        Classify this student's question.

        Question: {question}

        Choose:
        calculation, notes, date_time, or general.

        Set requires_tool to true if a tool is needed.
        """
    )

    

prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        You are a helpful study and productivity assistant.

        Rules:
        1. Use the calculator for mathematical calculations.
        2. USe search_notes when the user asks about saved notes.
        3. Use get_local_datetime when the user asks for the current date or time.
        4. Do not invent tool results.
        5. Explain results clearly and simply.
        6. Never claim that a tool was used if it was not.
        7. Ask the user for clarification when required information is missing.
        """
    ),
    MessagesPlaceholder(variable_name="history")
])


def execute_one_tool(tool_call):
    name = tool_call["name"]
    args = tool_call["args"]

    if name not in TOOL_REGISTRY:
        return "Error: Tool is not available."

    selected_tool = TOOL_REGISTRY[name]

    try:
        validate_args = selected_tool.args_schema.model_validate(args)

        result = selected_tool.invoke(validate_args.model_dump())

        return str(result)

    except Exception as error:
        return f"Tool error: {type(error).__name__}: {error}"


def execute_tools(tool_calls):
    """
    Tool calls requested in the same model response are treated as independent. Execute them concurrently, then return results in the original tool-call order.
    """

    results = [None] * len(tool_calls)

    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            index: executor.submit(execute_one_tool, call)
            for index, call in enumerate(tool_calls)
        }

        for index, future in futures.items():
            try:
                results[index] = future.result(timeout=TOOL_TIMEOUT)

            except TimeoutError:
                future.cancel()
                results[index] = "Tool error: execution timed out."

            except Exception as error:
                results[index] = (
                    f"Tool error: {type(error).__name__}: {error}"
                )

    return results



def stream_model_response(messages):
    """
    Retry only if an error occurs befor any stream chunck arrives.
    Retrying after partial output could duplicate the response.
    """

    retries = 0

    while True:
        received_chunk = False
        full_response = None

        try:
            for chunk in llm_with_tools.stream(messages):
                received_chunk = True

                if full_response is None:
                    full_response = chunk
                else:
                    full_response += chunk


                if chunk.text:
                    print(chunk.text, end="", flush=True)

            return full_response, retries

        except Exception as error:
            if (
                is_retryable(error)
                and not received_chunk
                and retries < MAX_RETRIES
            ):
                delay = retry_delay(retries)
                retries += 1
                print(
                    f"\nTemporary API error. Retrying in {delay}s..."
                )
                time.sleep(delay)
                continue

            raise



def main():
    history = []
    print("Study Assistant is ready!")
    print("Type 'exit' to quit.\n")

    while True:
        user_input = input("\nYou: ").strip()

        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break

        if not user_input:
            continue


        if user_input.startswith("/classify "):
                question = user_input[len("/classify "):].strip()
        
                try:
                    result = classify_request(question)
                    print("\nClassification:")
                    print(result.model_dump_json(indent=2))
                except Exception as error:
                    print(f"Classification failed: {error}")
        
                continue
        

        # Create a prompt containing system instructions and history.
        formatted = prompt.invoke({"history": history})
        messages = list(formatted.messages)
        messages.append(HumanMessage(content=user_input))

        request_start = time.perf_counter()

        total_retries = 0
        total_tool_calls = 0
        total_usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0
        }

        print("\nAssistant: ", end="", flush=True)

        try:
            for round_number in range(MAX_TOOL_ROUNDS + 1):

                response, retries = stream_model_response(messages)
                total_retries += retries

                if response is None:
                    print("\nNo response received.")
                    break

                # Collect token usage if supplied by the provider.
                usage = response.usage_metadata or {}

                for key in total_usage:
                    total_usage[key] += usage.get(key, 0)

                # Preserve the assistant response in the conversation.
                messages.append(response)

                # No tools requested: the streamed answer is complete.
                if not response.tool_calls:
                    break

                # Stop if the model keeps requesting more tool rounds.
                if round_number == MAX_TOOL_ROUNDS:
                    print("\nTool-round limit reached.")
                    break

                tool_calls = response.tool_calls
                total_tool_calls += len(tool_calls)

                print(
                    f"\n[Executing {len(tool_calls)} tool(s)...]"
                )

                results = execute_tools(tool_calls)

                # Return every result with its matching tool-call ID.
                for tool_call, result in zip(tool_calls, results):
                    messages.append(
                        ToolMessage(
                            content=result,
                            tool_call_id=tool_call["id"],
                            name=tool_call["name"]
                        )
                    )

            # Keep the conversation for the next user message.
            history = messages[1:]

        except Exception as error:
            print(
                f"\n\nSorry, the request failed: "
                f"{type(error).__name__}: {error}"
            )

        finally:
            latency = time.perf_counter() - request_start

            record_usage(
                model=MODEL_NAME,
                usage=total_usage,
                latency=latency,
                retries=total_retries,
                tool_calls=total_tool_calls
            )


if __name__ == "__main__":
    main()