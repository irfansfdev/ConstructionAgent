"""Compares facts read from a drawing with the regulations (Agno agent + knowledge base).
AI-assisted: every compliant/violation finding needs a quote that really exists in the source file."""
import re
import time
from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel, Field
from agno.agent import Agent
from agno.models.google import Gemini
from agno.run.base import RunStatus

from src.config import GEMINI_MODEL, RAW_TEXT_PATH
from src.knowledge import knowledge


class Finding(BaseModel):
    topic: str
    status: Literal["compliant", "violation", "cannot_verify"]
    requirement: str = Field("", description="What the regulation requires, in your own words, using only the retrieved text")
    quote: str = Field("", description="A short EXACT quote (under 25 words) copied from the retrieved regulation text that contains the requirement")
    clause: str = Field("", description="Clause number that appears in the retrieved text, for example 24-4.1.11")
    explanation: str = Field("", description="One or two sentences comparing the drawing fact with the requirement")


class Findings(BaseModel):
    findings: List[Finding]


INSTRUCTIONS = [
    "You compare facts that were read from a building drawing with the Karachi Building and Town Planning Regulations 2002 (KBTPR).",
    "For every fact, search the knowledge base with English queries (search at least twice if the first search finds nothing relevant).",
    "Use ONLY the retrieved regulation text. Never use your own knowledge of building codes.",
    "status 'compliant' or 'violation' is allowed only when a retrieved clause directly covers the topic and the numbers clearly satisfy or clearly conflict with it. Otherwise use 'cannot_verify'.",
    "For compliant or violation you MUST give a short exact quote copied from the retrieved text and its clause number. Never invent a quote or a clause number.",
    "Do not check plot size, covered area, setbacks (COS), height or storeys; these are checked elsewhere.",
    "Return exactly one finding per fact, in the same order. Never guess numbers.",
]

_agent = None
_source_cache = None


def _get_agent():
    global _agent
    if _agent is None:
        _agent = Agent(model=Gemini(id=GEMINI_MODEL), knowledge=knowledge, search_knowledge=True,
                       instructions=INSTRUCTIONS, output_schema=Findings)
    return _agent


def _norm(s: str) -> str:
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip()


def _source_text() -> str:
    global _source_cache
    if _source_cache is None:
        with open(RAW_TEXT_PATH, encoding="utf-8") as f:
            _source_cache = f.read()
    return _source_cache


def ground_findings(findings: List[Finding], source_text: str) -> List[Finding]:
    """Code check: a compliant/violation finding must quote text that exists in the source file.
    Otherwise it is downgraded to cannot_verify."""
    src = _norm(source_text)
    out = []
    for f in findings:
        q = _norm(f.quote)
        if f.status != "cannot_verify" and (len(q) < 15 or q not in src):
            f = f.model_copy(update={
                "status": "cannot_verify",
                "explanation": (f.explanation + " [Downgraded: the quoted regulation text was not found in the source file, "
                                "so this finding is not verified.]").strip(),
            })
        out.append(f)
    return out


def check_facts(facts) -> Tuple[List[Finding], Optional[str]]:
    """facts: list of src.extract.Fact. Returns (findings, error_message)."""
    facts = list(facts)[:8]
    if not facts:
        return [], None
    prompt = "Check each of these facts from a building drawing against the regulations:\n" + "\n".join(
        f"{i + 1}. [{f.topic}] {f.statement} (seen: {f.evidence})" for i, f in enumerate(facts))
    last_error = "The comparison could not be completed."
    for attempt in range(3):
        try:
            run = _get_agent().run(prompt)
            if run.status == RunStatus.completed and isinstance(run.content, Findings):
                return ground_findings(run.content.findings, _source_text()), None
            last_error = "Gemini returned an unreadable answer (it may be busy). Please try again."
        except Exception as e:
            last_error = f"Error during the comparison: {str(e)[:150]}"
        time.sleep(10 * (attempt + 1))
    return [], last_error
