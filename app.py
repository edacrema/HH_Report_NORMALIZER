"""
Streamlit entry point for the Hunger Hotspot Normalization Tool.
Single-page, no sidebar, top-to-bottom flow.
"""

import os
import sys
import streamlit as st
import pandas as pd

# Ensure the hotspot_agent directory is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from graph import hotspot_graph
from utils.config import OUTPUT_FILENAME_SUFFIX, ALL_INDICATORS, OUTPUT_HEADERS


# ---------------------------------------------------------------------------
# Helper Functions (must be defined before use in Streamlit's top-to-bottom execution)
# ---------------------------------------------------------------------------

def _render_step(step_name: str, status: str, detail):
    """Render a single step in the progress log."""
    icons = {
        "running": ":hourglass_flowing_sand:",
        "completed": ":white_check_mark:",
        "warning": ":warning:",
        "error": ":x:",
    }
    icon = icons.get(status, "")
    detail_str = str(detail) if detail else ""

    if status == "error":
        st.error(f"{icon} **{step_name}**: {detail_str}")
    elif status == "warning":
        st.warning(f"{icon} **{step_name}**: {detail_str}")
    else:
        st.write(f"{icon} **{step_name}**: {detail_str}")


def _render_results(state: dict, original_filename: str):
    """Render the results dashboard after pipeline completes."""
    st.divider()
    st.subheader("Results")

    countries = state.get("countries", [])
    hotspot_candidates = state.get("hotspot_candidates", [])
    countries_with_data = state.get("countries_with_data_count", 0)

    # --- Key Metrics ---
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Countries", len(countries))
    with col2:
        st.metric("Countries with IPC Data", countries_with_data)
    with col3:
        st.metric("Hotspot Candidates", len(hotspot_candidates))

    # --- Hotspot Candidates Table ---
    if hotspot_candidates:
        st.subheader("Hotspot Candidates")
        hotspot_df = _build_scores_dataframe(state, only_hotspots=True)
        if not hotspot_df.empty:
            # Sort by number of score-5 indicators (descending)
            indicator_cols = [OUTPUT_HEADERS.get(ind, ind) for ind in ALL_INDICATORS]
            existing_cols = [c for c in indicator_cols if c in hotspot_df.columns]
            hotspot_df["_score5_count"] = hotspot_df[existing_cols].apply(
                lambda row: (row == 5).sum(), axis=1
            )
            hotspot_df = hotspot_df.sort_values("_score5_count", ascending=False)
            hotspot_df = hotspot_df.drop(columns=["_score5_count"])

            styled = hotspot_df.style.map(
                _style_score, subset=existing_cols
            )
            st.dataframe(styled, width="stretch", hide_index=True)

    # --- Full Results Table ---
    with st.expander("View all countries"):
        full_df = _build_scores_dataframe(state, only_hotspots=False)
        if not full_df.empty:
            indicator_cols = [OUTPUT_HEADERS.get(ind, ind) for ind in ALL_INDICATORS]
            existing_cols = [c for c in indicator_cols if c in full_df.columns]
            styled = full_df.style.map(
                _style_score, subset=existing_cols
            )
            st.dataframe(styled, width="stretch", hide_index=True)

    # --- Column Mapping Details ---
    column_mapping = state.get("column_mapping")
    if column_mapping:
        with st.expander("Column mapping details"):
            mapping_rows = []
            for ind in ALL_INDICATORS:
                col_idx = column_mapping.get(ind)
                mapping_rows.append({
                    "Indicator": ind,
                    "Description": OUTPUT_HEADERS.get(ind, ind),
                    "Column Index": col_idx if col_idx is not None else "Not found",
                })
            for key in ["COUNTRY_COL", "ISO_COL", "REGION_COL"]:
                mapping_rows.append({
                    "Indicator": key,
                    "Description": key.replace("_COL", "").title(),
                    "Column Index": column_mapping.get(key, "Not found"),
                })
            mapping_rows.append({
                "Indicator": "DATA_START_ROW",
                "Description": "First data row",
                "Column Index": column_mapping.get("DATA_START_ROW", "Unknown"),
            })
            st.dataframe(pd.DataFrame(mapping_rows), width="stretch", hide_index=True)

    # --- Validation Result ---
    validation = state.get("validation_result")
    if validation:
        passed = validation.get("passed", True)
        summary = validation.get("summary", "")
        if passed:
            st.success(f"**Validation PASSED**: {summary}")
        else:
            st.error(f"**Validation FAILED**: {summary}")
            issues = validation.get("issues", [])
            if issues:
                for issue in issues:
                    severity = issue.get("severity", "warning")
                    desc = issue.get("description", "")
                    affected = issue.get("affected_countries", [])
                    st.write(f"- **[{severity.upper()}]** {desc}")
                    if affected:
                        st.caption(f"  Affected: {', '.join(affected)}")

    # --- Warnings ---
    all_warnings = state.get("warnings", [])
    if all_warnings:
        with st.expander(f"Processing warnings ({len(all_warnings)})"):
            for w in all_warnings:
                st.write(f"- {w}")

    # --- Download ---
    st.subheader("Download")
    output_bytes = state.get("output_bytes")
    if output_bytes:
        base_name = os.path.splitext(original_filename)[0]
        output_filename = f"{base_name}{OUTPUT_FILENAME_SUFFIX}.xlsx"

        st.download_button(
            label="Download Normalized Excel",
            data=output_bytes,
            file_name=output_filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )


def _build_scores_dataframe(state: dict, only_hotspots: bool = False) -> pd.DataFrame:
    """Build a pandas DataFrame of scores for display."""
    countries = state.get("countries", [])
    scores = state.get("scores", {})
    hotspot_candidates = state.get("hotspot_candidates", [])
    iso_codes = state.get("iso_codes", {})
    regions = state.get("regions", {})
    hotspot_set = set(hotspot_candidates)

    rows = []
    for country in countries:
        if only_hotspots and country not in hotspot_set:
            continue
        country_scores = scores.get(country, {})
        row = {
            "Country": country,
            "ISO3": iso_codes.get(country, ""),
            "Region": regions.get(country, ""),
            "Hotspot": "X" if country in hotspot_set else "",
        }
        for ind in ALL_INDICATORS:
            col_name = OUTPUT_HEADERS.get(ind, ind)
            row[col_name] = country_scores.get(ind, 0)
        rows.append(row)

    return pd.DataFrame(rows)


def _style_score(val):
    """Color-code score cells for Streamlit dataframe display."""
    if val == 5:
        return "background-color: #FF4444; color: white; font-weight: bold"
    elif val == 4:
        return "background-color: #FFA500; font-weight: bold"
    elif val == 3:
        return "background-color: #FFD700"
    elif val in (1, 2):
        return "background-color: #90EE90"
    elif val == 0:
        return "background-color: #E0E0E0"
    return ""


# ---------------------------------------------------------------------------
# Page Config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Hunger Hotspot Normalization",
    page_icon=":chart_with_upwards_trend:",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("Hunger Hotspot Normalization Tool")
st.markdown(
    "Upload a Data Matrix Excel file to normalize IPC food security indicators "
    "using the quintile methodology."
)

# ---------------------------------------------------------------------------
# File Upload
# ---------------------------------------------------------------------------
uploaded_file = st.file_uploader(
    "Upload Data Matrix (.xlsx)",
    type=["xlsx", "xls"],
    help="The Excel file should contain the HH Data Matrix with country-level IPC indicators.",
)

if uploaded_file:
    st.info(f"**{uploaded_file.name}** ({uploaded_file.size / 1024:.0f} KB)")

# ---------------------------------------------------------------------------
# Run Button + Processing
# ---------------------------------------------------------------------------
if uploaded_file and st.button("Run Normalization", type="primary"):
    file_bytes = uploaded_file.getvalue()

    # Build initial state
    initial_state = {
        "file_bytes": file_bytes,
        "file_name": uploaded_file.name,
        "sheet_name": None,
        "headers_preview": None,
        "column_mapping": None,
        "data_start_row": None,
        "raw_data": None,
        "countries": None,
        "iso_codes": None,
        "regions": None,
        "countries_with_data_count": None,
        "scores": None,
        "hotspot_candidates": None,
        "normalization_summary": None,
        "output_bytes": None,
        "validation_result": None,
        "current_step": "starting",
        "warnings": [],
        "error": None,
        "step_log": [],
    }

    # Run the graph
    with st.status("Processing...", expanded=True) as status_container:
        try:
            final_state = hotspot_graph.invoke(initial_state)
        except Exception as e:
            st.error(f"Pipeline failed with an unexpected error: {e}")
            final_state = None

        # Display step log
        if final_state and final_state.get("step_log"):
            for step_name, step_status, detail in final_state["step_log"]:
                _render_step(step_name, step_status, detail)

        # Update status container
        if final_state and final_state.get("error"):
            status_container.update(
                label=f"Pipeline failed: {final_state['error'][:80]}",
                state="error",
            )
        elif final_state:
            status_container.update(label="Pipeline complete!", state="complete")

    # --- Results Section ---
    if final_state and not final_state.get("error"):
        _render_results(final_state, uploaded_file.name)
    elif final_state and final_state.get("error"):
        st.error(f"**Error:** {final_state['error']}")
