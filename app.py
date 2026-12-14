"""
Karachi Construction Regulations Assistant (KBTPR 2002)

Is file ka kaam sirf screen (UI) banana hai. Asli AI kaam `src/agent.py` ka agent karta hai.

File ke hisse (upar se neeche):
  1. Settings        - naam, constants, theme (light/dark) CSS
  2. User            - guest / Google sign-in
  3. Helper functions - chat save/load, report download, error messages
  4. Agent se baat   - message tayyar karna aur jawab stream karna
  5. Sidebar         - sign in/out, new chat, purani chats, dark mode
  6. Main chat       - messages dikhana aur naya sawal handle karna
"""

import datetime
import os
import tempfile
import uuid

import markdown
import streamlit as st
from agno.agent import RunEvent
from agno.db.base import SessionType
from agno.media import File, Image

from src.agent import agent

# =====================================================================
# 1. SETTINGS
# =====================================================================
st.set_page_config(
    page_title="Karachi Construction Regulations Assistant",
    page_icon="🏗️",
    layout="wide",
)

TOOL_TEXT = {
    "search_knowledge_base": "Searching the regulations...",
    "convert_to_markdown": "Reading the file...",
}

# User ke message ke baad agent ko technical lines bheji jati hain.
MARKERS = [
    "\n\nThe uploaded file is at this path:",
    "\n\nThe image is attached so you can look at it.",
]

EXAMPLES = [
    "200 sq yd residential plot par front, side aur rear open space kitna chahiye?",
    "Mere 120 gaz plot par maximum kitni manzil bana sakte hain?",
    "What is the height limit near the Quaid-e-Azam Mausoleum?",
]


def theme_css(dark):
    """Layout ki CSS + light/dark rang. Dark mode toggle."""
    if dark:
        c = dict(
            bg="#0E1117",
            side="#161A23",
            text="#E6E6E6",
            card="#171B24",
            box="#1F2430",
            border="#3A4152",
        )
    else:
        c = dict(
            bg="#FFFFFF",
            side="#F4F6FA",
            text="#1F2937",
            card="#F4F6FA",
            box="#FFFFFF",
            border="#D0D5DD",
        )
    return """
    <style>
    /* layout */
    .block-container {padding-top: 3rem; max-width: 1050px;}
    [data-testid="stSidebar"] .stButton button {width: 100%%; text-align: left; justify-content: flex-start;}
    [data-testid="stChatMessage"] {border-radius: 10px;}

    /* rang */
    [data-testid="stApp"], [data-testid="stHeader"], [data-testid="stBottom"] > div {background: %(bg)s !important;}
    [data-testid="stSidebar"], [data-testid="stSidebar"] > div {background: %(side)s !important;}
    .stApp, .stApp p, .stApp li, .stApp label, .stApp span, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
    .stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stCaptionContainer"] {color: %(text)s !important;}
    .stButton button, .stDownloadButton button {background: %(box)s !important; color: %(text)s !important; border: 1px solid %(border)s !important;}
    .stButton button:hover, .stDownloadButton button:hover {border-color: #FF4B4B !important;}
    [data-testid="stChatMessage"] {background: %(card)s !important;}
    [data-testid="stChatInput"] > div {background: %(box)s !important; border-color: %(border)s !important;}
    [data-testid="stChatInput"] textarea {color: %(text)s !important;}
    [data-testid="stExpander"] details {background: %(box)s !important; border-color: %(border)s !important;}
    table, th, td {color: %(text)s !important; border-color: %(border)s !important;}
    th {background: %(box)s !important;}
    </style>
    """ % c


# =====================================================================
# 2. USER (guest ya Google sign-in)
# =====================================================================
def get_user():
    """Returns (user_id, naam, auth_on, logged_in).

    - secrets.toml mein [auth] nahi  -> ek local 'guest' user, chats save hoti hain
    - [auth] hai, sign-in nahi kiya  -> guest mode: chat chalti hai, chats save nahi dikhti
    - [auth] hai, sign-in kiya       -> Google user, chats email ke naam se save hoti hain
    """
    try:
        auth_on = "auth" in st.secrets
    except Exception:
        auth_on = False

    if not auth_on:
        return "guest", "Guest", False, False

    if getattr(st.user, "is_logged_in", False):
        return st.user.email, (st.user.name or st.user.email), True, True

    # Har guest ko apni alag id, taake guests ki chats mix na hon
    if "guest_id" not in st.session_state:
        st.session_state["guest_id"] = f"guest_{uuid.uuid4().hex[:8]}"
    return st.session_state["guest_id"], "Guest", True, False


user_id, user_name, auth_on, logged_in = get_user()
can_save = (
    logged_in or not auth_on
)  # guest (auth ke saath) ko chat history nahi dikhate

# Streamlit har click par poori file dobara chalata hai, isliye state yahan rakhte hain
st.session_state.setdefault("messages", [])  # screen par dikhne wali chat
st.session_state.setdefault("session_id", str(uuid.uuid4()))  # is chat ki database id


# =====================================================================
# 3. HELPER FUNCTIONS
# =====================================================================
def to_html(report_text):
    """Markdown jawab ko simple HTML page banata hai (Print -> Save as PDF ke liye)."""
    body = markdown.markdown(report_text, extensions=["tables"])
    css = (
        "body{font-family:Arial,sans-serif;max-width:900px;margin:30px auto;padding:0 16px;}"
        "table{border-collapse:collapse;width:100%;margin:12px 0;}"
        "th,td{border:1px solid #999;padding:6px 8px;text-align:left;vertical-align:top;}"
        "th{background:#eee;}h2{margin-top:28px;}"
    )
    today = datetime.date.today().isoformat()
    note = "Pre-check only. Not a replacement for a licensed engineer or the authority's approval."
    return (
        f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Compliance report</title>"
        f"<style>{css}</style></head><body><h1>Compliance report (KBTPR 2002)</h1>"
        f"<p><small>Date: {today}</small></p>{body}<p><small>{note}</small></p></body></html>"
    )


def looks_like_error(text):
    """Kabhi kabhi AI service error ko JSON text bana kar bhej deti hai. Ye usay pehchanta hai."""
    return text.lstrip().startswith("{") and '"error"' in text


def explain_error(details):
    """User ko ek chhoti friendly line. Technical detail sirf terminal mein print hoti hai."""
    print("Gemini error:", details[:1500])
    d = details.upper()
    if "RESOURCE_EXHAUSTED" in d or "429" in d:
        return "The AI service has reached its usage limit for now. Please try again later."
    if "UNAVAILABLE" in d or "503" in d:
        return "The AI service is busy right now. Please try again in a minute."
    return "Something went wrong while answering. Please try again."


def clean_user_text(content):
    """Database wale user message se technical lines hata deta hai. Returns (text, attachment_tha_ya_nahi)."""
    attached = False
    for marker in MARKERS:
        if marker in content:
            content = content.split(marker)[0]
            attached = True
    if content.strip() == "The user attached a file and wrote no message.":
        content = "(attached a file)"
    return content.strip(), attached


# ---------- chats: list / load / new ----------
def list_chats(uid):
    """Is user ki saved chats (naye pehle). Agno inhein SQLite database mein rakhta hai."""
    try:
        sessions = agent.db.get_sessions(user_id=uid, session_type=SessionType.AGENT)
    except Exception:
        return []

    def last_time(s):
        return getattr(s, "updated_at", None) or getattr(s, "created_at", None) or 0

    chats = []
    for s in sorted(sessions, key=last_time, reverse=True):
        name = (getattr(s, "session_data", None) or {}).get("session_name")
        if name:  # sirf wo chats jin ka naam set ho chuka hai
            chats.append({"id": s.session_id, "name": name})
    return chats[:30]


def load_chat(session_id):
    """Database se purani chat nikal kar screen par rakhta hai."""
    messages = []
    for m in agent.get_chat_history(session_id=session_id):
        content = m.content if isinstance(m.content, str) else ""
        if (
            getattr(m, "from_history", False)
            or m.role not in ("user", "assistant")
            or not content.strip()
        ):
            continue
        if m.role == "user":
            text, attached = clean_user_text(content)
            messages.append(
                {
                    "role": "user",
                    "content": text,
                    "images": [],
                    "file_name": "file" if attached else None,
                }
            )
        else:
            messages.append({"role": "assistant", "content": content})
    st.session_state["messages"] = messages
    st.session_state["session_id"] = session_id


def new_chat():
    st.session_state["messages"] = []
    st.session_state["session_id"] = str(uuid.uuid4())


# ---------- screen par message dikhana ----------
def render_downloads(index, msg):
    """Compliance report wale jawab ke neeche download buttons."""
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


def render_message(index, msg):
    """Ek message: images, attachment ka naam, text, aur download buttons."""
    for img in msg.get("images", []):
        st.image(img)
    if msg.get("file_name") and not msg.get("images"):
        st.caption("Attached: " + msg["file_name"])
    st.markdown(msg["content"])
    render_downloads(index, msg)


# =====================================================================
# 4. AGENT SE BAAT
# =====================================================================
def prepare(text, upload):
    """Agent ke liye message banata hai. Attach ki hui file ek temporary path par save hoti hai.
    Returns (message, media, temp_path)."""
    message = text or "The user attached a file and wrote no message."
    media, path = {}, None

    if upload is not None:
        suffix = os.path.splitext(upload.name)[1].lower()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(upload.getvalue())
            path = tmp.name

        if suffix == ".pdf":
            # PDF: model ko file bhi dete hain aur kehte hain pehle Docling se Markdown banao
            media = {"files": [File(filepath=path)]}
            message += (
                f"\n\nThe uploaded file is at this path: {path}"
                "\nThe original file is also attached so you can look at it."
                "\nUse the Docling tool to convert this file to Markdown first, and read the result."
            )
        else:
            # Image: model seedha dekh leta hai
            media = {"images": [Image(filepath=path)]}
            message += "\n\nThe image is attached so you can look at it."

    return message, media, path


def stream_answer(message, media, path, status, info):
    """Agent chalata hai aur jawab tukdon mein yield karta hai (st.write_stream isi ko dikhata hai).
    Tool ke naam aur errors `info` dictionary mein jama hote hain."""
    started = False
    try:
        events = agent.run(
            message,
            user_id=user_id,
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
                        status.empty()  # "Thinking..." hata do, jawab shuru ho gaya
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
        print("Tools used:", info["tools"])
        if path and os.path.exists(path):
            os.remove(path)  # temporary file saaf


# =====================================================================
# 5. SIDEBAR
# =====================================================================
with st.sidebar:
    # --- Sabse upar: naam + Sign in / Sign out ---
    if auth_on:
        left, right = st.columns([3, 2], vertical_alignment="center")
        left.markdown(f"👤 **{user_name}**")
        if logged_in:
            right.button("Sign out", on_click=st.logout, key="btn_signout")
        else:
            right.button("Sign in", on_click=st.login, key="btn_signin")
            st.caption("Guest mode: you can chat freely. Sign in to save your chats.")
        st.divider()

    # --- Nayi chat ---
    if st.button("➕ New chat", key="btn_new_chat"):
        new_chat()
        st.rerun()

    # --- Purani chats ---
    st.subheader("Your chats")
    if can_save:
        chats = list_chats(user_id)
        if not chats:
            st.caption("No saved chats yet.")
        for chat in chats:
            current = "> " if chat["id"] == st.session_state["session_id"] else ""
            if st.button(current + chat["name"], key=f"chat_{chat['id']}"):
                load_chat(chat["id"])
                st.rerun()
    else:
        st.caption("Sign in to keep a history of your chats.")

    st.divider()

    # --- Theme + About ---
    dark = st.toggle("🌙 Dark mode", key="dark_mode")

    with st.expander("About this tool"):
        st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
        st.warning(
            "This is a pre-check, not a replacement for a licensed engineer or the authority's approval. "
            "The regulation text does not include recent amendments and some parts are incomplete. "
            "AI answers can be wrong: verify important numbers."
        )

    st.markdown(theme_css(dark), unsafe_allow_html=True)  # toggle ke mutabiq rang lagao


# =====================================================================
# 6. MAIN CHAT
# =====================================================================
st.markdown(
    "<h2 style='margin-bottom:0'>Karachi Construction Regulations Assistant</h2>"
    "<p style='color:#64748B;margin-top:4px'>KBTPR 2002 | Ask questions, or attach a drawing / PDF for a compliance pre-check</p>",
    unsafe_allow_html=True,
)

# Ab tak ki saari messages dikhao
for i, m in enumerate(st.session_state["messages"]):
    with st.chat_message(m["role"]):
        render_message(i, m)

# Example button dabane par sawal "pending" mein rakha jata hai aur page dobara chalta hai
pending = st.session_state.pop("pending", None)

# Khali chat par welcome text + example buttons
if not st.session_state["messages"] and not pending:
    st.markdown("#### How can I help?")
    st.write(
        "Ask about the Karachi building regulations, or use the + button in the box below "
        "to attach a drawing or PDF for a review. Try one of these:"
    )
    for n, (col, example) in enumerate(zip(st.columns(len(EXAMPLES)), EXAMPLES)):
        if col.button(example, key=f"example_{n}"):
            st.session_state["pending"] = example
            st.rerun()

prompt = st.chat_input(
    "Ask a question, or attach a drawing / PDF",
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp", "pdf"],
)


def handle_question(text, upload):
    """Naya sawal: user ka message dikhao -> agent chalao -> jawab dikhao aur save karo."""
    # 1) User ka message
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
        render_message(len(st.session_state["messages"]) - 1, user_msg)

    # 2) Agent ka jawab (streaming)
    with st.chat_message("assistant"):
        status = st.empty()
        status.caption("Thinking...")
        info = {"tools": [], "error": None}

        message, media, path = prepare(text, upload)
        answer = st.write_stream(stream_answer(message, media, path, status, info))
        status.empty()

        # 3) Error ya khali jawab
        if info["error"] or looks_like_error(answer or ""):
            st.error(explain_error(info["error"] or answer))
            return
        if not (answer or "").strip():
            st.error("No answer came back. Please try again.")
            return

        # 4) Theek jawab: save karo aur download buttons dikhao
        reply = {"role": "assistant", "content": answer}
        st.session_state["messages"].append(reply)
        render_downloads(len(st.session_state["messages"]) - 1, reply)

        # 5) Pehle sawal-jawab ke baad chat ko naam do, taake sidebar mein nazar aaye
        if len(st.session_state["messages"]) == 2:
            title = (
                text[:40] if text else (f"Review: {upload.name}" if upload else "Chat")
            )
            try:
                agent.set_session_name(
                    session_id=st.session_state["session_id"], session_name=title
                )
            except Exception as e:
                print("Could not name the chat:", e)
            st.rerun()


if pending:
    handle_question(pending, None)
elif prompt:
    handle_question(
        (prompt.text or "").strip(), prompt.files[0] if prompt.files else None
    )
