import os
import tempfile
import uuid

import markdown
import streamlit as st
from agno.media import File, Image
from agno.agent import RunEvent

from src.agent import agent

st.set_page_config(
    page_title="Karachi Construction Regulations Assistant", layout="wide"
)
st.title("Karachi Construction Regulations Assistant (KBTPR 2002)")
st.caption(
    "Chat about the Karachi building regulations, or attach a drawing / PDF and it will be reviewed."
)

if "messages" not in st.session_state:
    st.session_state["messages"] = []
if "session_id" not in st.session_state:
    st.session_state["session_id"] = str(uuid.uuid4())

with st.sidebar:
    st.header("About")
    st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
    st.warning(
        "This is a pre-check, not a replacement for a licensed engineer or the authority's approval. "
        "The regulation text does not include recent amendments and some parts are incomplete. "
        "AI answers can be wrong: verify important numbers."
    )
    if st.button("New chat"):
        st.session_state["messages"] = []
        st.session_state["session_id"] = str(uuid.uuid4())
        st.rerun()


def to_html(report_text):
    """Turns the Markdown answer into a simple HTML page (tables included). Open it and use Print -> Save as PDF."""
    body = markdown.markdown(report_text, extensions=["tables"])
    css = (
        "body{font-family:Arial,sans-serif;max-width:900px;margin:30px auto;padding:0 16px;}"
        "table{border-collapse:collapse;width:100%;margin:12px 0;}"
        "th,td{border:1px solid #999;padding:6px 8px;text-align:left;vertical-align:top;}"
        "th{background:#eee;}h2{margin-top:28px;}"
    )
    note = "Pre-check only. Not a replacement for a licensed engineer or the authority's approval."
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Compliance report</title>"
        f"<style>{css}</style></head><body><h1>Compliance report (KBTPR 2002)</h1>{body}"
        f"<p><small>{note}</small></p></body></html>"
    )


def looks_like_error(text):
    return text.lstrip().startswith("{") and '"error"' in text


def explain_error(details):
    """One short, friendly sentence for the user. The technical details go only to the terminal."""
    print("Gemini error:", details[:1500])
    d = details.upper()
    if "RESOURCE_EXHAUSTED" in d or "429" in d:
        return "The AI service has reached its usage limit for now. Please try again later."
    if "UNAVAILABLE" in d or "503" in d:
        return "The AI service is busy right now. Please try again in a minute."
    return "Something went wrong while answering. Please try again."


def render_downloads(index, msg):
    if msg["role"] == "assistant" and "Overall result" in msg["content"]:
        c1, c2 = st.columns(2)
        c1.download_button(
            "Download report (HTML, then Print -> Save as PDF)",
            to_html(msg["content"]),
            file_name="report.html",
            mime="text/html",
            key=f"html_{index}",
        )
        c2.download_button(
            "Download report (Markdown)",
            msg["content"],
            file_name="report.md",
            key=f"md_{index}",
        )


def render_body(index, msg):
    for img in msg.get("images", []):
        st.image(img)
    if msg.get("file_name") and not msg.get("images"):
        st.caption("Attached: " + msg["file_name"])
    st.markdown(msg["content"])
    render_downloads(index, msg)


TOOL_TEXT = {
    "search_knowledge_base": "Searching the regulations...",
    "convert_to_markdown": "Reading the file...",
}


def prepare(text, upload):
    """Builds the message for the agent. An attached file is saved to a temporary path."""
    message, media, path = (
        text or "The user attached a file and wrote no message.",
        {},
        None,
    )
    if upload is not None:
        suffix = os.path.splitext(upload.name)[1].lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(upload.getvalue())
            path = tmp.name
        media = (
            {"files": [File(filepath=path)]}
            if suffix == ".pdf"
            else {"images": [Image(filepath=path)]}
        )
        message += f"\n\nThe uploaded file is at this path: {path}\nThe original file is also attached so you can look at it."
        if suffix == ".pdf":
            message += "\nUse the Docling tool to convert this file to Markdown first, and read the result."
    return message, media, path


def stream_answer(message, media, path, status, info):
    """Generator for st.write_stream: yields the answer piece by piece. Tool names and errors go into `info`."""
    started = False
    try:
        events = agent.run(
            message,
            session_id=st.session_state["session_id"],
            stream=True,
            stream_events=True,
            **media,
        )
        for ev in events:
            if ev.event == RunEvent.run_content:
                if isinstance(ev.content, str) and ev.content:
                    if not started and looks_like_error(ev.content):
                        info["error"] = ev.content
                        continue
                    if not started:
                        status.empty()
                        started = True
                    yield ev.content
            elif ev.event == RunEvent.tool_call_started:
                name = ev.tool.tool_name
                info["tools"].append(name)
                status.caption(TOOL_TEXT.get(name, "Working..."))
            elif ev.event == getattr(RunEvent, "run_error", None):
                info["error"] = str(ev.content)
    except Exception as e:
        info["error"] = str(e)
    finally:
        print("Tools used:", info["tools"])  # only in the terminal
        if path and os.path.exists(path):
            os.remove(path)
    """Returns (answer, tools_used, error). error is None when everything went well."""
    media, path = {}, None
    try:
        message = text or "The user attached a file and wrote no message."
        if upload is not None:
            suffix = os.path.splitext(upload.name)[1].lower()
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(upload.getvalue())
                path = tmp.name
            media = (
                {"files": [File(filepath=path)]}
                if suffix == ".pdf"
                else {"images": [Image(filepath=path)]}
            )
            message += f"\n\nThe uploaded file is at this path: {path}\nThe original file is also attached so you can look at it."
            message += "\nUse the Docling tool to convert this file to Markdown first, and read the result."
        response = agent.run(
            message, session_id=st.session_state["session_id"], **media
        )
        tools_used = [
            t.tool_name for t in (response.tools or []) if getattr(t, "tool_name", None)
        ]
        print("Tools used:", tools_used)  # only in the terminal
        content = response.content or ""
        if looks_like_error(content):
            return "", tools_used, content
        return content, tools_used, None
    except Exception as e:
        return "", [], str(e)
    finally:
        if path and os.path.exists(path):
            os.remove(path)


for i, m in enumerate(st.session_state["messages"]):
    with st.chat_message(m["role"]):
        render_body(i, m)

prompt = st.chat_input(
    "Ask a question, or attach a drawing / PDF",
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp", "pdf"],
)
if prompt:
    text = (prompt.text or "").strip()
    upload = prompt.files[0] if prompt.files else None
    user_msg = {
        "role": "user",
        "content": text or "(attached a file)",
        "images": [],
        "file_name": upload.name if upload else None,
    }
    if upload is not None and not upload.name.lower().endswith(".pdf"):
        user_msg["images"] = [upload.getvalue()]
    st.session_state["messages"].append(user_msg)
    with st.chat_message("user"):
        render_body(len(st.session_state["messages"]) - 1, user_msg)

        with st.chat_message("assistant"):
            status = st.empty()
        status.caption("Thinking...")
        info = {"tools": [], "error": None}
        message, media, path = prepare(text, upload)
        answer = st.write_stream(stream_answer(message, media, path, status, info))
        status.empty()
        if info["error"] or looks_like_error(answer or ""):
            st.error(explain_error(info["error"] or answer))
        elif not (answer or "").strip():
            st.error("No answer came back. Please try again.")
        else:
            reply = {"role": "assistant", "content": answer}
            st.session_state["messages"].append(reply)
            render_downloads(len(st.session_state["messages"]) - 1, reply)
