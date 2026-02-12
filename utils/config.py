"""
Configuration constants, prompt templates, and formatting definitions
for the Hunger Hotspot Normalization Agent.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# LLM Configuration (Vertex AI)
# ---------------------------------------------------------------------------
MODEL = os.getenv("LLM_MODEL", "gemini-2.5-pro")
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
GCP_LOCATION = os.getenv("GCP_LOCATION", "us-central1")

# ---------------------------------------------------------------------------
# Normalization Constants
# ---------------------------------------------------------------------------
QUINTILE_THRESHOLDS = [20, 40, 60, 80]
MIN_COUNTRIES_FOR_NORMALIZATION = 5
IPC5_THRESHOLD = 0
OUTPUT_FILENAME_SUFFIX = "_normalized"

# Indicators that use quintile normalization (1-5)
QUINTILE_INDICATORS = ["S1", "S2", "S3", "S4", "T1", "T2", "T3", "T4"]

# Binary indicator
BINARY_INDICATOR = "B1"

# All indicators
ALL_INDICATORS = QUINTILE_INDICATORS + [BINARY_INDICATOR]

# ---------------------------------------------------------------------------
# Output Column Headers
# ---------------------------------------------------------------------------
OUTPUT_HEADERS = {
    "S1": "IPC3+ Absolute (score)",
    "S2": "IPC3+ Prevalence (score)",
    "S3": "IPC4 Absolute (score)",
    "S4": "IPC4 Prevalence (score)",
    "B1": "IPC5 (binary)",
    "T1": "IPC3+ Abs Change YoY (score)",
    "T2": "IPC3+ Rel Change YoY (score)",
    "T3": "IPC4 Abs Change YoY (score)",
    "T4": "IPC4 Rel Change YoY (score)",
}

# ---------------------------------------------------------------------------
# Excel Formatting
# ---------------------------------------------------------------------------
SCORE_COLORS = {
    5: "FF4444",   # Red
    4: "FFA500",   # Orange
    3: "FFD700",   # Yellow
    2: "90EE90",   # Green
    1: "90EE90",   # Green
    0: "E0E0E0",   # Grey
}

HOTSPOT_FILL_COLOR = "FFFF00"  # Yellow for "X" cells
HEADER_BG_COLOR = "003A5D"     # Dark blue (WFP navy)
HEADER_FONT_COLOR = "FFFFFF"   # White

# ---------------------------------------------------------------------------
# Column Mapping Prompt
# ---------------------------------------------------------------------------
COLUMN_MAPPING_SYSTEM_PROMPT = (
    "You are analyzing a food security data matrix from the FAO/WFP Hunger Hotspot report."
)

COLUMN_MAPPING_USER_PROMPT = """Below are the header rows and a few sample data rows from the Excel file.

Your task is to identify the column index (0-based) for each of the following 9 indicators. The column names may vary slightly between editions, so use semantic understanding rather than exact matching.

INDICATORS TO FIND:

S1 - Current absolute number of people in IPC/CH Phase 3 or above (Crisis or worse).
     Typical header patterns: "Absolute number of people in IPC3", "Projected/latest absolute number of people in IPC3"
     Expected values: large integers (thousands to millions)

S2 - Current prevalence (%) of people in IPC/CH Phase 3 or above.
     Typical header patterns: "% of people in IPC3 of population analysed"
     Expected values: decimals between 0 and 1 (e.g., 0.23 means 23%)

S3 - Current absolute number of people in IPC/CH Phase 4 (Emergency).
     Typical header patterns: "Absolute number of people in IPC4", "Projected/latest absolute number of people in IPC4"
     Expected values: large integers, generally smaller than S1

S4 - Current prevalence (%) of people in IPC/CH Phase 4.
     Typical header patterns: "% of people in IPC4 of population analysed"
     Expected values: decimals between 0 and 1, generally smaller than S2

B1 - Absolute number of people in IPC/CH Phase 5 (Catastrophe/Famine).
     Typical header patterns: "Absolute number of people in IPC5"
     Expected values: integers, often 0 for most countries
     NOTE: This is treated as BINARY (present/not present), not normalized to quintiles.

T1 - Year-on-year absolute change in IPC3+ numbers.
     Typical header patterns: "Absolute change in IPC3 (year-on-year)"
     Expected values: integers, can be negative (improvement) or positive (deterioration)

T2 - Year-on-year relative change in IPC3+ prevalence.
     Typical header patterns: "Relative change of IPC3 (year-on-year)", "Relative change IPC3"
     Expected values: small decimals, can be negative or positive (e.g., -0.05, 0.03)

T3 - Year-on-year absolute change in IPC4 numbers.
     Typical header patterns: "Absolute change in IPC4 (year-on-year)"
     Expected values: integers, can be negative or positive

T4 - Year-on-year relative change in IPC4 prevalence.
     Typical header patterns: "Relative change in IPC 4 (year-on-year)", "Relative change IPC4"
     Expected values: small decimals, can be negative or positive

ALSO IDENTIFY:
- COUNTRY_COL: The column containing country names (usually column 0)
- ISO_COL: The column containing ISO3 country codes (usually column 1)
- REGION_COL: The column containing region names (usually column 2)
- DATA_START_ROW: The first row containing actual country data (not headers)

IMPORTANT DISAMBIGUATION RULES:
- There are TWO sets of IPC3/IPC4 absolute numbers: the CURRENT/PROJECTED ones (S1, S3) and the PREVIOUS YEAR ones. Only map S1 and S3 to the current/projected columns, NOT the previous year columns.
- The "previous year" columns typically contain words like "Previous year" or "previous" in the header.
- The "change" columns (T1-T4) are COMPUTED columns showing the difference between current and previous year. They are separate from both the current and previous year columns.
- If headers span multiple rows, combine them to understand the full column name.

Respond in this exact JSON format:
{
  "S1": <column_index or null>,
  "S2": <column_index or null>,
  "S3": <column_index or null>,
  "S4": <column_index or null>,
  "B1": <column_index or null>,
  "T1": <column_index or null>,
  "T2": <column_index or null>,
  "T3": <column_index or null>,
  "T4": <column_index or null>,
  "COUNTRY_COL": <column_index>,
  "ISO_COL": <column_index>,
  "REGION_COL": <column_index>,
  "DATA_START_ROW": <row_index>,
  "SHEET_NAME": "<name of the sheet containing the data matrix>",
  "NOTES": "<any concerns, ambiguities, or missing indicators>"
}

Here are the headers and sample data:
{headers_and_data}"""

# ---------------------------------------------------------------------------
# Validation Prompt
# ---------------------------------------------------------------------------
VALIDATION_SYSTEM_PROMPT = (
    "You are validating the output of a food security normalization agent."
)

VALIDATION_USER_PROMPT = """The agent assigned quintile scores (1-5) to countries based on their IPC food security data, using the following methodology:

SCORING RULES:
- For indicators S1-S4 and T1-T4: percentile-based quintile scores using P20/P40/P60/P80 thresholds.
  Score 1 = value <= P20 (lowest severity), Score 5 = value > P80 (highest severity, worst ~20%).
  Score 0 = NO DATA available (the raw value was N/A or blank in the source file).
  IMPORTANT: A raw value of 0 IS valid data (e.g., 0 change year-on-year) and gets a quintile score (1-5), NOT score 0.
- For B1 (IPC Phase 5): BINARY scoring, not quintiles. Score 5 = any IPC5 population > 0. Score 0 = either no data OR IPC5 population is 0 (both mean no famine detected). This is by design.
- Conservative tie-breaking: identical values always receive identical scores. This can create uneven bin sizes (e.g., score 3 might have more countries than score 4 if many countries share the same value near the P60-P80 boundary). This is expected and correct.

Here is a sample of countries with their RAW values and ASSIGNED scores:

{sample_table}

Please check for the following issues:
1. DIRECTION: Higher raw values should correspond to higher scores. For absolute numbers and prevalence, more people = higher score. For year-on-year changes, positive values (deterioration) should score higher than negative values (improvement).
2. CONSISTENCY: Countries with similar raw values should have similar scores. Large jumps in score between close values suggest a problem.
3. SCALE: Each quintile score should cover roughly ~20% of countries with data, though conservative tie-breaking may shift this.
4. ZEROS: Score 0 means the raw data was N/A/blank. A raw value of 0 (zero) is valid data and should have a quintile score 1-5, not 0.

Only flag CLEAR errors, not expected consequences of the conservative tie-breaking methodology.

Respond in this exact JSON format:
{{
  "passed": true or false,
  "issues": [
    {{"severity": "warning or error", "description": "description of the issue", "affected_countries": ["country1", "country2"]}}
  ],
  "summary": "1-2 sentence overall assessment"
}}"""

# ---------------------------------------------------------------------------
# Keyword Fallback Patterns for Column Mapping
# ---------------------------------------------------------------------------
KEYWORD_FALLBACK = {
    "S1": {
        "must_contain": ["absolute", "ipc3"],
        "must_not_contain": ["previous", "change"],
    },
    "S2": {
        "must_contain": ["%", "ipc3"],
        "must_not_contain": ["previous", "change"],
    },
    "S3": {
        "must_contain": ["absolute", "ipc4"],
        "must_not_contain": ["previous", "change"],
    },
    "S4": {
        "must_contain": ["%", "ipc4"],
        "must_not_contain": ["previous", "change"],
    },
    "B1": {
        "must_contain": ["ipc5", "absolute"],
        "must_not_contain": [],
    },
    "T1": {
        "must_contain": ["change", "ipc3", "absolute"],
        "must_not_contain": [],
    },
    "T2": {
        "must_contain": ["change", "ipc3", "relative"],
        "must_not_contain": [],
    },
    "T3": {
        "must_contain": ["change", "ipc4", "absolute"],
        "must_not_contain": [],
    },
    "T4": {
        "must_contain": ["change", "ipc4", "relative"],
        "must_not_contain": [],
    },
}
