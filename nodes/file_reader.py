"""
Graph node: Read the uploaded Excel file and identify the best sheet.
Extracts header rows and sample data for LLM column mapping.
"""

import io
import openpyxl


def run_file_reader(state: dict) -> dict:
    """
    Read the Excel file from state["file_bytes"].
    Identify the sheet most likely to be the Data matrix.
    Extract headers and sample data for the column mapper.
    """
    if state.get("error"):
        return {}

    step_log = list(state.get("step_log", []))
    warnings = list(state.get("warnings", []))

    step_log.append(("Reading file", "running", f"Reading {state['file_name']}..."))

    try:
        file_bytes = state["file_bytes"]
        wb = openpyxl.load_workbook(
            io.BytesIO(file_bytes), data_only=True, read_only=True
        )

        # Find the best sheet: prefer "Data matrix" by name, else pick the one
        # with the most data rows containing country-like data in column A.
        best_sheet = None
        best_score = -1

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            # Count rows with non-empty col A values (heuristic for country data)
            row_count = 0
            for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=200, max_col=1, values_only=True), 1):
                if row[0] is not None and str(row[0]).strip():
                    row_count += 1

            # Prefer sheets named "Data matrix" (case-insensitive)
            name_bonus = 100 if "data matrix" in sheet_name.lower() else 0
            score = row_count + name_bonus

            if score > best_score:
                best_score = score
                best_sheet = sheet_name

        wb.close()

        if best_sheet is None:
            return {
                "error": "Could not identify a valid data sheet in the uploaded file.",
                "step_log": step_log,
            }

        # Re-open in non-read-only mode to access merged cell info
        wb2 = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        ws = wb2[best_sheet]

        # Extract first 10 rows across all columns (up to 50 cols)
        max_col = min(ws.max_column or 50, 50)
        header_rows = []
        for row_idx in range(1, 11):
            row_data = []
            for col_idx in range(1, max_col + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                val = cell.value
                if val is not None:
                    val = str(val).replace("\n", " ").strip()[:100]
                row_data.append(val)
            header_rows.append(row_data)

        wb2.close()

        # Build text representation for LLM
        headers_text = _format_headers_for_llm(header_rows)

        step_log.append(("Reading file", "completed", f"Sheet: '{best_sheet}'"))

        return {
            "sheet_name": best_sheet,
            "headers_preview": headers_text,
            "current_step": "file_read",
            "step_log": step_log,
            "warnings": warnings,
        }

    except Exception as e:
        step_log.append(("Reading file", "error", str(e)))
        return {
            "error": f"Failed to read Excel file: {e}",
            "step_log": step_log,
            "warnings": warnings,
        }


def _format_headers_for_llm(header_rows: list) -> str:
    """Format header rows as a readable text table for the LLM."""
    lines = []
    for row_idx, row in enumerate(header_rows):
        non_empty = [
            (col_idx, val)
            for col_idx, val in enumerate(row)
            if val is not None
        ]
        if non_empty:
            entries = [f"Col {ci}: {v}" for ci, v in non_empty]
            lines.append(f"Row {row_idx + 1}: {' | '.join(entries)}")
        else:
            lines.append(f"Row {row_idx + 1}: [all empty]")
    return "\n".join(lines)
