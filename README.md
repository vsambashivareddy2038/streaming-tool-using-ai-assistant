# AI Study Assistant – LLM Orchestration, Tool Calling & Document Retrieval

A full-stack AI Study Assistant built using **Python, LangChain, Groq, Streamlit, and Supabase**. It enables users to interact with an AI assistant, manage private study notes, upload documents, and retrieve relevant information automatically.

Powered by Groq's `openai/gpt-oss-120b` model, the application demonstrates practical LLM orchestration through streaming responses, tool calling, structured outputs, automatic document retrieval, persistent conversation history, authentication, and usage monitoring.

## Live Demo

🚀 **[Try AI Study Assistant](https://ai-study-assistant-tooll.streamlit.app/)**

**GitHub Repository:** [Streaming Tool-Using AI Assistant](https://github.com/vsambashivareddy2038/streaming-tool-using-ai-assistant)

## Features

### 1. AI Assistant & LLM Orchestration

- **Conversational AI:** Interact with an LLM through a conversational interface.
- **Streaming responses:** Display AI-generated responses incrementally.
- **Tool calling:** Execute Python tools through LangChain tool integration.
- **Automatic note retrieval:** Automatically search relevant saved notes and uploaded documents when answering educational questions.
- **Context-aware responses:** Generate answers using retrieved user-provided study materials.
- **Structured outputs:** Use Pydantic schemas to validate model-generated classification results.
- **Conversation history:** Maintain contextual conversations across interactions.

### 2. Authentication & User Data Management

- **User authentication:** Email/password signup and login using Supabase Auth.
- **Private study notes:** Create and save notes associated with individual user accounts.
- **Document uploads:** Upload TXT, PDF, and DOCX files.
- **Document text extraction:** Extract text from uploaded documents for searching and retrieval.
- **Private document storage:** Store uploaded files in Supabase Storage.
- **Persistent chat history:** Save and retrieve conversations across sessions.
- **Note management:** View and delete individual saved notes.
- **Conversation management:** Maintain separate chat sessions and delete saved conversations.
- **User-level data isolation:** Use Supabase Row Level Security (RLS) to restrict access to individual users' data.

### 3. Reliability & Monitoring

- **Input validation:** Validate tool arguments and structured outputs.
- **Parallel execution:** Execute independent tool calls concurrently where applicable.
- **Retry handling:** Retry supported transient API failures.
- **Request timeouts:** Configure model request timeouts.
- **Usage protection:** Enforce daily API usage limits.
- **Request monitoring:** Track latency, token usage, retries, and tool calls.
- **Error handling:** Handle API, authentication, and application errors.

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| LLM | Groq – `openai/gpt-oss-120b` |
| LLM Orchestration | LangChain |
| LLM Integration | LangChain-Groq |
| Frontend | Streamlit |
| Authentication | Supabase Auth |
| Database | Supabase (PostgreSQL) |
| File Storage | Supabase Storage |
| Data Validation | Pydantic |
| Document Processing | pypdf, python-docx |
| Environment Management | Python-dotenv |
| Parallel Execution | ThreadPoolExecutor |
| Deployment | Streamlit Community Cloud |
| Version Control | Git & GitHub |

## Project Structure

```text
level2capstone/
│
├── .streamlit/
│   └── secrets.toml          # Local secrets (not committed)
│
├── app.py                    # LLM orchestration and streaming
├── streamlit_app.py          # Streamlit application and authentication
├── tools.py                  # Calculator, note search and other tools
├── limits.py                 # API usage limits and quota management
├── schemas.py                # Pydantic schemas
├── reliability.py            # Retry and error handling
├── monitoring.py             # Usage and performance monitoring
│
├── supabase_setup.sql        # Database and security setup
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variable template
├── .gitignore
└── README.md
```

### File Responsibilities

| File | Responsibility |
|---|---|
| `app.py` | LLM initialization, prompts, classification, streaming, and orchestration |
| `streamlit_app.py` | Streamlit interface, authentication, notes, uploads, and chat management |
| `tools.py` | Calculator, note search, date/time, and tool registry |
| `limits.py` | API usage limits and Supabase quota management |
| `schemas.py` | Pydantic models and structured output schemas |
| `reliability.py` | Retry logic and error handling |
| `monitoring.py` | Token usage, latency, retries, and request metrics |
| `supabase_setup.sql` | Database tables, RLS policies, and storage configuration |

## Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/vsambashivareddy2038/streaming-tool-using-ai-assistant.git

cd streaming-tool-using-ai-assistant
```

### 2. Create and Activate a Virtual Environment

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a reference.

```env
GROQ_API_KEY=your_groq_api_key

SUPABASE_URL=your_supabase_project_url

SUPABASE_ANON_KEY=your_supabase_publishable_or_anon_key

SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key
```

**Important:**

- Obtain your Groq API key from the Groq developer platform.
- Obtain your Supabase URL and publishable/anon key from your Supabase project settings.
- The service role key is used only for privileged server-side quota operations.
- Never expose the service role key or commit your `.env` file to GitHub.

### 5. Configure Supabase

1. Create a Supabase project.
2. Open the Supabase SQL Editor.
3. Execute the SQL statements from `supabase_setup.sql`.
4. Configure email/password authentication.
5. Configure the required private storage bucket.
6. Ensure Row Level Security (RLS) policies are enabled and correctly configured.

The database setup provides the required tables and security policies for private user notes, chat sessions, chat messages, and uploaded documents.

For production email authentication, configure a custom SMTP provider in Supabase.

### 6. Run the Application

Start the Streamlit application:

```bash
streamlit run streamlit_app.py
```

Open the local URL displayed in your terminal, usually:

```text
http://localhost:8501
```

## Available Tools

| Tool | Function |
|---|---|
| Calculator | Evaluates validated mathematical expressions |
| Notes Search | Searches the authenticated user's private notes and uploaded documents |
| Date and Time | Retrieves the computer's local date and time |

The assistant determines when note retrieval is relevant and automatically invokes the search tool for suitable educational questions.

Users do not need to explicitly request a note search every time.

## Document Upload Support

Users can upload:

- `.txt` – Plain text documents
- `.pdf` – PDF documents
- `.docx` – Microsoft Word documents

The application extracts document text and associates it with the authenticated user's account.

The extracted content can subsequently be retrieved to answer questions, explain concepts, compare topics, and summarize study materials.

## Example Interactions

```text
Explain Python decorators.

Summarize my uploaded Deloitte document.

Compare supervised and unsupervised learning.

Explain Random Forest using my study notes.

Calculate 125 * 48.

What is the current date and time?
```

## Application Architecture

The application follows an LLM orchestration workflow:

1. The user sends a question through the Streamlit interface.
2. The application maintains the user's conversation history.
3. The LLM processes the request and determines whether a tool is required.
4. Relevant private notes and uploaded documents are retrieved when necessary.
5. Python tools execute the requested operations.
6. Tool results are returned to the LLM.
7. The assistant generates a final response using the available context.
8. Conversations and user data are persisted in Supabase.
9. Request metrics are recorded for monitoring and usage protection.

### Security

- Supabase Auth handles user authentication.
- Row Level Security restricts access to each user's own records.
- Uploaded files are stored in private Supabase Storage.
- User-specific data is accessed through authenticated Supabase clients.
- Sensitive API keys are maintained through environment variables or Streamlit secrets.
- The Supabase service role key is kept server-side and is never exposed to users.

## Deployment

The application is deployed using **Streamlit Community Cloud**.

**Live Application:** https://ai-study-assistant-tooll.streamlit.app/

Deployment configuration:

- GitHub repository: `streaming-tool-using-ai-assistant`
- Branch: `main`
- Main application file: `streamlit_app.py`
- Secrets: Configured through Streamlit Community Cloud.

## Future Improvements

- Semantic search using embeddings and vector databases.
- Advanced Retrieval-Augmented Generation (RAG) pipelines.
- Document chunking and similarity-based retrieval.
- Source citations for retrieved document passages.
- LangSmith tracing and evaluation.
- More advanced AI agent workflows.
- Improved document processing and scalability.

## Author

**V Samba Shiva Reddy**

B.Tech – Computer Science and Engineering (AI & ML)

- **GitHub:** [@vsambashivareddy2038](https://github.com/vsambashivareddy2038)
- **Live Project:** [AI Study Assistant](https://ai-study-assistant-tooll.streamlit.app/)
