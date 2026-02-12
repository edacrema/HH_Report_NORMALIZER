"""
Graph node: Generate formatted Excel output with openpyxl.
Produces a color-coded workbook with normalized scores.
"""

import io
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from utils.config import (
    ALL_INDICATORS,
    OUTPUT_HEADERS,
    SCORE_COLORS,
    HOTSPOT_FILL_COLOR,
    HEADER_BG_COLOR,
    HEADER_FONT_COLOR,
)


def run_output_generator(state: dict) -> dict:
    """
    Generate a formatted Excel file from the normalized scores.
    Stores the file bytes in state["output_bytes"].
    """
    if state.get("error"):
        return {}

    step_log = list(state.get("step_log", []))
    warnings = list(state.get("warnings", []))

    step_log.append(("Generating output file", "running", "Creating formatted Excel..."))

    try:
        countries = state["countries"]
        scores = state["scores"]
        hotspot_candidates = state["hotspot_candidates"]
        iso_codes = state.get("iso_codes", {})
        regions = state.get("regions", {})

        output_bytes = generate_output_excel(
            countries, scores, hotspot_candidates, iso_codes, regions
        )

        step_log.append(("Generating output file", "completed", "Excel file ready"))

        return {
            "output_bytes": output_bytes,
            "current_step": "output_generated",
            "step_log": step_log,
            "warnings": warnings,
        }

    except Exception as e:
        step_log.append(("Generating output file", "error", str(e)))
        return {
            "error": f"Excel generation failed: {e}",
            "step_log": step_log,
            "warnings": warnings,
        }


def generate_output_excel(
    countries: list,
    scores: dict,
    hotspot_candidates: list,
    iso_codes: dict,
    regions: dict,
) -> bytes:
    """
    Generate the formatted Excel workbook.

    Output columns:
    A: Country | B: ISO3 | C: Region | D: Hotspot Candidate
    E-H: S1-S4 scores | I: B1 (IPC5 binary) | J-M: T1-T4 scores
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Normalized Scores"

    # Column order
    indicator_order = ["S1", "S2", "S3", "S4", "B1", "T1", "T2", "T3", "T4"]
    all_headers = ["Country", "ISO3", "Region", "Hotspot Candidate"] + [
        OUTPUT_HEADERS.get(ind, ind) for ind in indicator_order
    ]

    # --- Styles ---
    header_fill = PatternFill(
        start_color=HEADER_BG_COLOR, end_color=HEADER_BG_COLOR, fill_type="solid"
    )
    header_font = Font(name="Arial", bold=True, color=HEADER_FONT_COLOR, size=11)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center")

    # --- Write header row ---
    for col_idx, header in enumerate(all_headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = thin_border

    # --- Write data rows ---
    hotspot_set = set(hotspot_candidates)

    for row_idx, country in enumerate(countries, 2):
        country_scores = scores.get(country, {})
        is_hotspot = country in hotspot_set

        # Column A: Country
        cell = ws.cell(row=row_idx, column=1, value=country)
        cell.alignment = left_align
        cell.border = thin_border
        cell.font = Font(name="Arial", size=10)

        # Column B: ISO3
        cell = ws.cell(row=row_idx, column=2, value=iso_codes.get(country, ""))
        cell.alignment = center_align
        cell.border = thin_border
        cell.font = Font(name="Arial", size=10)

        # Column C: Region
        cell = ws.cell(row=row_idx, column=3, value=regions.get(country, ""))
        cell.alignment = left_align
        cell.border = thin_border
        cell.font = Font(name="Arial", size=10)

        # Column D: Hotspot Candidate
        cell = ws.cell(row=row_idx, column=4, value="X" if is_hotspot else "")
        cell.alignment = center_align
        cell.border = thin_border
        cell.font = Font(name="Arial", size=10)
        if is_hotspot:
            cell.fill = PatternFill(
                start_color=HOTSPOT_FILL_COLOR,
                end_color=HOTSPOT_FILL_COLOR,
                fill_type="solid",
            )
            cell.font = Font(name="Arial", size=10, bold=True)

        # Columns E-M: Indicator scores
        for ind_offset, indicator in enumerate(indicator_order):
            col = 5 + ind_offset
            score = country_scores.get(indicator, 0)
            cell = ws.cell(row=row_idx, column=col, value=score)
            cell.alignment = center_align
            cell.border = thin_border
            cell.font = Font(name="Arial", size=10)

            # Color coding
            color = SCORE_COLORS.get(score)
            if color:
                cell.fill = PatternFill(
                    start_color=color, end_color=color, fill_type="solid"
                )
                # White bold text for high scores
                if score >= 4:
                    cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")

    # --- Auto-fit column widths ---
    for col_idx in range(1, len(all_headers) + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 0
        for row_idx in range(1, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 35)

    # --- Freeze header row ---
    ws.freeze_panes = "A2"

    # --- Write to bytes ---
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()
