import pandas as pd
import streamlit as st

from src.agent import ask_guarded, NOT_FOUND, MODEL_BUSY
from src.rules import check_residential_plan, plan_report_markdown

st.set_page_config(page_title="Karachi Construction Regulations Assistant", layout="wide")
st.title("Karachi Construction Regulations Assistant (KBTPR 2002)")
st.caption("Answers come from the Karachi Building & Town Planning Regulations 2002 with clause citations. "
           "You can ask in English or Roman Urdu.")

with st.sidebar:
    st.header("About")
    st.write("Source: KBTPR 2002 (web copy, last updated 2014).")
    st.warning("This is a pre-check and decision-support tool. It does not replace a licensed engineer, "
               "architect, or the approval of the relevant authority. The source text does not include "
               "recent amendments and some tables are incomplete.")

tab_ask, tab_check = st.tabs(["Ask the regulations", "Check a residential design"])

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

with tab_check:
    st.write("Enter the design numbers of a residential house/bungalow. "
             "The checks are done by code from the regulation table, not by the AI.")
    with st.form("plan_form"):
        c1, c2, c3 = st.columns(3)
        plot = c1.number_input("Plot size (sq yards)", min_value=0.0, value=200.0, step=1.0)
        footprint = c2.number_input("Ground floor covered area (sq ft)", min_value=0.0, value=1100.0, step=10.0)
        total = c3.number_input("Total covered area, all floors (sq ft)", min_value=0.0, value=3400.0, step=10.0)
        c4, c5, c6, c7 = st.columns(4)
        front = c4.number_input("Front open space (ft)", min_value=0.0, value=5.0, step=0.5)
        rear = c5.number_input("Rear open space (ft)", min_value=0.0, value=7.0, step=0.5)
        left = c6.number_input("Left side open space (ft)", min_value=0.0, value=5.0, step=0.5)
        right = c7.number_input("Right side open space (ft)", min_value=0.0, value=0.0, step=0.5)
        c8, c9 = st.columns(2)
        height = c8.number_input("Height from plinth level (ft)", min_value=0.0, value=35.0, step=0.5)
        storeys = c9.number_input("Number of storeys", min_value=1, value=3, step=1)
        submitted = st.form_submit_button("Check design", type="primary")

    if submitted:
        result = check_residential_plan(plot, footprint, total, front, rear, left, right, height, int(storeys))
        if result.get("status") == "data_not_loaded":
            st.warning(result["message"])
        else:
            st.caption(f"Plot area: {result['plot_area_sqft']:.0f} sq ft (1 sq yard = 9 sq ft)")
            if result["failed"]:
                st.error("Failed checks: " + ", ".join(result["failed"]))
            else:
                st.success("All checked items pass.")
            if result["needs_manual_check"]:
                st.info("Needs manual verification: " + ", ".join(result["needs_manual_check"]))
            marks = {"PASS": "PASS", "FAIL": "FAIL", "MANUAL_CHECK": "MANUAL CHECK"}
            df = pd.DataFrame([
                {"Check": c["check"], "Limit": str(c["limit"]), "Proposed": str(c["proposed"]),
                 "Result": marks[c["result"]], "Clause": c["clause"]}
                for c in result["checks"]
            ])
            st.dataframe(df, use_container_width=True, hide_index=True)
            with st.expander("Caveats", expanded=True):
                for cv in result["caveats"]:
                    st.write("- " + cv)
            st.download_button("Download report (Markdown)", plan_report_markdown(result),
                               file_name="design_check_report.md")
