import re

from agno.agent import Agent
from agno.models.google import Gemini

from src.config import GEMINI_MODEL
from src.knowledge import knowledge
from src.rules import RULE_TOOLS

NOT_FOUND = "Not found in the provided documents."
_CITATION = re.compile(r"clauses?\s*[:#]?\s*\d{1,2}[-.]\d{1,3}", re.I)

agent = Agent(
    model=Gemini(id=GEMINI_MODEL, temperature=0),
    tools=RULE_TOOLS,
    knowledge=knowledge,
    search_knowledge=True,
    instructions=[
        "You answer questions about the Karachi Building and Town Planning Regulations 2002 (KBTPR).",
        "The user may write in English or Roman Urdu. Always search the knowledge base using English queries. "
        "Search at least twice with different English wording before you decide that the answer is not available.",
        "Use ONLY the retrieved text. Never use your own knowledge of building codes, ACI, IBC, "
        "Pakistan Standards or any other source.",
        "Every answer must contain at least one citation in exactly this form: [KBTPR clause X], "
        "using a clause number that appears in the retrieved text.",
        "If you cannot support the answer with at least one such citation, reply exactly: "
        "'Not found in the provided documents.'",
        "Never guess numbers. Answer in the same language and script as the user's question.",
        "For numeric compliance questions, call the matching rule tool. Never calculate legal numbers yourself.",
        "After using a rule tool, still search the knowledge base to confirm the clause text and any rounding or exception rules, and cite the clause in the form [KBTPR clause X].",
        "If no rule tool matches, answer from retrieved text only, as before.",
    ],
    markdown=True,
    debug_mode=True,
)


def ask_guarded(question: str) -> str:
    out = agent.run(question)
    text = (out.content or "").strip() if out is not None else ""
    if not text:
        return ""
    if NOT_FOUND.lower() in text.lower():
        return NOT_FOUND
    if not _CITATION.search(text):
        return NOT_FOUND
    return text
