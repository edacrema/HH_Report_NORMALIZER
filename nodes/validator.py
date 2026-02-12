"""
Graph node: LLM-assisted validation sanity check.
Selects sample countries and verifies scores against raw values.
"""

import numpy as np

from utils.llm import call_llm_json
from utils.config import (
    VALIDATION_SYSTEM_PROMPT,
    VALIDATION_USER_PROMPT,
    ALL_INDICATORS,
    OUTPUT_HEADERS,
)


def run_validator(state: dict) -> dict:
    """
    Use LLM to sanity-check the normalized output.
    Non-fatal: validation failure stores result but does not block output.
    """
    if state.get("error"):
        return {}

    step_log = list(state.get("step_log", []))
    warnings = list(state.get("warnings", []))

    step_log.append(("Validating results", "running", "Running LLM validation..."))

    try:
        scores = state["scores"]
        raw_data = state["raw_data"]
        countries = state["countries"]
        hotspot_candidates = state.get("hotspot_candidates", [])

        # Select ~10 sample countries for validation
        sample_countries = _select_sample_countries(scores, countries, hotspot_candidates)

        # Build the sample table for the LLM
        sample_table = _build_sample_table(sample_countries, raw_data, scores)

        # Call LLM
        user_prompt = VALIDATION_USER_PROMPT.format(sample_table=sample_table)
        validation_result = call_llm_json(VALIDATION_SYSTEM_PROMPT, user_prompt)

        passed = validation_result.get("passed", True)
        summary = validation_result.get("summary", "Validation complete.")

        if passed:
            step_log.append(("Validating results", "completed", f"PASS: {summary}"))
        else:
            step_log.append(("Validating results", "warning", f"FAIL: {summary}"))
            warnings.append(f"Validation failed: {summary}")

        return {
            "validation_result": validation_result,
            "current_step": "validated",
            "step_log": step_log,
            "warnings": warnings,
        }

    except Exception as e:
        # Validation failure is non-fatal
        step_log.append(("Validating results", "warning", f"Validation check failed: {e}"))
        warnings.append(f"Validation check failed: {e}. Output is still available.")
        return {
            "validation_result": {
                "passed": False,
                "issues": [],
                "summary": f"Validation could not be completed: {e}",
            },
            "current_step": "validated",
            "step_log": step_log,
            "warnings": warnings,
        }


def _select_sample_countries(scores: dict, countries: list, hotspot_candidates: list) -> list:
    """
    Select ~10 sample countries covering a range of score profiles:
    - 2-3 with score 5 on at least one indicator
    - 2-3 with score 1 on at least one indicator
    - 2-3 with mixed scores
    - 1-2 with all zeros (no data)
    """
    score_5_countries = []
    score_1_countries = []
    all_zero_countries = []
    mixed_countries = []

    for country in countries:
        country_scores = scores.get(country, {})
        score_values = [v for v in country_scores.values() if v != 0]

        if not score_values:
            all_zero_countries.append(country)
        elif 5 in score_values:
            score_5_countries.append(country)
        elif 1 in score_values:
            score_1_countries.append(country)
        else:
            mixed_countries.append(country)

    sample = []
    sample.extend(score_5_countries[:3])
    sample.extend(score_1_countries[:3])
    sample.extend(mixed_countries[:2])
    sample.extend(all_zero_countries[:2])

    return sample[:10]


def _build_sample_table(sample_countries: list, raw_data: dict, scores: dict) -> str:
    """Build a text table showing raw values and scores for sample countries."""
    lines = []

    # Header
    header_parts = ["Country"]
    for ind in ALL_INDICATORS:
        name = OUTPUT_HEADERS.get(ind, ind)
        header_parts.append(f"{ind} raw")
        header_parts.append(f"{ind} score")
    lines.append(" | ".join(header_parts))
    lines.append("-" * len(lines[0]))

    # Data rows
    for country in sample_countries:
        parts = [country]
        country_scores = scores.get(country, {})
        for ind in ALL_INDICATORS:
            raw_val = raw_data.get(ind, {}).get(country, np.nan)
            score_val = country_scores.get(ind, 0)
            if np.isnan(raw_val) if isinstance(raw_val, float) else False:
                parts.append("N/A")
            else:
                parts.append(str(raw_val))
            parts.append(str(score_val))
        lines.append(" | ".join(parts))

    return "\n".join(lines)
