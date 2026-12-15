"""
Karachi Construction Regulations Assistant (KBTPR 2002)

Is file ka kaam sirf screen (UI) banana hai. Asli AI kaam `src/agent.py` ka agent karta hai.

File ke hisse (upar se neeche):
  1. Settings        - constants aur theme (light/dark) CSS
  2. User            - guest / Google sign-in
  3. Helper functions - chat save/load, report parsing, download, error messages
  4. Agent se baat   - message tayyar karna aur jawab stream karna
  5. Sidebar         - brand, sign in/out, new chat, purani chats, dark mode
  6. Main chat       - welcome screen, messages, naya sawal handle karna
"""

import datetime
import re
from pathlib import Path
from time import sleep
import uuid
from html import escape

import markdown
import streamlit as st
from agno.agent import RunEvent
from agno.db.base import SessionType
from agno.db.in_memory import InMemoryDb
from agno.media import File, Image

from src.agent import agent as signed_in_agent
from src.agent import create_agent
from src.drawing_pdf import SelectedPdf, pdf_page_count, select_pdf_pages

# =====================================================================
# 1. SETTINGS
# =====================================================================
st.set_page_config(
    page_title="Karachi Construction Regulations Assistant",
    page_icon="🏗️",
    layout="wide",
)

# Agent tool ke naam -> user ko dikhne wala status text
TOOL_TEXT = {
    "search_knowledge_base": "Checking the regulations…",
}

# User ke message ke baad agent ko technical lines bheji jati hain. Purani chat dikhate waqt kaat dete hain.
MARKERS = [
    "\n\nThe uploaded file is at this path:",
    "\n\nThe image is attached so you can look at it.",
    "\n\nAttached drawing: ",
]

DRAWING_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
FILE_TYPES = tuple(suffix[1:] for suffix in DRAWING_MIME_TYPES)
EXAMPLES = (
    (
        "Setbacks",
        "200 sq yd residential plot par front, side aur rear open space kitna chahiye?",
    ),
    ("Floor limits", "Mere 120 gaz plot par maximum kitni manzil bana sakte hain?"),
    (
        "Height restrictions",
        "What is the height limit near the Quaid-e-Azam Mausoleum?",
    ),
)

# Report parsing
REPORT_HEADING = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$", re.M)
REPORT_RESULT = re.compile(
    r"(NOT COMPLIANT|COMPLIANT|INCOMPLETE)(?:\s*[-–—:]\s*(.+))?", re.I
)
RESULT_STYLES = {
    "COMPLIANT": ("Compliant", "pass"),
    "NOT COMPLIANT": ("Not compliant", "fail"),
    "INCOMPLETE": ("Incomplete", "incomplete"),
}
CHECK_ICONS = {"PASS": "✅ PASS", "FAIL": "❌ FAIL", "CANNOT CHECK": "⚠️ CANNOT CHECK"}

# Rang: (light, dark)
COLORS = {
    "page": ("#FCFBF7", "#111C18"),
    "sidebar": ("#F0F1EB", "#17231E"),
    "surface": ("#FFFFFF", "#1B2A23"),
    "ink": ("#222D27", "#EDF4EE"),
    "muted": ("#55675D", "#B8CABF"),
    "line": ("#D7DFD7", "#40564A"),
    "accent": ("#245D49", "#ADE5C8"),
    "tint": ("#E3EEE6", "#203C33"),
}


def theme_css(dark):
    """Poori app ki CSS. Light/dark rang sirf upar ke tokens se badalte hain."""
    tokens = "".join(
        f"--ui-{name}:{pair[1 if dark else 0]};" for name, pair in COLORS.items()
    )
    return "<style>.stApp {" + tokens + "}" + """
    /* CSS wale element ki khali jagah chhupao */
    [data-testid="stElementContainer"]:has(style) {display: none;}

    /* ---------- page, sidebar, text ---------- */
    .stApp {background: var(--ui-page); color: var(--ui-ink);}
    [data-testid="stAppViewContainer"], [data-testid="stHeader"], [data-testid="stBottom"] > div {
        background: var(--ui-page);
    }
    [data-testid="stSidebar"], [data-testid="stSidebarContent"] {background: var(--ui-sidebar);}
    [data-testid="stSidebar"] {border-right: 1px solid var(--ui-line);}
    [data-testid="stSidebarUserContent"] {padding-top: .65rem;}
    .block-container {max-width: 920px; padding-top: 3.5rem; padding-bottom: 2rem;}
    .stApp :is(h1, h2, h3, h4, label, p, li, summary),
    .stApp [data-testid="stMarkdownContainer"] {color: var(--ui-ink);}
    .stApp [data-testid="stCaptionContainer"] p {color: var(--ui-muted);}
    .stApp [data-testid="stMarkdownContainer"] a {color: var(--ui-accent);}

    /* ---------- buttons ---------- */
    .stApp button[data-testid*="stBaseButton"] {border-radius: .65rem; font-weight: 550;}
    .stApp button[data-testid*="stBaseButton-secondary"],
    .stApp button[data-testid*="stBaseButton-tertiary"] {color: var(--ui-ink); border-color: var(--ui-line);}
    .stApp button[data-testid*="stBaseButton-secondary"] {background: var(--ui-surface);}
    .stApp button[data-testid*="stBaseButton-primary"] {
        background: #245D49; border-color: #245D49; color: #FFFFFF;
    }
    .stApp button[data-testid*="stBaseButton-primary"] p {color: #FFFFFF;}
    .stApp button[data-testid*="stBaseButton-primary"]:hover {background: #194737; border-color: #194737;}
    .stApp button[data-testid*="stBaseButton-secondary"]:hover,
    .stApp button[data-testid*="stBaseButton-tertiary"]:hover {
        background: var(--ui-tint); border-color: var(--ui-accent);
    }
    .stApp button:focus-visible {outline: 2px solid var(--ui-accent); outline-offset: 2px;}

    /* ---------- inputs, uploader, expander ---------- */
    [data-testid="stChatInput"] > div {
        background: var(--ui-surface); border-color: var(--ui-line); border-radius: .9rem;
    }
    [data-testid="stChatInput"] :is([data-baseweb="textarea"], textarea) {
        background: transparent !important; color: var(--ui-ink);
    }
    [data-testid="stChatInput"] textarea::placeholder {color: var(--ui-muted);}
    [data-testid="stChatInput"] button {color: var(--ui-ink);}
    [data-testid="stBottomBlockContainer"] {max-width: 920px; margin-inline: auto;}
    [data-testid="stTextInput"] :is([data-baseweb="input"], [data-baseweb="base-input"], input) {
        background: var(--ui-surface) !important; color: var(--ui-ink) !important;
        border-color: var(--ui-line);
    }
    [data-testid="stFileUploaderDropzone"], [data-testid="stExpander"] details {
        background: var(--ui-surface); color: var(--ui-ink); border-color: var(--ui-line);
    }
    [data-testid="stFileUploaderDropzone"] small {color: var(--ui-muted);}

    /* ---------- sidebar ---------- */
    [data-testid="stSidebarContent"] {
        display: flex; flex-direction: column; height: 100%; overflow: hidden;
    }
    [data-testid="stSidebarUserContent"] {
        display: flex; flex-direction: column; flex: 1 1 0;
        min-height: 0; padding: .45rem .75rem .55rem; overflow: hidden;
    }
    [data-testid="stSidebarUserContent"] > div,
    [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_workspace),
    .st-key-sidebar_workspace {
        display: flex; flex-direction: column; flex: 1 1 0; min-height: 0;
    }
    .st-key-sidebar_workspace {gap: 0;}
    .st-key-sidebar_header {padding: 0 .2rem .65rem;}
    .st-key-sidebar_workspace > [data-testid="stLayoutWrapper"]:has(> .st-key-sidebar_scroll),
    .st-key-sidebar_workspace > .st-key-sidebar_scroll {
        flex: 1 1 0; min-height: 0; overflow-y: auto;
        overscroll-behavior: contain; scrollbar-width: thin;
    }
    .st-key-sidebar_scroll {padding: .15rem .25rem .5rem .1rem;}
    .st-key-sidebar_footer {
        border-top: 1px solid var(--ui-line); padding: .45rem 0 0;
    }
    .st-key-sidebar_account_row {
        display: grid !important; grid-template-columns: minmax(0, 1fr) auto;
        align-items: center; gap: .3rem;
    }
    .sidebar-profile {display:flex; align-items:center; gap:.4rem; min-width:0;}
    .sidebar-profile strong {
        min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
        color:var(--ui-ink); font-size:.9rem;
    }
    .sidebar-avatar {
        display:grid; place-items:center; flex:0 0 1.65rem; height:1.65rem;
        border-radius:50%; background:var(--ui-tint); color:var(--ui-accent);
        font-size:.72rem; font-weight:700;
    }
    .st-key-sidebar_account_row button {
        width: auto; min-height: 1.75rem; padding: .1rem .25rem; gap: .25rem;
        white-space: nowrap;
    }
    .st-key-sidebar_account_row button p {font-size: .79rem; white-space: nowrap;}
    .side-brand {display: flex; gap: .65rem; align-items: center; margin: 0 0 .25rem;}
    .side-brand strong {display: block; color: var(--ui-ink); line-height: 1.2;}
    .side-brand small {display: block; color: var(--ui-muted);}
    .side-symbol {
        display: grid; place-items: center; flex: 0 0 2.1rem; height: 2.1rem;
        background: var(--ui-tint); color: var(--ui-accent);
        border-radius: .6rem; font-size: 1.15rem; font-weight: 700;
    }
    .side-label {
        margin: .5rem 0 0; padding: 0 .5rem; color: var(--ui-muted); font-size: .72rem;
        font-weight: 650; letter-spacing: .06em; text-transform: uppercase;
    }

    /* chat list: tang rows, left aligned, sirf text (Claude / ChatGPT jaisa) */
    .st-key-chat_history {gap: 2px !important;}
    .st-key-chat_history [data-testid="stElementContainer"] {margin: 0 !important;}
    .st-key-chat_history button {
        display: flex !important; justify-content: flex-start !important; align-items: center;
        width: 100%; height: 2.1rem !important; min-height: 2.1rem !important;
        padding: 0 .65rem !important; margin: 0 !important;
        border: 0 !important; border-radius: .55rem !important;
        background: transparent !important; box-shadow: none !important;
    }
    .st-key-chat_history button > div {width: 100%; justify-content: flex-start !important; text-align: left;}
    .st-key-chat_history button [data-testid="stMarkdownContainer"] {width: 100%; text-align: left !important;}
    .st-key-chat_history button p {
        margin: 0; width: 100%; text-align: left !important; overflow: hidden;
        text-overflow: ellipsis; white-space: nowrap; font-size: .88rem; font-weight: 450;
    }
    .st-key-chat_history button:hover {background: var(--ui-tint) !important;}
    [class*="st-key-active_chat_"] button {background: var(--ui-tint) !important;}
    [class*="st-key-active_chat_"] button p {font-weight: 650; color: var(--ui-accent);}

    [class*="st-key-report_content_"] {
        margin-left: -1rem; width: calc(100% + 1rem);
    }

    [class*="st-key-report_export_"] {
        max-width: min(100%, 26rem);
    }
    [class*="st-key-report_export_"] [data-testid="stExpander"] details {
        background: transparent; border: 0; overflow: visible;
    }
    [class*="st-key-report_export_"] [data-testid="stExpander"] summary {
        width: fit-content; min-height: 2.5rem; padding: .4rem .8rem;
        color: var(--ui-ink); background: var(--ui-surface);
        border: 1px solid var(--ui-line); border-radius: .65rem;
    }
    [class*="st-key-report_export_"] [data-testid="stExpander"] summary:hover {
        background: var(--ui-tint); border-color: var(--ui-accent);
    }
    [class*="st-key-report_export_"] [data-testid="stExpander"] details[open] > :not(summary) {
        margin-top: .35rem; padding: .85rem;
        color: var(--ui-ink); background: var(--ui-surface);
        border: 1px solid var(--ui-line); border-radius: .75rem;
        box-shadow: 0 .45rem 1.25rem rgb(0 0 0 / 12%);
    }

    .st-key-page_header {
        padding-bottom: .8rem; border-bottom: 1px solid var(--ui-line);
    }
    .st-key-page_header .workspace-label {padding: 0; border: 0;}
    .st-key-page_header [data-testid="stPopover"] {
        display: flex; justify-content: flex-end;
    }
    .st-key-page_header [data-testid="stPopover"] button {
        color: var(--ui-ink) !important; background: transparent !important;
        border: 0 !important; border-radius: .6rem !important;
    }
    .st-key-page_header [data-testid="stPopover"] button:hover {
        background: var(--ui-tint) !important;
    }

    /* ---------- welcome screen ---------- */
    .workspace-label {
        padding: 0 0 .8rem; border-bottom: 1px solid var(--ui-line);
        color: var(--ui-muted); font-size: .82rem; font-weight: 650;
    }
    .page-heading {
        padding: clamp(1.35rem, 4vw, 2.75rem);
        margin: clamp(.25rem, 4vh, 2rem) 0 .25rem;
        border: 1px solid var(--ui-line); border-radius: 1.35rem;
        background-color: var(--ui-tint);
        background-image: linear-gradient(to right, var(--ui-tint) 44%, transparent),
            linear-gradient(var(--ui-line) 1px, transparent 1px),
            linear-gradient(90deg, var(--ui-line) 1px, transparent 1px);
        background-size: auto, 28px 28px, 28px 28px;
    }
    .page-heading h1 {
        margin: 0; padding: 0; max-width: 18ch; line-height: 1.12;
        font-size: clamp(1.9rem, 4vw, 3rem); letter-spacing: -.045em; font-weight: 720;
    }
    .page-heading p {color: var(--ui-muted); margin: .6rem 0 0;}
    .st-key-start_actions .stButton button {justify-content: flex-start;}

    /* ---------- chat bubbles ---------- */
    [data-testid="stChatMessage"] {
        background: var(--ui-surface); color: var(--ui-ink);
        border: 1px solid var(--ui-line); border-radius: 1rem; padding: 1rem;
    }
    [data-testid="stChatMessageContent"] {min-width: 0; overflow-wrap: anywhere;}
    [class*="st-key-user_message_"] [data-testid="stChatMessage"] {
        flex-direction: row-reverse; margin-left: auto; width: fit-content;
        max-width: 88%; background: var(--ui-tint);
    }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {overflow-x: auto;}
    [data-testid="stChatMessage"] table {width: 100%; border-collapse: collapse; font-size: .92rem;}
    [data-testid="stChatMessage"] :is(th, td) {
        border: 1px solid var(--ui-line); padding: .4rem .6rem; vertical-align: top; color: var(--ui-ink);
    }
    [data-testid="stChatMessage"] th {background: var(--ui-tint);}

    /* ---------- compliance report ---------- */
    .report-result {margin: 0 0 .8rem;}
    .report-badge {
        display: inline-block; border-radius: 99px; padding: .2rem .65rem;
        font-size: .8rem; font-weight: 700; line-height: 1.5;
    }
    .report-badge.pass {background: #D6F3E5; color: #13553B;}
    .report-badge.fail {background: #FFE1DF; color: #8F2622;}
    .report-badge.incomplete {background: #FFECC7; color: #71470C;}
    .report-result p {color: var(--ui-ink); margin: .45rem 0 0;}

    /* ---------- mobile ---------- */
    @media (max-width: 640px) {
        .block-container {padding: 3rem 1rem 1rem;}
        [data-testid="stChatMessage"] {padding: .7rem; gap: .5rem;}
        .st-key-example_actions [data-testid="stHorizontalBlock"] {flex-direction: column; gap: .45rem;}
        .st-key-example_actions [data-testid="stColumn"] {
            width: 100% !important; flex: 1 1 auto !important; min-width: 0;
        }
    }
    </style>"""


# Theme CSS sab se pehle lagti hai. Toggle ki value session_state mein pehle se hoti hai.
st.session_state.setdefault("dark_mode", False)
st.html(theme_css(st.session_state["dark_mode"]))


# =====================================================================
# 2. USER (guest ya Google sign-in)
# =====================================================================
def nice_name(name, email):
    """Google ke naam ko saaf karke Title Case mein dikhata hai."""
    name = " ".join((name or "").split())
    if not name:
        return (email or "").split("@")[0] or "Your account"
    return name.title()


def get_user():
    """Return the account identity or a tab-specific guest ID."""
    try:
        auth_on = "auth" in st.secrets
    except Exception:
        auth_on = False

    if auth_on and getattr(st.user, "is_logged_in", False):
        email = getattr(st.user, "email", None) or "user"
        return email, nice_name(getattr(st.user, "name", None), email), True, True

    # Har guest ko apni alag id, taake guests ki chats mix na hon
    if "guest_id" not in st.session_state:
        st.session_state["guest_id"] = f"guest_{uuid.uuid4().hex[:8]}"
    return st.session_state["guest_id"], "Guest", auth_on, False


user_id, user_name, auth_on, logged_in = get_user()
if logged_in:
    agent = signed_in_agent
else:
    if "guest_agent" not in st.session_state:
        st.session_state["guest_agent"] = create_agent(InMemoryDb())
    agent = st.session_state["guest_agent"]
    st.session_state.setdefault("guest_chats", {})

# Streamlit har click par poori file dobara chalata hai, isliye state yahan rakhte hain
st.session_state.setdefault("messages", [])  # screen par dikhne wali chat
st.session_state.setdefault("session_id", str(uuid.uuid4()))  # is chat ki database id
st.session_state.setdefault(
    "review_nonce", 0
)  # drawing-review form ko naya karne ke liye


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
    if "TIMEOUT" in d or "TIMED OUT" in d or "DEADLINE_EXCEEDED" in d:
        return "The request timed out. Retry, or upload just the relevant drawing sheets."
    if "INVALID_ARGUMENT" in d or "INVALID PDF" in d:
        return "The service could not read the input. Check the file or upload the relevant sheet as an image."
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
    """List chats in the guest tab or in the signed-in account."""
    if not logged_in:
        chats = st.session_state["guest_chats"]
        return [{"id": key, "name": chats[key]["name"]} for key in reversed(chats)]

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


def reset_review_form():
    """Drawing-review form (uploader + note) ko khali karta hai."""
    st.session_state.pop("show_drawing_review", None)
    st.session_state["review_nonce"] += 1


def load_chat(session_id):
    """Restore the conversation from the current tab or the account database."""
    if not logged_in:
        st.session_state["messages"] = st.session_state["guest_chats"][session_id]["messages"]
        st.session_state["session_id"] = session_id
        reset_review_form()
        return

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
    reset_review_form()


def new_chat():
    st.session_state.pop("failed_request", None)
    st.session_state["messages"] = []
    st.session_state["session_id"] = str(uuid.uuid4())
    reset_review_form()


# ---------- report: jawab ko hisson mein todna ----------
def split_report(content):
    """Agent ka Markdown report parhta hai.
    Returns (result, reason, sections, intro, notes) ya None agar ye report nahi hai.
    `sections` ek dict hai: {1: text, 2: text, ... 6: text}."""
    marks = []  # (section number, title, heading start, heading end)
    for h in REPORT_HEADING.finditer(content):
        text = h[1].replace("**", "").replace("__", "").strip()
        m = re.match(r"(?:([1-6])\.\s*)?(.*)", text)
        number = (
            int(m[1])
            if m[1]
            else (1 if text.lower().startswith("overall result") else None)
        )
        if number:
            marks.append((number, m[2].strip(), h.start(), h.end()))

    if (
        not marks
        or marks[0][0] != 1
        or not marks[0][1].lower().startswith("overall result")
    ):
        return None

    sections = {}
    for i, (number, _title, _start, end) in enumerate(marks):
        stop = marks[i + 1][2] if i + 1 < len(marks) else len(content)
        sections[number] = content[end:stop].strip()

    # Result line: ya heading ke saath ("Overall result: NOT COMPLIANT - ...") ya uske neeche pehli line
    inline = re.sub(r"(?i)^overall result\s*:?\s*", "", marks[0][1]).strip()
    first, _, rest = sections[1].partition("\n")
    candidate = inline or first.replace("**", "").replace("__", "").strip()
    notes = sections[1] if inline else rest.strip()
    match = REPORT_RESULT.fullmatch(candidate)
    if not match:
        return None

    intro = content[: marks[0][2]].strip()
    return match[1].upper(), (match[2] or "").strip(), sections, intro, notes


def mark_results(table_md):
    """PASS / FAIL / CANNOT CHECK ke saath icon lagata hai (sirf screen ke liye)."""
    return re.sub(
        r"\|\s*(PASS|FAIL|CANNOT CHECK)\s*(?=\|)",
        lambda m: "| " + CHECK_ICONS[m[1]] + " ",
        table_md,
    )


def has_content(text):
    return bool(text) and text.strip("*_. \n").lower() != "none"


# ---------- screen par message dikhana ----------
def render_downloads(index, content):
    with st.container(key=f"report_export_{index}"):
        with st.expander("Export report", icon=":material/download:"):
            st.download_button(
                "Printable HTML",
                to_html(content),
                file_name="report.html",
                mime="text/html",
                key=f"html_{index}",
                on_click="ignore",
                width="stretch",
            )
            st.download_button(
                "Markdown",
                content,
                file_name="report.md",
                mime="text/markdown",
                key=f"md_{index}",
                on_click="ignore",
                width="stretch",
            )
            st.caption("Open the HTML file and choose Print to save it as a PDF.")


def split_report_notes(notes):
    """Pull the measurement request out of the notes so it stays visible."""
    before, _, last_line = notes.strip().rpartition("\n")
    line = last_line.strip().lstrip("*_").strip()
    request_prefixes = ("please provide:", "to complete the check")
    if line.lower().startswith(request_prefixes) or (
        line.endswith("?") and not line.startswith(("-", "|"))
    ):
        return before.strip(), last_line.strip()
    return notes, ""


def render_report(report):
    """Report ko saaf shakal mein dikhata hai: badge, violations, check table, baqi tafseel expander mein."""
    result, reason, sections, intro, notes = report
    if intro:
        st.markdown(intro)

    label, style = RESULT_STYLES[result]
    summary = f'<span class="report-badge {style}">{label}</span>'
    if reason:
        summary += f"<p>{escape(reason)}</p>"
    st.html(f'<div class="report-result">{summary}</div>')
    if notes:
        st.markdown(notes)

    for number, title in ((4, "Violations"), (5, "Could not be checked")):
        if has_content(sections.get(number)):
            st.markdown(f"#### {title}\n\n{sections[number]}")

    if has_content(sections.get(3)):
        st.markdown("#### Compliance checks")
        st.markdown(mark_results(sections[3]))

    report_notes, measurement_request = split_report_notes(sections.get(6, ""))
    extra = (("Values read from the drawing", sections.get(2, "")), ("Notes", report_notes))
    if any(has_content(content) for _, content in extra):
        with st.expander("Values read from the drawing and notes"):
            for title, content in extra:
                if has_content(content):
                    st.markdown(f"#### {title}\n\n{content}")
    if measurement_request:
        st.info(measurement_request)


def render_message(index, msg):
    """Ek message: error, ya attachment + images + text/report, aur download buttons."""
    if msg.get("is_error"):
        st.error(msg["content"])
        failed = st.session_state.get("failed_request")
        if failed and failed["session_id"] == st.session_state["session_id"] and index == len(st.session_state["messages"]) - 1:
            st.button("Retry", key="retry_answer", icon=":material/refresh:", on_click=request_retry)
        return
    if msg.get("file_name"):
        st.caption("Attachment · " + msg["file_name"])
    for img in msg.get("images", []):
        st.image(img, width=360)

    content = msg["content"]
    report = split_report(content) if msg["role"] == "assistant" else None
    has_report_content = report or (
        msg["role"] == "assistant" and "Overall result" in content
    )
    if has_report_content:
        with st.container(key=f"report_content_{index}"):
            if report:
                render_report(report)
            else:
                st.markdown(content)
            render_downloads(index, content)
    else:
        st.markdown(content)


# =====================================================================
# 4. AGENT SE BAAT
# =====================================================================
def prepare(text, upload):
    message = text or "The user attached a file and wrote no message."
    if upload is None:
        return message, {}

    suffix = Path(upload.name).suffix.lower()
    mime_type = DRAWING_MIME_TYPES[suffix]
    data = upload.getvalue()
    if suffix == ".pdf":
        media = {"files": [File(content=data, mime_type=mime_type)]}
    else:
        media = {"images": [Image(content=data, mime_type=mime_type)]}
    message = f"{message}\n\nAttached drawing: {upload.name}"
    if isinstance(upload, SelectedPdf) and len(upload.pages) < upload.total_pages:
        pages = ", ".join(map(str, upload.pages))
        message += (
            f"\nReview scope: source pages {pages} of {upload.total_pages}, in that order. "
            "Use original page numbers in references and state the scope in the report notes."
        )
    return message, media


def retryable_error(details):
    """Only retry service failures that are likely to clear within one second."""
    details = details.upper()
    if re.search(r"RESOURCE_EXHAUSTED|\b429\b|RATE.LIMIT|QUOTA", details):
        return False
    return bool(re.search(r"UNAVAILABLE|BAD GATEWAY|CONNECTION RESET|\b50[234]\b", details))


def stream_answer(message, media, status, info):
    """Stream one Agno run and retry once if a transient failure precedes the answer."""
    for attempt in range(2):
        started = False
        error = None
        try:
            events = agent.run(
                message, user_id=user_id, session_id=st.session_state["session_id"],
                stream=True, stream_events=True, **media,
            )
            for event in events:
                if event.event == RunEvent.run_content:
                    if isinstance(event.content, str) and event.content:
                        if not started and looks_like_error(event.content):
                            error = event.content
                            continue
                        if not started:
                            status.empty()
                            started = True
                        yield event.content
                elif event.event == RunEvent.tool_call_started:
                    status.caption(TOOL_TEXT.get(event.tool.tool_name, "Working…"))
                elif event.event == getattr(RunEvent, "run_completed", None):
                    metrics = getattr(event, "metrics", None)
                    if metrics is not None:
                        print(f"Agno token usage | input={metrics.input_tokens} output={metrics.output_tokens}")
                elif event.event == getattr(RunEvent, "run_error", None):
                    error = str(event.content)
        except Exception as exc:
            error = str(exc) or type(exc).__name__

        if not error or started or attempt or not retryable_error(error):
            info["error"] = error
            return

        status.caption("The service is busy. Retrying…")
        sleep(1)


# =====================================================================
# 5. SIDEBAR
# =====================================================================
def sign_out():
    new_chat()
    st.logout()


def render_account():
    if logged_in:
        initials = "".join(word[0] for word in user_name.split()[:2]).upper()
        with st.container(key="sidebar_account_row", gap=None):
            st.html(
                f'<div class="sidebar-profile"><span class="sidebar-avatar" aria-hidden="true">'
                f'{escape(initials)}</span><strong title="{escape(user_name)}">{escape(user_name)}</strong></div>'
            )
            st.button("Sign out", icon=":material/logout:", on_click=sign_out,
                      key="btn_signout", type="tertiary")
    else:
        st.button("Sign in with Google", icon=":material/login:", on_click=st.login,
                  key="btn_signin", width="stretch")


with st.sidebar, st.container(key="sidebar_workspace", gap=None):
    with st.container(key="sidebar_header", gap=None):
        st.html(
            '<div class="side-brand"><span class="side-symbol" aria-hidden="true">&#9638;</span>'
            '<div><strong>Karachi Building Desk</strong><small>KBTPR 2002</small></div></div>'
        )
    with st.container(key="sidebar_scroll", gap="small"):
        if st.button(
            "New chat",
            icon=":material/add:",
            key="btn_new_chat",
            type="primary",
            width="stretch",
        ):
            new_chat()
            st.rerun()

        st.html('<div class="side-label">Chat history</div>')
        chats = list_chats(user_id)
        if not chats:
            st.caption("No chats yet." if logged_in else "Guest chats clear when you refresh.")
        else:
            with st.container(key="chat_history", gap=None):
                for chat in chats:
                    is_active = chat["id"] == st.session_state["session_id"]
                    if st.button(
                        " ".join(chat["name"].split()),
                        key=("active_chat_" if is_active else "chat_") + chat["id"],
                        help=chat["name"],
                        type="tertiary",
                        width="stretch",
                    ):
                        load_chat(chat["id"])
                        st.rerun()

        st.toggle("Dark mode", key="dark_mode")
        with st.expander("About this tool"):
            st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
            st.warning(
                "This is a pre-check, not a replacement for a licensed engineer or the authority's approval. "
                "The regulation text does not include recent amendments and some parts are incomplete. "
                "AI answers can be wrong: verify important numbers."
            )

    if auth_on:
        with st.container(key="sidebar_footer", gap=None):
            render_account()


# =====================================================================
# 6. MAIN CHAT
# =====================================================================
with st.container(key="page_header"):
    st.html('<div class="workspace-label">Karachi Building Desk ? KBTPR 2002</div>')


def ask_example(question):
    """Example button: sawal seedha bhej do (agle run mein `pending_question` se uthaya jata hai)."""
    st.session_state["pending_question"] = question


def open_drawing_review():
    st.session_state["show_drawing_review"] = True


def close_drawing_review():
    st.session_state["show_drawing_review"] = False


def request_retry():
    failed = st.session_state.get("failed_request")
    if failed and failed["session_id"] == st.session_state["session_id"]:
        st.session_state["retry_requested"] = True


retry = None
if st.session_state.pop("retry_requested", False):
    failed = st.session_state.get("failed_request")
    messages = st.session_state["messages"]
    if (failed and failed["session_id"] == st.session_state["session_id"]
            and messages and messages[-1].get("is_error")):
        retry = failed["question"]
        messages.pop()

pending = st.session_state.pop("pending_question", None)
review_submission = None
welcome = st.empty()

# ---------- welcome screen (sirf khali chat par) ----------
if not st.session_state["messages"] and not pending:
    drawing_mode = st.session_state.get("show_drawing_review", False)
    nonce = st.session_state["review_nonce"]
    with welcome.container():
        if not drawing_mode:
            st.html(
                '<header class="page-heading"><h1>What are you planning to build?</h1>'
                "<p>Ask about building rules in Karachi or upload a drawing for a pre-check.</p></header>"
            )
        with st.container(key="start_actions"):
            if drawing_mode:
                st.button(
                    "Back to questions",
                    icon=":material/arrow_back:",
                    on_click=close_drawing_review,
                )
            else:
                st.button(
                    "Review a drawing",
                    icon=":material/upload_file:",
                    type="primary",
                    on_click=open_drawing_review,
                )

        if drawing_mode:
            with st.container(border=True, key="drawing_review"):
                drawing = st.file_uploader(
                    "Upload a drawing (PDF, PNG, JPG or WebP)",
                    type=FILE_TYPES,
                    key=f"review_drawing_{nonce}",
                )
                selected_pages = []
                drawing_valid = drawing is not None
                if drawing and drawing.name.lower().endswith(".pdf"):
                    try:
                        total_pages = pdf_page_count(drawing.getvalue())
                        if total_pages < 1:
                            raise ValueError("PDF contains no pages.")
                    except (ValueError, RuntimeError):
                        drawing_valid = False
                        st.error("This PDF could not be opened. Upload an unlocked, readable PDF.")
                    else:
                        if total_pages > 1:
                            selected_pages = st.multiselect(
                                "Pages to review",
                                range(1, total_pages + 1),
                                key=f"review_pages_{nonce}_{drawing.file_id}",
                                placeholder=f"All {total_pages} pages",
                                help="Leave empty for a full review, or select the relevant sheets.",
                            )
                elif drawing:
                    st.image(drawing.getvalue(), width=240)
                review_note = st.text_input(
                    "Review instructions (optional)",
                    placeholder="For example, check the open spaces shown on this plan",
                    key=f"review_note_{nonce}",
                )
                if st.button(
                    "Run compliance pre-check",
                    type="primary",
                    disabled=not drawing_valid,
                    key=f"review_run_{nonce}",
                ):
                    try:
                        review_file = (
                            select_pdf_pages(drawing.name, drawing.getvalue(), selected_pages)
                            if selected_pages else drawing
                        )
                    except (ValueError, RuntimeError):
                        st.error("The selected pages could not be copied. Select the sheets again or review the complete PDF.")
                    else:
                        review_submission = (review_note.strip(), review_file)
        else:
            with st.container(key="example_actions"):
                st.caption("Try a question")
                for col, (label, example) in zip(st.columns(len(EXAMPLES)), EXAMPLES):
                    col.button(
                        label,
                        width="stretch",
                        on_click=ask_example,
                        args=(example,),
                        key=f"example_{label}",
                    )

# ---------- ab tak ki saari messages ----------
for i, msg in enumerate(st.session_state["messages"]):
    avatar = ":material/domain:" if msg["role"] == "assistant" else ":material/person:"
    with st.container(key=f'{msg["role"]}_message_{i}'):
        with st.chat_message(msg["role"], avatar=avatar):
            render_message(i, msg)

prompt = st.chat_input(
    "Ask a question or attach a PDF or image", accept_file=True, file_type=FILE_TYPES
)


def chat_title(message):
    if message.get("file_name") and message["content"] == "(attached a file)":
        return f"Review: {message['file_name']}"
    return " ".join(message["content"].split())[:40] or "Chat"


def handle_question(text, upload, *, retrying=False):
    """Naya sawal: user ka message dikhao -> agent chalao -> jawab dikhao aur save karo."""
    messages = st.session_state["messages"]

    st.session_state.pop("failed_request", None)

    if not retrying:
        # 1) User ka message
        user_msg = {
            "role": "user",
            "content": text or "(attached a file)",
            "images": [],
            "file_name": upload.name if upload else None,
        }
        if isinstance(upload, SelectedPdf) and len(upload.pages) < upload.total_pages:
            user_msg["file_name"] += f" ({len(upload.pages)} of {upload.total_pages} pages)"
        if upload is not None and not upload.name.lower().endswith(".pdf"):
            user_msg["images"] = [upload.getvalue()]
        messages.append(user_msg)
        if not logged_in:
            chats = st.session_state["guest_chats"]
            session_id = st.session_state["session_id"]
            chat = chats.pop(session_id, None)
            chats[session_id] = chat or {"name": chat_title(user_msg), "messages": messages}
        index = len(messages) - 1
        with st.container(key=f"user_message_{index}"):
            with st.chat_message("user", avatar=":material/person:"):
                render_message(index, user_msg)

    # 2) Agent ka jawab (streaming)
    with st.chat_message("assistant", avatar=":material/domain:"):
        status = st.empty()
        status.caption("Reading the drawing…" if upload else "Preparing an answer…")
        info = {"error": None}

        message, media = prepare(text, upload)
        answer_slot = st.empty()
        with answer_slot.container():
            answer = st.write_stream(stream_answer(message, media, status, info))
        status.empty()

        # 3) Error ya khali jawab: screen par error dikhao aur state mein bhi rakho
        problem = None
        if info["error"] or looks_like_error(answer or ""):
            problem = explain_error(info["error"] or answer)
        elif not (answer or "").strip():
            problem = "No answer came back. Please try again."
        if problem:
            answer_slot.empty()
            messages.append({"role": "assistant", "content": problem, "is_error": True})
            st.session_state["failed_request"] = {
                "session_id": st.session_state["session_id"],
                "question": (text, upload),
            }
            st.rerun()

        # 4) Theek jawab: save karo, report ko saaf shakal do, download buttons dikhao
        messages.append({"role": "assistant", "content": answer})
        index = len(messages) - 1
        report = split_report(answer)
        if report:
            answer_slot.empty()
            with answer_slot.container():
                with st.container(key=f"report_content_{index}"):
                    render_report(report)
                    render_downloads(index, answer)
        elif "Overall result" in answer:
            with st.container(key=f"report_content_{index}"):
                render_downloads(index, answer)

        if not logged_in:
            st.rerun()

        good_replies = [
            m for m in messages if m["role"] == "assistant" and not m.get("is_error")
        ]
        if len(good_replies) == 1:
            title = chat_title(next(m for m in messages if m["role"] == "user"))
            try:
                agent.set_session_name(
                    session_id=st.session_state["session_id"], session_name=title
                )
            except Exception as e:
                print("Could not name the chat:", e)
            st.rerun()


# ---------- kaun sa sawal aaya? ----------
question = None  # (text, upload)
if retry is not None:
    question = retry
elif pending:
    question = (pending, None)
elif review_submission:
    question = review_submission
elif prompt:
    # chat_input file ke saath ChatInputValue deta hai, warna sirf text
    text = (getattr(prompt, "text", prompt) or "").strip()
    files = getattr(prompt, "files", None) or []
    question = (text, files[0] if files else None)

if question and (question[0] or question[1] is not None):
    welcome.empty()
    reset_review_form()
    handle_question(*question, retrying=retry is not None)
