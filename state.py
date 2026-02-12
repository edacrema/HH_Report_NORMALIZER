"""
TypedDict state definition for the LangGraph pipeline.
All data flows through this state between graph nodes.
"""

from typing import TypedDict, Optional


class HotspotState(TypedDict):
    # --- Input ---
    file_bytes: bytes
    file_name: str

    # --- Step 1: File Reader output ---
    sheet_name: Optional[str]
    headers_preview: Optional[str]  # Text repr of headers for UI display

    # --- Step 2: Column Mapper output ---
    column_mapping: Optional[dict]  # {"S1": col_idx, "S2": col_idx, ..., "COUNTRY_COL": idx, ...}
    data_start_row: Optional[int]

    # --- Step 3: Data Extractor output ---
    raw_data: Optional[dict]       # {indicator_id: {country_name: raw_value, ...}}
    countries: Optional[list]       # All country names in order
    iso_codes: Optional[dict]       # {country_name: iso3_code}
    regions: Optional[dict]         # {country_name: region_name}
    countries_with_data_count: Optional[int]

    # --- Steps 4-5: Normalizer output ---
    scores: Optional[dict]          # {country_name: {S1: score, S2: score, ..., B1: score}}
    hotspot_candidates: Optional[list]  # Country names flagged as hotspots
    normalization_summary: Optional[dict]  # {indicator: {countries_scored: int}}

    # --- Step 6: Output Generator output ---
    output_bytes: Optional[bytes]   # Excel file as bytes

    # --- Step 7: Validator output ---
    validation_result: Optional[dict]  # {"passed": bool, "issues": [...], "summary": str}

    # --- Metadata ---
    current_step: str
    warnings: list                  # List of warning strings accumulated across steps
    error: Optional[str]            # If set, downstream nodes should skip
    step_log: list                  # List of (step_name, status, detail) for UI progress
