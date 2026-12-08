"""Reads numbers from a drawing (image or PDF) with an Agno agent. Reading only, no decisions."""
import os
import tempfile
import time
from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel, Field
from agno.agent import Agent
from agno.media import File, Image
from agno.models.google import Gemini
from agno.run.base import RunStatus

from src.config import GEMINI_MODEL
from src.units import to_feet, to_sqft, to_sqyd


class Reading(BaseModel):
    value: Optional[float] = Field(None, description="The number exactly as written on the drawing, or null if it is not written")
    unit: str = Field("", description="The unit exactly as written, for example ft, m, sq ft, sq yd, marla; empty if not written")
    evidence: str = Field("not found", description="Short description or quote of where on the drawing the number was seen")
    confidence: Literal["high", "medium", "low"] = Field("low", description="How sure you are that you read the number and its meaning correctly")


class Fact(BaseModel):
    topic: str = Field(..., description="Short topic, for example 'staircase width', 'parking spaces', 'garage', 'window size', 'boundary wall height', 'basement'")
    statement: str = Field(..., description="What the drawing says, with numbers and units exactly as written")
    evidence: str = Field("", description="Where on the drawing (and page for PDFs) it is written")


class PlanExtraction(BaseModel):
    building_type: Literal["residential_house", "apartment_or_flats", "commercial", "industrial_or_other", "unknown"] = Field(
        "unknown", description="What kind of building the drawing shows")
    building_type_evidence: str = Field("", description="Why you think so (labels, room names, notes on the drawing)")
    plot_size: Reading = Field(..., description="Plot size / plot area")
    ground_floor_footprint: Reading = Field(..., description="Ground floor covered area")
    total_covered_area: Reading = Field(..., description="Total covered area of all floors")
    front_cos: Reading = Field(..., description="Open space / setback at the front of the plot")
    rear_cos: Reading = Field(..., description="Open space / setback at the rear of the plot")
    left_side_cos: Reading = Field(..., description="Open space / setback on the left side")
    right_side_cos: Reading = Field(..., description="Open space / setback on the right side")
    height: Reading = Field(..., description="Building height from plinth level")
    storeys: Reading = Field(..., description="Number of storeys (floors)")
    notes: str = Field("", description="General remarks, for example scale missing, unreadable parts, ambiguity")
    other_facts: List[Fact] = Field(
        default_factory=list,
        description=("Up to 8 OTHER explicitly written dimensions or features that building regulations usually control, "
                     "for example staircase width, room sizes, window or ventilation areas, parking spaces, garage, boundary wall height, "
                     "basement, fire exits. Do NOT repeat plot size, covered areas, setbacks, height or storeys. Only things written on the drawing."),
    )


FIELD_SPECS = [
    ("plot_size", "Plot size (sq yards)", "sqyd"),
    ("ground_floor_footprint", "Ground floor covered area (sq ft)", "sqft"),
    ("total_covered_area", "Total covered area, all floors (sq ft)", "sqft"),
    ("front_cos", "Front open space (ft)", "ft"),
    ("rear_cos", "Rear open space (ft)", "ft"),
    ("left_side_cos", "Left side open space (ft)", "ft"),
    ("right_side_cos", "Right side open space (ft)", "ft"),
    ("height", "Height from plinth level (ft)", "ft"),
    ("storeys", "Number of storeys", "int"),
]

INSTRUCTIONS = [
    "You read architectural drawings and site plans of buildings in Pakistan. The input can be an image or a PDF with several pages; use all pages.",
    "Report ONLY numbers that are explicitly written on the drawing (dimension lines, labels, title block, area schedule, notes).",
    "Never measure with a ruler, never use the drawing scale, never estimate, never calculate, never guess.",
    "For every requested item return the value as written, the unit as written, a short evidence text saying where you saw it (and the page if it is a PDF), and a confidence.",
    "Do not convert units. If the plot size is written in marla or kanal, return the number and the unit exactly as written.",
    "If an item is not written on the drawing, return value null, empty unit, evidence 'not found' and confidence 'low'.",
    "For setbacks use ONLY labels written on the drawing: front, rear, left, right. Never decide which side is left or right from a letter code such as B, S, E, W, N, from the compass, or from the position on the page. If the sides are not labelled left or right, return null for left_side_cos and right_side_cos and write what you saw in evidence. Do not guess.",
    "For height, say in evidence whether the written height includes parapet, tank or other items.",
    "For storeys: if the drawing has labelled floor plans (ground floor plan, first floor plan, second floor plan ...), count the distinct above-ground floor plans and return that count as the value; list the labels you counted in evidence. Do not count roof plans, elevations or sections. A basement is not counted; mention it in evidence. If floors are not labelled at all, return null.",
    "Set building_type from what the drawing shows (house/bungalow, flats, shops/offices, factory). Use unknown if unclear.",
    "Put general remarks (missing scale, unreadable parts, conflicting numbers) in notes.",
    "Also list up to 8 other explicitly written facts in other_facts (staircase width, room sizes, window sizes, parking, garage, boundary wall, fire exits, basement). Never invent facts.",
]

_agent = None


def _get_agent():
    global _agent
    if _agent is None:
        _agent = Agent(model=Gemini(id=GEMINI_MODEL), instructions=INSTRUCTIONS, output_schema=PlanExtraction)
    return _agent


def converted_value(reading: Reading, kind: str):
    """Returns (value, note). Conversion is done in code, not by the AI."""
    if reading.value is None:
        return None, "not found on drawing"
    if kind == "int":
        return int(round(reading.value)), ""
    conv = {"sqyd": to_sqyd, "sqft": to_sqft, "ft": to_feet}[kind]
    v = conv(reading.value, reading.unit)
    if v is None:
        return None, f"unit '{reading.unit}' not supported, enter manually"
    return round(v, 2), ""


def extract_plan(file_bytes: bytes, filename: str = "", doc_text: str = "") -> Tuple[Optional[PlanExtraction], Optional[str]]:
    """Returns (extraction, error_message). Accepts png/jpg/jpeg/webp images and PDFs. Retries when Gemini is busy."""
    ext = os.path.splitext(filename)[1].lower() or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(file_bytes)
        path = tmp.name
    last_error = "The drawing could not be read."
    try:
        if ext == ".pdf":
            media = {"files": [File(filepath=path)]}
        else:
            media = {"images": [Image(filepath=path)]}
        prompt = "Read the requested numbers from this drawing."
        if doc_text:
            prompt += ("\n\nA document parser (OCR) extracted the following text from the same file. It can contain errors and "
                       "it loses the layout. The drawing itself is the primary source. Use this text only to double-check numbers; "
                       "if they conflict, trust the drawing and mention the conflict in notes.\n\n" + doc_text[:12000])
        for attempt in range(3):
            try:
                run = _get_agent().run(prompt, **media)
                if run.status == RunStatus.completed and isinstance(run.content, PlanExtraction):
                    return run.content, None
                last_error = "Gemini returned an unreadable answer (it may be busy). Please try again."
            except Exception as e:
                last_error = f"Error while reading the drawing: {str(e)[:150]}"
            time.sleep(10 * (attempt + 1))
        return None, last_error
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
