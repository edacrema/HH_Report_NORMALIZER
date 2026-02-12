"""
Graph node: LLM-assisted column identification with keyword fallback.
Maps ambiguous Excel headers to the 9 canonical indicators (S1-S4, B1, T1-T4).
"""

from utils.llm import call_llm_json
from utils.config import (
    COLUMN_MAPPING_SYSTEM_PROMPT,
    COLUMN_MAPPING_USER_PROMPT,
    KEYWORD_FALLBACK,
    ALL_INDICATORS,
)


def run_column_mapper(state: dict) -> dict:
    """
    Use LLM to map Excel column headers to indicator IDs.
    Falls back to keyword matching if LLM fails.
    """
    if state.get("error"):
        return {}

    step_log = list(state.get("step_log", []))
    warnings = list(state.get("warnings", []))

    step_log.append(("Identifying columns", "running", "Using LLM to map columns..."))

    headers_preview = state.get("headers_preview", "")

    try:
        # Try LLM-based mapping
        mapping = _llm_column_mapping(headers_preview)
        step_log.append(("Identifying columns", "completed", _summarize_mapping(mapping)))
    except Exception as e:
        # Fall back to keyword matching
        warnings.append(f"LLM column mapping failed ({e}). Using keyword fallback.")
        step_log.append(("Identifying columns", "warning", f"LLM failed: {e}. Using fallback."))
        try:
            mapping = _keyword_fallback_mapping(headers_preview)
            step_log.append(("Identifying columns", "completed", _summarize_mapping(mapping)))
        except Exception as e2:
            return {
                "error": f"Column mapping failed (both LLM and fallback): {e2}",
                "step_log": step_log,
                "warnings": warnings,
            }

    # Validate required fields
    if mapping.get("COUNTRY_COL") is None:
        return {
            "error": "Could not identify the Country column in the data.",
            "step_log": step_log,
            "warnings": warnings,
        }

    # Warn about missing indicators
    missing = [ind for ind in ALL_INDICATORS if mapping.get(ind) is None]
    if missing:
        warnings.append(f"Could not find columns for indicators: {', '.join(missing)}. They will be skipped.")

    data_start_row = mapping.get("DATA_START_ROW", 4)  # Default to row 4 (0-indexed)

    return {
        "column_mapping": mapping,
        "data_start_row": data_start_row,
        "current_step": "columns_mapped",
        "step_log": step_log,
        "warnings": warnings,
    }


def _llm_column_mapping(headers_preview: str) -> dict:
    """Call LLM to identify column mappings."""
    user_prompt = COLUMN_MAPPING_USER_PROMPT.format(
        headers_and_data=headers_preview
    )
    result = call_llm_json(COLUMN_MAPPING_SYSTEM_PROMPT, user_prompt)

    # Validate and normalize the response
    mapping = {}
    for key in ALL_INDICATORS + ["COUNTRY_COL", "ISO_COL", "REGION_COL", "DATA_START_ROW", "SHEET_NAME", "NOTES"]:
        val = result.get(key)
        if val is not None and key not in ("SHEET_NAME", "NOTES"):
            # Ensure column indices are integers
            try:
                mapping[key] = int(val)
            except (ValueError, TypeError):
                mapping[key] = None
        else:
            mapping[key] = val

    return mapping


def _keyword_fallback_mapping(headers_preview: str) -> dict:
    """
    Fall back to keyword-based column matching.
    Parses the headers_preview text to find columns by keyword patterns.
    """
    # Parse headers from the text preview
    # headers_preview format: "Row N: Col 0: header | Col 1: header | ..."
    columns = {}  # col_idx -> header_text (combined across rows)
    for line in headers_preview.split("\n"):
        if "Col " not in line:
            continue
        # Extract column entries
        parts = line.split(" | ")
        for part in parts:
            part = part.strip()
            # Match "Col N: text"
            if "Col " in part and ": " in part:
                try:
                    col_part = part[part.index("Col ") + 4:]
                    col_idx_str, header_text = col_part.split(": ", 1)
                    col_idx = int(col_idx_str)
                    existing = columns.get(col_idx, "")
                    columns[col_idx] = (existing + " " + header_text).strip().lower()
                except (ValueError, IndexError):
                    continue

    mapping = {
        "COUNTRY_COL": None,
        "ISO_COL": None,
        "REGION_COL": None,
        "DATA_START_ROW": None,
    }

    # Find country, ISO, region columns
    # Sort by column index to prefer earlier columns (country/ISO/region are typically 0/1/2)
    for col_idx in sorted(columns.keys()):
        header = columns[col_idx]
        if "country" in header and mapping["COUNTRY_COL"] is None:
            mapping["COUNTRY_COL"] = col_idx
        elif ("iso 3" in header or "iso3" in header or header.strip() == "iso") and mapping["ISO_COL"] is None:
            mapping["ISO_COL"] = col_idx
        elif "region" in header and mapping["REGION_COL"] is None:
            mapping["REGION_COL"] = col_idx

    # Find indicator columns using keyword patterns
    # Normalize headers: "IPC 4" -> "IPC4", "IPC 3" -> "IPC3", "IPC 5" -> "IPC5"
    normalized_columns = {}
    for col_idx, header in columns.items():
        normalized = header.replace("ipc 3", "ipc3").replace("ipc 4", "ipc4").replace("ipc 5", "ipc5")
        normalized_columns[col_idx] = normalized

    for indicator, patterns in KEYWORD_FALLBACK.items():
        best_col = None
        for col_idx, header in normalized_columns.items():
            must_contain = patterns["must_contain"]
            must_not_contain = patterns["must_not_contain"]

            if all(kw.lower() in header for kw in must_contain):
                if not any(kw.lower() in header for kw in must_not_contain):
                    best_col = col_idx
                    break

        mapping[indicator] = best_col

    # Heuristic for DATA_START_ROW: first row after headers that has
    # a country-like value. Default to row index 4 (5th row, 0-indexed).
    mapping["DATA_START_ROW"] = 4  # Conservative default matching observed data

    return mapping


def _summarize_mapping(mapping: dict) -> str:
    """Create a summary of the column mapping for display."""
    found = [ind for ind in ALL_INDICATORS if mapping.get(ind) is not None]
    missing = [ind for ind in ALL_INDICATORS if mapping.get(ind) is None]
    summary = f"Found {len(found)}/9 indicators"
    if missing:
        summary += f". Missing: {', '.join(missing)}"
    return summary
