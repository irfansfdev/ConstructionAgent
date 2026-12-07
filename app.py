import pandas as pd
import streamlit as st

from src.agent import ask_guarded, NOT_FOUND, MODEL_BUSY
from src.extract import FIELD_SPECS, extract_plan
from src.review import run_check, values_from_extraction
from src.rules import plan_report_markdown

st.set_page_config(page_title="Karachi Construction Regulations Assistant", layout="wide")
st.title("Karachi Construction Regulations Assistant (KBTPR 2002)")
st.caption("Upload a drawing or PDF and get a pre-check against the Karachi Building & Town Planning Regulations 2002.")

with st.sidebar:
    st.header("About")
    st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
    st.warning("This is a pre-check and decision-support tool. It does not replace a licensed engineer, "
               "architect, or the approval of the relevant authority. The source text does not include "
               "recent amendments and some tables are incomplete. Only residential houses/bungalows "
               "can be checked right now.")


def show_verdict(result):
    if result.get("status") == "incomplete":
        st.warning("A full verdict is not possible yet. These numbers were not found on the drawing: "
                   + ", ".join(result["missing"]) + ". Enter them in the correction box above.")
        return
    if result.get("status") == "data_not_loaded":
        st.warning(result["message"])
        return
    st.caption(f"Plot area: {result['plot_area_sqft']:.0f} sq ft (1 sq yard = 9 sq ft)")
    if result["failed"]:
        st.error("NOT compliant on these items: " + ", ".join(result["failed"]))
    else:
        st.success("Compliant on all checked items (pre-check only).")
    if result["needs_manual_check"]:
        st.info("Needs manual verification: " + ", ".join(result["needs_manual_check"]))
    df = pd.DataFrame([
        {"Check": c["check"], "Limit": str(c["limit"]), "Proposed": str(c["proposed"]),
         "Result": c["result"].replace("_", " "), "Clause": c["clause"]}
        for c in result["checks"]
    ])
    st.dataframe(df, use_container_width=True, hide_index=True)
    with st.expander("Caveats", expanded=True):
        for cv in result["caveats"]:
            st.write("- " + cv)
    st.download_button("Download report (Markdown)", plan_report_markdown(result),
                       file_name="design_check_report.md")


tab_draw, tab_ask = st.tabs(["Review a drawing or PDF", "Ask the regulations"])

with tab_draw:
    st.write("Upload a drawing, site plan or PDF. The AI only READS the numbers written on it; "
             "the compliance check is done by code from the regulation tables.")
    upload = st.file_uploader("Drawing (image or PDF)", type=["png", "jpg", "jpeg", "webp", "pdf"])
    if upload is not None:
        if upload.name.lower().endswith(".pdf"):
            st.caption(f"PDF uploaded: {upload.name}")
        else:
            st.image(upload, caption=upload.name, use_container_width=True)
        if st.button("Review this drawing", type="primary"):
            with st.spinner("Reading the drawing and checking it against KBTPR..."):
                extraction, err = extract_plan(upload.getvalue(), upload.name)
            if err:
                st.error(err)
            else:
                st.session_state["extraction"] = extraction
                st.session_state["extraction_name"] = upload.name
                st.session_state["eid"] = st.session_state.get("eid", 0) + 1

    extraction = st.session_state.get("extraction")
    if upload is not None and extraction is not None and st.session_state.get("extraction_name") == upload.name:
        eid = st.session_state["eid"]
        base_vals, notes = values_from_extraction(extraction)

        st.subheader("What was read from the drawing")
        rows = []
        for key, label, kind in FIELD_SPECS:
            r = getattr(extraction, key)
            rows.append({"Item": label,
                         "Read from drawing": (f"{r.value} {r.unit}".strip() if r.value is not None else "-"),
                         "Converted": (str(base_vals[key]) if base_vals[key] is not None else notes[key]),
                         "Evidence": r.evidence, "Confidence": r.confidence})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        if extraction.notes:
            st.caption("Notes from the reader: " + extraction.notes)
        st.info("Reading drawings can go wrong. Compare the table with your drawing. "
                "If a number is wrong or missing, correct it below and the check is repeated.")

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

        st.subheader("Verdict")
        is_house = st.checkbox("This is a residential house/bungalow",
                               value=(extraction.building_type == "residential_house"), key=f"house_{eid}")
        if not is_house:
            st.warning(f"The drawing looks like: {extraction.building_type.replace('_', ' ')} "
                       f"({extraction.building_type_evidence}). Only residential houses/bungalows can be "
                       "checked right now, so no verdict is given. Tick the box above if this is a house.")
        else:
            show_verdict(run_check(vals))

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
