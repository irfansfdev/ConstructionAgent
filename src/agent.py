import json
import re
from pathlib import Path
import time

from agno.agent import Agent
from agno.models.google import Gemini

from src.chunking import norm, valid_clauses
from src.config import GEMINI_MODEL
from src.knowledge import knowledge
from src.rules import RULE_TOOLS

NOT_FOUND = "Not found in the provided documents."
MODEL_BUSY = "Gemini abhi busy hai, thori der baad dobara try karein."
_BRACKETED_CITATION = re.compile(r"\[KBTPR clause ([^\]]+)\]")
_CLAUSE_NUMBER = re.compile(r"\d{1,2}[-.]\d{1,3}(?:\.\d{1,3})*")


def _log_guard_failure(question: str, reason: str, invalid_clauses: list[str], raw: str) -> None:
    log_path = Path("eval/guard_log.jsonl")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "question": question,
        "reason": reason,
        "invalid_clauses": invalid_clauses,
        "raw": raw[:1500],
    }
    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(record, ensure_ascii=False) + "\n")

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
        "If a rule tool returns status data_not_loaded, tell the user that data is not loaded and do not guess.",
        "Always mention the caveats returned by a rule tool (for example that Clause 25-9 may prevail and that the source is a 2014 web copy).",
        "If a question asks for a number that depends on plot size (footprint, FAR, COS, height) and the plot type "
        "(residential or commercial) is not stated, ask the user which type it is. Do not assume.",
        "For residential footprint, FAR, COS and height questions you MUST call the matching rule tool first. "
        "If the tool returns data_not_loaded, say that this data is not available. Never fill such numbers from "
        "retrieved table text, because tables in retrieved text can be broken or misaligned.",
        "Commercial bulk standards are not available as a tool. For commercial plots say the table could not be verified.",
        "When the user gives design numbers for a residential house (plot size, footprint, covered area, setbacks, height, storeys), call check_residential_plan and report every check with its limit and the clause. If the user did not give a value, ask for it instead of assuming.",
        "Report MANUAL_CHECK items as needing manual verification.",
        "When you report the results of check_residential_plan, copy every limit, proposed value and PASS/FAIL exactly from the tool output. Never replace or 'correct' a limit using retrieved text. If retrieved text seems to disagree with the tool, mention the difference but keep the tool's numbers.",
        "Never write a numeric limit that does not appear in a tool output or in retrieved text.",
    ],
    markdown=True,
)


def looks_like_model_error(text: str) -> bool:
    upper_text = text.upper()
    return (
        "UNAVAILABLE" in upper_text
        or "RESOURCE_EXHAUSTED" in upper_text
        or '"CODE": 503' in upper_text
        or '"CODE": 429' in upper_text
        or (text.lstrip().startswith("{") and '"error"' in text.lower())
    )


def ask_guarded(question: str) -> str:
    raw = ""
    text = ""
    retry_delays = (10, 20, 40)
    for attempt in range(len(retry_delays) + 1):
        out = agent.run(question)
        raw = (out.content or "") if out is not None else ""
        text = raw.strip()
        if text and not looks_like_model_error(text):
            break
        if attempt < len(retry_delays):
            time.sleep(retry_delays[attempt])
    else:
        _log_guard_failure(question, "model_error", [], raw)
        return MODEL_BUSY

    if not text:
        _log_guard_failure(question, "empty", [], raw)
        return ""
    if NOT_FOUND.lower() in text.lower():
        _log_guard_failure(question, "model_not_found", [], raw)
        return NOT_FOUND
    bracketed_citations = _BRACKETED_CITATION.findall(text)
    if not bracketed_citations:
        _log_guard_failure(question, "no_citation", [], raw)
        return NOT_FOUND
    citations = [
        norm(clause)
        for citation in bracketed_citations
        for clause in _CLAUSE_NUMBER.findall(citation)
    ]
    if not citations:
        invalid_clauses = [norm(citation.strip()) for citation in bracketed_citations]
        _log_guard_failure(question, "invalid_clause", invalid_clauses, raw)
        return NOT_FOUND
    available_clauses = valid_clauses()
    invalid_clauses = [clause for clause in citations if clause not in available_clauses]
    if invalid_clauses:
        _log_guard_failure(question, "invalid_clause", invalid_clauses, raw)
        return NOT_FOUND
    return text
