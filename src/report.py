"""Builds the PDF report of a drawing review."""
import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_styles = getSampleStyleSheet()
_cell = _styles["BodyText"].clone("cell")
_cell.fontSize = 8
_cell.leading = 10


def _p(text):
    return Paragraph(escape(str(text)), _cell)


def _table(header, rows, widths):
    data = [[_p(h) for h in header]] + [[_p(c) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def build_pdf(source_name, read_rows, code_result, findings, notes, overall_label):
    """read_rows: list of dicts with keys Item, Read, Converted, Evidence, Confidence.
    code_result: result of run_check (a dict), or None.
    findings: list of Finding (AI-assisted), or None.
    Returns the PDF as bytes."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    s = _styles
    el = [Paragraph("Drawing Review Report", s["Title"]),
          Paragraph(escape(f"File: {source_name} | Date: {datetime.date.today().isoformat()}"), s["Normal"]),
          Paragraph("Regulations: Karachi Building and Town Planning Regulations 2002 (web copy, last updated 2014)", s["Normal"]),
          Spacer(1, 10), Paragraph("Overall result", s["Heading2"]),
          Paragraph(escape(overall_label), s["Normal"]), Spacer(1, 8)]

    el += [Paragraph("1. Numbers read from the drawing", s["Heading2"])]
    el.append(_table(["Item", "Read from drawing", "Converted", "Evidence", "Confidence"],
                     [[r["Item"], r["Read"], r["Converted"], r["Evidence"], r["Confidence"]] for r in read_rows],
                     [110, 80, 70, 200, 60]))
    if notes:
        el += [Spacer(1, 4), Paragraph(escape("Notes from the reader: " + notes), s["Normal"])]

    el += [Spacer(1, 10), Paragraph("2. Code-verified checks (residential house standards)", s["Heading2"])]
    if code_result and "checks" in code_result:
        el.append(_table(["Check", "Limit", "Proposed", "Result", "Clause"],
                         [[c["check"], c["limit"], c["proposed"], c["result"].replace("_", " "), c["clause"]]
                          for c in code_result["checks"]],
                         [120, 150, 90, 70, 60]))
        if code_result.get("provisional"):
            el += [Spacer(1, 4), Paragraph(escape("Provisional: this result uses low-confidence numbers: "
                                                  + ", ".join(code_result["provisional"])), s["Normal"])]
    elif code_result and code_result.get("status") == "incomplete":
        el.append(Paragraph(escape("Not possible. Missing numbers: " + ", ".join(code_result["missing"])), s["Normal"]))
    else:
        el.append(Paragraph("Not available.", s["Normal"]))

    el += [Spacer(1, 10), Paragraph("3. AI-assisted checks against the regulations (verify manually)", s["Heading2"])]
    if findings:
        el.append(_table(["Topic", "Status", "Requirement", "Clause", "Comparison"],
                         [[f.topic, f.status.replace("_", " "), f.requirement, f.clause, f.explanation] for f in findings],
                         [80, 60, 150, 50, 190]))
    else:
        el.append(Paragraph("No extra checks were run.", s["Normal"]))

    missing = []
    if code_result and code_result.get("status") == "incomplete":
        missing += code_result["missing"]
    missing += [f"{f.topic} (could not be verified)" for f in (findings or []) if f.status == "cannot_verify"]
    el += [Spacer(1, 10), Paragraph("4. Could not be checked", s["Heading2"])]
    el.append(Paragraph(escape("; ".join(missing)) if missing else "Nothing.", s["Normal"]))

    el += [Spacer(1, 10), Paragraph("Caveats", s["Heading2"])]
    caveats = list(code_result.get("caveats", [])) if code_result and "caveats" in code_result else []
    caveats += ["This report is a pre-check. It does not replace a licensed engineer, architect, or the approval of the relevant authority.",
                "Numbers were read from the drawing by AI and may be wrong; compare them with the drawing.",
                "The regulation text is a 2014 web copy: recent amendments are not included and some tables are incomplete.",
                "Section 3 is AI-assisted: each finding carries a quote that was checked to exist in the source text, but the comparison itself must be verified by a professional."]
    for c in caveats:
        el.append(Paragraph(escape("- " + c), s["Normal"]))
    doc.build(el)
    return buf.getvalue()
