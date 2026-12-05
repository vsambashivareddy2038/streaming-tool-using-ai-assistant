# Streaming Tool-Using AI Assistant

A conversational AI assistant built with Python, LangChain, and Groq's LLM API. It supports streaming responses, conversation history, structured outputs, and real Python tool execution.

## Features

- **Conversational memory:** Maintains conversation history across user interactions.
- **Streaming responses:** Displays generated responses incrementally.
- **Tool calling:** Integrates a calculator, local notes search, and date/time utility.
- **Input validation:** Uses Pydantic to validate model-generated tool arguments.
- **Parallel execution:** Executes independent tool calls concurrently.
- **Structured outputs:** Uses Pydantic schemas for validated classification results.
- **Reliability:** Implements retry handling, request timeouts, and error handling.
- **Monitoring:** Records token usage, latency, retries, tool calls, and estimated API cost.

## Technology Stack

- Python
- LangChain
- LangChain-Groq
- Groq API
- Pydantic
- Python-dotenv
- ThreadPoolExecutor

## Project Structure

```text
streaming-tool-using-ai-assistant/
├── app.py
├── tools.py
├── schemas.py
├── reliability.py
├── monitoring.py
├── notes/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/vsambashivareddy2038/streaming-tool-using-ai-assistant.git
   cd streaming-tool-using-ai-assistant
   ```

2. Create and activate a virtual environment.

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Create a `.env` file and configure your Groq API key:

   ```env
   GROQ_API_KEY=your_groq_api_key
   ```

5. Run the application:

   ```bash
   python app.py
   ```

## Available Tools

| Tool | Function |
|---|---|
| Calculator | Evaluates validated arithmetic expressions |
| Notes Search | Searches local study notes |
| Date and Time | Retrieves the computer's local date and time |

## Example Commands

```text
Calculate 25 * 4
Search my notes for supervised learning
What is the current date and time?
/classify Explain binary search
```

## Architecture

The application uses LangChain to orchestrate model interactions and tool execution. The LLM generates tool requests, the Python application validates and executes them, and the results are returned to the model for a final response.

## Scope

This project demonstrates LLM orchestration and software reliability without relying on Retrieval-Augmented Generation (RAG) or autonomous agents.

## Future Improvements

- Persistent conversation history using SQLite
- Additional external API integrations
- Improved timeout and execution isolation
- Streamlit user interface
- LangSmith tracing

## Author

V Samba Shiva Reddy

B.Tech – Computer Science and Engineering (AI & ML)