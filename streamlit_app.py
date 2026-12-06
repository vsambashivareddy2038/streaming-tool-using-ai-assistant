import os
import io
import time
import uuid
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st
from dotenv import load_dotenv
from supabase import create_client
from pypdf import PdfReader
from docx import Document
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

load_dotenv()
try:
    cloud_secrets = st.secrets
except Exception:
    cloud_secrets = {}
for key in ("GROQ_API_KEY", "SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY"):
    if key in cloud_secrets:
        os.environ[key] = str(cloud_secrets[key])

from app import (MODEL_NAME, MAX_TOOL_ROUNDS, prompt, stream_model_response,
                 classify_request, create_user_toolkit)
from limits import reserve_api_call, UsageLimitReached
from monitoring import record_usage

st.set_page_config(page_title="AI Study Assistant", page_icon="🤖", layout="wide")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")
BUCKET = "user-note-files"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def get_auth_client():
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        st.error("Set SUPABASE_URL and SUPABASE_ANON_KEY in your .env or Streamlit secrets.")
        st.stop()
    return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)


def authenticated_client():
    client = get_auth_client()
    access = st.session_state.get("access_token")
    refresh = st.session_state.get("refresh_token")
    if not access or not refresh:
        return None
    try:
        client.auth.set_session(access, refresh)
        return client
    except Exception:
        for key in ("access_token", "refresh_token", "user_id", "user_email"):
            st.session_state.pop(key, None)
        return None


def auth_screen():
    st.title("🤖 AI Study Assistant")
    st.caption("Sign in to access your private notes and chat history.")
    login_tab, signup_tab = st.tabs(["Login", "Create account"])
    client = get_auth_client()
    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Login", use_container_width=True)
        if submitted:
            try:
                result = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
                session = result.session
                user = result.user
                if not session:
                    st.error("Login did not return a session. Check your Supabase email-confirmation settings.")
                else:
                    st.session_state.access_token = session.access_token
                    st.session_state.refresh_token = session.refresh_token
                    st.session_state.user_id = user.id
                    st.session_state.user_email = user.email
                    st.session_state.active_chat_id = None
                    st.rerun()
            except Exception as error:
                st.error(f"Login failed: {error}")
    with signup_tab:
        with st.form("signup_form"):
            new_email = st.text_input("Email address", key="signup_email")
            new_password = st.text_input("Password (at least 8 characters)", type="password", key="signup_password")
            confirm = st.text_input("Confirm password", type="password")
            create = st.form_submit_button("Create account", use_container_width=True)
        if create:
            if new_password != confirm:
                st.error("The passwords do not match.")
            elif len(new_password) < 8:
                st.error("Use a password with at least 8 characters.")
            else:
                try:
                    result = client.auth.sign_up({"email": new_email.strip(), "password": new_password})
                    if result.session:
                        st.session_state.access_token = result.session.access_token
                        st.session_state.refresh_token = result.session.refresh_token
                        st.session_state.user_id = result.user.id
                        st.session_state.user_email = result.user.email
                        st.rerun()
                    else:
                        st.success("Account created. Check your email to confirm it, then log in.")
                except Exception as error:
                    st.error(f"Account creation failed: {error}")


def extract_upload(upload):
    raw = upload.getvalue()
    suffix = Path(upload.name).suffix.lower()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Each upload must be 10 MB or smaller.")
    if suffix == ".txt":
        text = raw.decode("utf-8", errors="replace")
    elif suffix == ".pdf":
        reader = PdfReader(io.BytesIO(raw))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif suffix == ".docx":
        document = Document(io.BytesIO(raw))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    else:
        raise ValueError("Only TXT, PDF and DOCX files are supported.")
    if not text.strip():
        raise ValueError("No readable text was found in this file. Scanned PDFs need OCR first.")
    return raw, text[:200000], suffix


def add_note(client, user_id, title, content, note_type="text", file_name=None, storage_path=None):
    return client.table("user_notes").insert({
        "user_id": user_id, "title": title.strip() or "Untitled note",
        "content": content, "note_type": note_type, "file_name": file_name,
        "storage_path": storage_path
    }).execute()


def delete_note(client, note):
    path = note.get("storage_path")
    if path:
        client.storage.from_(BUCKET).remove([path])
    client.table("user_notes").delete().eq("id", note["id"]).eq("user_id", st.session_state.user_id).execute()


def create_chat(client, user_id, title="New conversation"):
    result = client.table("chat_sessions").insert({"user_id": user_id, "title": title[:70]}).execute()
    return result.data[0]["id"]


def save_message(client, user_id, chat_id, role, content):
    client.table("chat_messages").insert({"session_id": chat_id, "user_id": user_id, "role": role, "content": content}).execute()
    client.table("chat_sessions").update({"updated_at": datetime.now().astimezone().isoformat()}).eq("id", chat_id).eq("user_id", user_id).execute()


def load_chat(client, chat_id, user_id):
    result = (client.table("chat_messages").select("role,content,created_at")
              .eq("session_id", chat_id).eq("user_id", user_id).order("created_at").execute())
    display, history = [], []
    for item in result.data or []:
        display.append({"role": item["role"], "content": item["content"], "tools": []})
        if item["role"] == "user":
            history.append(HumanMessage(content=item["content"]))
        elif item["role"] == "assistant":
            history.append(AIMessage(content=item["content"]))
    return display, history


def trim_history(history, max_turns=5):
    positions = [i for i, message in enumerate(history) if isinstance(message, HumanMessage)]
    return history[positions[-max_turns]:] if len(positions) > max_turns else history


client = authenticated_client()
if client is None:
    auth_screen()
    st.stop()

user_id = st.session_state.user_id
user_email = st.session_state.get("user_email", "")
model_with_tools, tool_registry = create_user_toolkit(client, user_id)

if "history" not in st.session_state: st.session_state.history = []
if "chat_display" not in st.session_state: st.session_state.chat_display = []
if "metrics" not in st.session_state: st.session_state.metrics = None
if "active_chat_id" not in st.session_state: st.session_state.active_chat_id = None

st.title("🤖 AI Study Assistant")
st.caption(f"Powered by Groq · {MODEL_NAME}")

with st.sidebar:
    st.subheader("Account")
    st.write(user_email)
    if st.button("Logout", use_container_width=True):
        try: client.auth.sign_out()
        except Exception: pass
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

    st.divider()
    st.subheader("Your conversations")
    if st.button("＋ New chat", use_container_width=True):
        st.session_state.active_chat_id = None
        st.session_state.history = []
        st.session_state.chat_display = []
        st.rerun()
    sessions = (client.table("chat_sessions").select("id,title,updated_at")
                .eq("user_id", user_id).order("updated_at", desc=True).limit(50).execute()).data or []
    for chat in sessions:
        c1, c2 = st.columns([4, 1])
        if c1.button(chat["title"] or "Conversation", key=f"open_{chat['id']}", use_container_width=True):
            st.session_state.active_chat_id = chat["id"]
            st.session_state.chat_display, st.session_state.history = load_chat(client, chat["id"], user_id)
            st.rerun()
        if c2.button("🗑", key=f"delchat_{chat['id']}", help="Delete this conversation"):
            client.table("chat_sessions").delete().eq("id", chat["id"]).eq("user_id", user_id).execute()
            if st.session_state.active_chat_id == chat["id"]:
                st.session_state.active_chat_id = None
                st.session_state.history = []
                st.session_state.chat_display = []
            st.rerun()

    st.divider()
    st.subheader("Private study notes")
    with st.form("manual_note_form"):
        note_title = st.text_input("Note title", max_chars=100)
        note_content = st.text_area("Write your notes", height=120)
        save = st.form_submit_button("Save note", use_container_width=True)
    if save:
        if not note_content.strip(): st.warning("Write some note content first.")
        else:
            add_note(client, user_id, note_title, note_content.strip())
            st.success("Your private note was saved.")
            st.rerun()

    uploads = st.file_uploader("Upload TXT, PDF or DOCX", type=["txt", "pdf", "docx"], accept_multiple_files=True)
    if st.button("Save uploaded files", use_container_width=True):
        if not uploads:
            st.warning("Choose at least one file.")
        else:
            for upload in uploads:
                try:
                    raw, extracted, suffix = extract_upload(upload)
                    safe_name = Path(upload.name).name
                    storage_path = f"{user_id}/{uuid.uuid4().hex}/{safe_name}"
                    client.storage.from_(BUCKET).upload(storage_path, raw, {"content-type": upload.type or "application/octet-stream", "upsert": "false"})
                    try:
                        add_note(client, user_id, safe_name, extracted, "document", safe_name, storage_path)
                    except Exception:
                        client.storage.from_(BUCKET).remove([storage_path])
                        raise
                    st.success(f"Saved {safe_name}")
                except Exception as error:
                    st.error(f"Could not save {upload.name}: {error}")
            st.rerun()

    notes = (client.table("user_notes").select("id,title,note_type,file_name,storage_path,created_at")
             .eq("user_id", user_id).order("created_at", desc=True).limit(100).execute()).data or []
    with st.expander(f"View / delete saved notes ({len(notes)})"):
        if not notes: st.caption("No notes saved yet.")
        for note in notes:
            left, right = st.columns([4, 1])
            left.write(f"**{note['title']}**")
            left.caption(f"{note['note_type']} · {note.get('created_at','')[:10]}")
            if right.button("Delete", key=f"delnote_{note['id']}"):
                try:
                    delete_note(client, note)
                    st.success("Note deleted.")
                    st.rerun()
                except Exception as error: st.error(f"Could not delete note: {error}")

    st.divider()
    st.subheader("Usage protection")
    st.caption("10 model calls per browser session · 30 globally per day. Retries and classification calls count.")
    st.write("**Available tools**")
    st.write("🧮 Calculator · 📚 Private note search · 🕒 Date and time")
    classification_question = st.text_input("Question to classify", max_chars=1000)
    if st.button("Classify question"):
        if not classification_question.strip(): st.warning("Enter a question first.")
        else:
            try:
                result = classify_request(classification_question, reserve_call=lambda: reserve_api_call(st.session_state))
                st.json(result.model_dump())
            except Exception as error: st.error(f"Classification failed: {error}")

# Render stored conversation
for message in st.session_state.chat_display:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("tools"):
            st.caption("Tools used: " + ", ".join(message["tools"]))

user_input = st.chat_input("Ask your study assistant...")
if user_input:
    if len(user_input) > 1000:
        st.warning("Please keep your question within 1,000 characters.")
    elif not user_input.strip():
        st.warning("Please enter a question.")
    else:
        if not st.session_state.active_chat_id:
            st.session_state.active_chat_id = create_chat(client, user_id, user_input[:70])
        chat_id = st.session_state.active_chat_id
        save_message(client, user_id, chat_id, "user", user_input)
        st.session_state.chat_display.append({"role": "user", "content": user_input, "tools": []})
        with st.chat_message("user"): st.markdown(user_input)

        formatted = prompt.invoke({"history": st.session_state.history})
        messages = list(formatted.messages) + [HumanMessage(content=user_input)]
        request_start = time.perf_counter()
        total_retries = total_tool_calls = 0
        used_tools = []
        total_usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        final_text = ""
        with st.chat_message("assistant"):
            response_placeholder = st.empty()
            status = st.status("Thinking...", expanded=True)
            try:
                for round_number in range(MAX_TOOL_ROUNDS + 1):
                    response, retries = stream_model_response(
                        messages, response_placeholder,
                        reserve_call=lambda: reserve_api_call(st.session_state),
                        model_with_tools=model_with_tools
                    )
                    total_retries += retries
                    usage = response.usage_metadata or {}
                    for key in total_usage: total_usage[key] += usage.get(key, 0)
                    messages.append(response)
                    if not response.tool_calls:
                        final_text = response.text or ""
                        break
                    if round_number == MAX_TOOL_ROUNDS:
                        final_text = "I reached the maximum tool-round limit. Please simplify your request and try again."
                        response_placeholder.markdown(final_text)
                        break
                    calls = response.tool_calls
                    total_tool_calls += len(calls)
                    for call, result in zip(calls, [None] * len(calls)):
                        used_tools.append(call["name"])
                    results = []
                    for call in calls:
                        selected = tool_registry.get(call["name"])
                        if selected is None:
                            result = "Tool is not available."
                        else:
                            try:
                                validated = selected.args_schema.model_validate(call["args"])
                                result = str(selected.invoke(validated.model_dump()))
                            except Exception as error:
                                result = f"Tool execution failed: {error}"
                        results.append(result)
                        messages.append(ToolMessage(content=result, tool_call_id=call["id"], name=call["name"]))
                status.update(label="Completed", state="complete", expanded=False)
                st.session_state.history = trim_history(messages[1:])
                if final_text.strip():
                    save_message(client, user_id, chat_id, "assistant", final_text)
                    st.session_state.chat_display.append({"role": "assistant", "content": final_text, "tools": used_tools})
            except UsageLimitReached as error:
                status.update(label="Daily usage limit reached", state="error")
                st.warning(str(error))
            except Exception as error:
                status.update(label="Request failed", state="error")
                st.error(f"Something went wrong: {error}")
            finally:
                latency = time.perf_counter() - request_start
                record_usage(model=MODEL_NAME, usage=total_usage, latency=latency, retries=total_retries, tool_calls=total_tool_calls)
                st.session_state.metrics = {"latency": round(latency, 2), "retries": total_retries,
                    "tool_calls": total_tool_calls, "input_tokens": total_usage["input_tokens"],
                    "output_tokens": total_usage["output_tokens"]}

if st.session_state.metrics:
    st.divider()
    st.subheader("Latest request metrics")
    m = st.session_state.metrics
    cols = st.columns(4)
    cols[0].metric("Latency", f"{m['latency']} sec")
    cols[1].metric("Tool calls", m["tool_calls"])
    cols[2].metric("Input tokens", m["input_tokens"])
    cols[3].metric("Output tokens", m["output_tokens"])
    st.caption(f"Retries: {m['retries']}")
