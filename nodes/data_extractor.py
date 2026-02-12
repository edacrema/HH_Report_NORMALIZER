"""
Graph node: Extract and clean numeric data for each indicator.
Handles N/A values, European comma notation, and mixed data types.
"""

import io
import pandas as pd
import numpy as np

from utils.config import ALL_INDICATORS


def run_data_extractor(state: dict) -> dict:
    """
    Extract clean numeric data for each indicator using the column mapping.
    """
    if state.get("error"):
        return {}

    step_log = list(state.get("step_log", []))
    warnings = list(state.get("warnings", []))

    step_log.append(("Extracting data", "running", "Cleaning and extracting numeric data..."))

    try:
        column_mapping = state["column_mapping"]
        data_start_row = state["data_start_row"]
        sheet_name = state["sheet_name"]
        file_bytes = state["file_bytes"]

        country_col = column_mapping.get("COUNTRY_COL", 0)
        iso_col = column_mapping.get("ISO_COL", 1)
        region_col = column_mapping.get("REGION_COL", 2)

        # Read the Excel file into a DataFrame (raw, no header)
        df = pd.read_excel(
            io.BytesIO(file_bytes),
            sheet_name=sheet_name,
            header=None,
            engine="openpyxl",
        )

        # Slice to data rows only
        df_data = df.iloc[data_start_row:].copy()
        df_data = df_data.reset_index(drop=True)

        # Extract country names, filter out empty rows
        df_data["_country"] = df_data.iloc[:, country_col].apply(
            lambda x: str(x).strip() if pd.notna(x) and str(x).strip() else None
        )
        df_data = df_data[df_data["_country"].notna()].copy()

        # Extract ISO codes and regions
        iso_codes = {}
        regions = {}
        for _, row in df_data.iterrows():
            country = row["_country"]
            if iso_col is not None:
                iso_val = row.iloc[iso_col]
                iso_codes[country] = str(iso_val).strip() if pd.notna(iso_val) else ""
            if region_col is not None:
                reg_val = row.iloc[region_col]
                regions[country] = str(reg_val).strip() if pd.notna(reg_val) else ""

        countries = df_data["_country"].tolist()

        # Extract raw data for each indicator
        raw_data = {}
        countries_with_any_data = set()

        for indicator in ALL_INDICATORS:
            col_idx = column_mapping.get(indicator)
            if col_idx is None:
                continue

            indicator_data = {}
            for _, row in df_data.iterrows():
                country = row["_country"]
                raw_val = row.iloc[col_idx]
                cleaned = _parse_numeric(raw_val)
                indicator_data[country] = cleaned
                if not np.isnan(cleaned):
                    countries_with_any_data.add(country)

            raw_data[indicator] = indicator_data

        countries_with_data_count = len(countries_with_any_data)

        step_log.append((
            "Extracting data",
            "completed",
            f"{len(countries)} countries found, {countries_with_data_count} with IPC data",
        ))

        return {
            "raw_data": raw_data,
            "countries": countries,
            "iso_codes": iso_codes,
            "regions": regions,
            "countries_with_data_count": countries_with_data_count,
            "current_step": "data_extracted",
            "step_log": step_log,
            "warnings": warnings,
        }

    except Exception as e:
        step_log.append(("Extracting data", "error", str(e)))
        return {
            "error": f"Data extraction failed: {e}",
            "step_log": step_log,
            "warnings": warnings,
        }


def _parse_numeric(value) -> float:
    """
    Parse a potentially messy numeric value to float.
    Handles: N/A, European comma notation, percentage signs, ranges, < notation.
    Returns np.nan for unparseable values.
    """
    if pd.isna(value):
        return np.nan

    s = str(value).strip()

    # Common missing-data markers
    if s in ("", "-", "N/A", "n/a", "NA", "N/a", "..", "#N/A", "#VALUE!", "#REF!"):
        return np.nan

    # Non-breaking space
    if s == "\xa0" or s == "\u00a0":
        return np.nan

    # Remove percentage sign
    s = s.replace("%", "").strip()

    # Handle "< X" or "> X" notation — use the value
    if s.startswith("<"):
        s = s[1:].strip()
    if s.startswith(">"):
        s = s[1:].strip()

    # Handle ranges like "10-20" (but not negative numbers like "-5")
    if "-" in s and not s.startswith("-"):
        # Check if it looks like a range (two numbers separated by -)
        parts = s.split("-")
        if len(parts) == 2:
            try:
                low = float(parts[0].strip().replace(",", "."))
                high = float(parts[1].strip().replace(",", "."))
                return (low + high) / 2.0
            except ValueError:
                pass

    # Handle European comma notation
    if "," in s and "." in s:
        # Both present: assume dot=thousands, comma=decimal (European)
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        # Only comma: heuristic based on digits after comma
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) == 3:
            s = s.replace(",", "")  # Thousands separator
        else:
            s = s.replace(",", ".")  # Decimal separator

    # Remove any remaining whitespace or non-breaking spaces
    s = s.replace("\xa0", "").replace(" ", "").strip()

    try:
        return float(s)
    except ValueError:
        return np.nan
