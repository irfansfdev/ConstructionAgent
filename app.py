import pandas as pd
import streamlit as st

from src.agent import ask_guarded, NOT_FOUND, MODEL_BUSY
from src.docparse import parse_document
from src.extract import FIELD_SPECS, extract_plan
from src.ocrcheck import apply_ocr_check
from src.regulation_check import check_facts
from src.report import build_pdf
from src.review import low_confidence_labels, overall_status, run_check, values_from_extraction

st.set_page_config(page_title="Karachi Construction Regulations Assistant", layout="wide")
st.title("Karachi Construction Regulations Assistant (KBTPR 2002)")
st.caption("Upload a drawing or PDF and get a pre-check against the Karachi Building & Town Planning Regulations 2002.")

with st.sidebar:
    st.header("About")
    st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
    st.warning("This is a pre-check and decision-support tool. It does not replace a licensed engineer, "
               "architect, or the approval of the relevant authority. The source text does not include "
               "recent amendments and some tables are incomplete. The code-verified numeric checks "
               "cover residential houses/bungalows only.")


def show_code_checks(result):
    if result is None:
        return
    if result.get("status") == "incomplete":
        st.warning("These numbers were not found on the drawing: " + ", ".join(result["missing"])
                   + ". Enter them in the correction box above.")
        return
    if result.get("status") == "data_not_loaded":
        st.warning(result["message"])
        return
    st.caption(f"Plot area: {result['plot_area_sqft']:.0f} sq ft (1 sq yard = 9 sq ft)")
    df = pd.DataFrame([
        {"Check": c["check"], "Limit": str(c["limit"]), "Proposed": str(c["proposed"]),
         "Result": c["result"].replace("_", " "), "Clause": c["clause"]}
        for c in result["checks"]
    ])
    st.dataframe(df, use_container_width=True, hide_index=True)
    with st.expander("Caveats"):
        for cv in result["caveats"]:
            st.write("- " + cv)


tab_draw, tab_ask = st.tabs(["Review a drawing or PDF", "Ask the regulations"])

with tab_draw:
    st.write("Upload a drawing, site plan or PDF. The AI only READS what is written on it. "
             "Numeric checks are done by code from the regulation tables; other facts are compared "
             "with the regulations by an AI-assisted step that must quote the regulation text.")
    upload = st.file_uploader("Drawing (image or PDF)", type=["png", "jpg", "jpeg", "webp", "pdf"])
    use_docling = st.checkbox("Also parse the file with Docling (layout + OCR). Slower, but gives an extra check of the numbers.",
                              value=True)
    if upload is not None:
        if upload.name.lower().endswith(".pdf"):
            st.caption(f"PDF uploaded: {upload.name}")
        else:
            st.image(upload, caption=upload.name, use_container_width=True)
        if st.button("Review this drawing", type="primary"):
            file_bytes = upload.getvalue()
            doc_text, parsed_info = "", None
            if use_docling:
                with st.spinner("Parsing the file with Docling (OCR). The first run downloads models and can take a few minutes..."):
                    parsed, perr = parse_document(file_bytes, upload.name)
                if perr:
                    st.warning(perr + " Continuing with the AI reading only.")
                else:
                    doc_text = parsed.markdown
                    parsed_info = f"{parsed.page_count} page(s), {parsed.table_count} table(s), OCR engine: {parsed.ocr_engine}"
            with st.spinner("Reading the drawing..."):
                extraction, err = extract_plan(file_bytes, upload.name, doc_text=doc_text)
            if err:
                st.error(err)
            else:
                extraction, support = apply_ocr_check(extraction, doc_text) if doc_text else (extraction, {})
                st.session_state["extraction"] = extraction
                st.session_state["support"] = support
                st.session_state["doc_text"] = doc_text
                st.session_state["parsed_info"] = parsed_info
                st.session_state["extraction_name"] = upload.name
                st.session_state["eid"] = st.session_state.get("eid", 0) + 1

    extraction = st.session_state.get("extraction")
    if upload is not None and extraction is not None and st.session_state.get("extraction_name") == upload.name:
        eid = st.session_state["eid"]
        support = st.session_state.get("support", {})
        base_vals, notes = values_from_extraction(extraction)

        read_rows = []
        for key, label, kind in FIELD_SPECS:
            r = getattr(extraction, key)
            conf = r.confidence + (f" | OCR: {support[key]}" if support.get(key) else "")
            read_rows.append({"Item": label,
                              "Read": (f"{r.value} {r.unit}".strip() if r.value is not None else "-"),
                              "Converted": (str(base_vals[key]) if base_vals[key] is not None else notes[key]),
                              "Evidence": r.evidence, "Confidence": conf})

        with st.expander("A number is wrong or missing? Correct it and re-check"):
            current = {**base_vals, **st.session_state.get(f"over_{eid}", {})}
            with st.form(f"fix_form_{eid}"):
                cols = st.columns(3)
                new = {}
                for i, (key, label, kind) in enumerate(FIELD_SPECS):
                    if kind == "int":
                        new[key] = cols[i % 3].number_input(label, min_value=1, value=current[key], step=1, key=f"f_{key}_{eid}")
                    else:
                        new[key] = cols[i % 3].number_input(label, min_value=0.0, value=current[key], step=0.5, key=f"f_{key}_{eid}")
                if st.form_submit_button("Re-check with these numbers"):
                    st.session_state[f"over_{eid}"] = new
        vals = {**base_vals, **st.session_state.get(f"over_{eid}", {})}
        user_confirmed = f"over_{eid}" in st.session_state
        low = [] if user_confirmed else low_confidence_labels(extraction)

        is_house = st.checkbox("This is a residential house/bungalow",
                               value=(extraction.building_type == "residential_house"), key=f"house_{eid}")
        code_result = run_check(vals, provisional=low) if is_house else None
        findings = st.session_state.get(f"findings_{eid}")

        label, level = overall_status(code_result, findings, is_house)
        st.subheader("Overall result")
        {"fail": st.error, "ok": st.success, "provisional": st.warning,
         "incomplete": st.warning, "unsupported": st.warning}[level](label)
        if not is_house:
            st.caption(f"The drawing looks like: {extraction.building_type.replace('_', ' ')} "
                       f"({extraction.building_type_evidence}). Tick the box above if this is a house.")

        st.subheader("1. What was read from the drawing")
        st.dataframe(pd.DataFrame(read_rows), use_container_width=True, hide_index=True)
        if extraction.notes:
            st.caption("Notes from the reader: " + extraction.notes)
        if st.session_state.get("parsed_info"):
            st.caption("Docling: " + st.session_state["parsed_info"] +
                       ". 'OCR: found' means the number also appears in the OCR text; small numbers cannot be cross-checked.")
        st.info("Reading drawings can go wrong. Compare the table with your drawing.")
        if st.session_state.get("doc_text"):
            with st.expander("Text found by Docling (OCR)"):
                st.code(st.session_state["doc_text"][:6000], language="markdown")

        st.subheader("2. Code-verified checks")
        show_code_checks(code_result)

        st.subheader("3. AI-assisted checks against the regulations")
        if extraction.other_facts:
            st.write("Other facts found on the drawing:")
            for f in extraction.other_facts:
                st.write(f"- **{f.topic}**: {f.statement}")
            if st.button("Compare these with the regulations", key=f"cmp_{eid}"):
                with st.spinner("Comparing with the regulations (this can take a minute)..."):
                    found, err = check_facts(extraction.other_facts)
                if err:
                    st.error(err)
                else:
                    st.session_state[f"findings_{eid}"] = found
                    st.rerun()
        else:
            st.caption("No other written facts were found on the drawing.")
        if findings:
            st.dataframe(pd.DataFrame([
                {"Topic": f.topic, "Status": f.status.replace("_", " "), "Requirement": f.requirement,
                 "Clause": f.clause, "Quote": f.quote, "Comparison": f.explanation} for f in findings]),
                use_container_width=True, hide_index=True)
            st.caption("AI-assisted: each quote was checked to exist in the source text, but verify the comparison yourself.")

        st.subheader("4. Report")
        pdf = build_pdf(upload.name, read_rows, code_result, findings, extraction.notes, label)
        st.download_button("Download PDF report", pdf, file_name="drawing_review_report.pdf", mime="application/pdf")

with tab_ask:
    question = st.text_area("Your question", height=100, placeholder="e.g. Mazar-e-Quaid ke qareeb height limit kya hai?")
    if st.button("Ask", type="primary"):
        if not question.strip():
            st.warning("Please type a question.")
        else:
            answer = None
            with st.spinner("Searching the regulations..."):
                try:
                    answer = ask_guarded(question.strip())
                except Exception as e:
                    st.error(f"Something went wrong: {str(e)[:200]}")
            if answer == MODEL_BUSY:
                st.info(answer)
            elif answer == NOT_FOUND:
                st.warning(answer)
            elif answer:
                st.markdown(answer)
