"""
Graph node: Quintile normalization (Steps 3-5).
- Step 3: Compute quintile scores 1-5 for S1-S4, T1-T4
- Step 4: IPC5 binary flag (B1)
- Step 5: Hotspot pre-selection flag
"""

import numpy as np

from utils.config import (
    QUINTILE_INDICATORS,
    BINARY_INDICATOR,
    MIN_COUNTRIES_FOR_NORMALIZATION,
)


def run_normalizer(state: dict) -> dict:
    """
    Normalize raw indicator values to quintile scores (1-5).
    Apply IPC5 binary logic and hotspot pre-selection flag.
    """
    if state.get("error"):
        return {}

    step_log = list(state.get("step_log", []))
    warnings = list(state.get("warnings", []))

    step_log.append(("Normalizing indicators", "running", "Computing quintile scores..."))

    try:
        raw_data = state["raw_data"]
        countries = state["countries"]

        # Initialize scores dict: {country: {indicator: score}}
        scores = {country: {} for country in countries}
        normalization_summary = {}

        # --- Step 3: Quintile normalization for S1-S4, T1-T4 ---
        for indicator in QUINTILE_INDICATORS:
            if indicator not in raw_data:
                # Indicator not found in data — assign 0 to all
                for country in countries:
                    scores[country][indicator] = 0
                normalization_summary[indicator] = {"countries_scored": 0, "note": "not found in data"}
                continue

            indicator_data = raw_data[indicator]

            # Separate countries with and without data
            countries_with_data = []
            values_with_data = []
            for country in countries:
                val = indicator_data.get(country, np.nan)
                if not np.isnan(val):
                    countries_with_data.append(country)
                    values_with_data.append(val)

            n = len(values_with_data)

            if n == 0:
                # No data at all for this indicator
                for country in countries:
                    scores[country][indicator] = 0
                normalization_summary[indicator] = {"countries_scored": 0, "note": "all values missing"}
                warnings.append(f"{indicator}: all values missing, no scores assigned.")
                continue

            if n < MIN_COUNTRIES_FOR_NORMALIZATION:
                # Too few countries for meaningful quintiles
                for country in countries:
                    scores[country][indicator] = 0
                normalization_summary[indicator] = {"countries_scored": 0, "note": f"only {n} countries, need {MIN_COUNTRIES_FOR_NORMALIZATION}"}
                warnings.append(
                    f"{indicator}: only {n} countries have data (minimum {MIN_COUNTRIES_FOR_NORMALIZATION}). Skipped."
                )
                continue

            # Check for all identical values
            unique_vals = set(values_with_data)
            if len(unique_vals) == 1:
                for country in countries_with_data:
                    scores[country][indicator] = 3
                for country in countries:
                    if country not in scores or indicator not in scores.get(country, {}):
                        scores[country][indicator] = 0
                    elif scores[country].get(indicator) is None:
                        scores[country][indicator] = 0
                normalization_summary[indicator] = {"countries_scored": n, "note": "all identical, assigned score 3"}
                warnings.append(
                    f"{indicator}: all {n} values identical ({values_with_data[0]}), assigned score 3."
                )
                continue

            # Compute quintile scores
            quintile_scores = normalize_to_quintiles(countries_with_data, values_with_data)

            # Assign scores
            for country in countries:
                if country in quintile_scores:
                    scores[country][indicator] = quintile_scores[country]
                else:
                    scores[country][indicator] = 0  # No data

            normalization_summary[indicator] = {"countries_scored": n}

        # --- Step 4: IPC5 binary ---
        if BINARY_INDICATOR in raw_data:
            indicator_data = raw_data[BINARY_INDICATOR]
            ipc5_count = 0
            for country in countries:
                val = indicator_data.get(country, np.nan)
                if not np.isnan(val) and val > 0:
                    scores[country][BINARY_INDICATOR] = 5
                    ipc5_count += 1
                else:
                    scores[country][BINARY_INDICATOR] = 0
            normalization_summary[BINARY_INDICATOR] = {"countries_scored": ipc5_count, "note": "binary"}
        else:
            for country in countries:
                scores[country][BINARY_INDICATOR] = 0
            normalization_summary[BINARY_INDICATOR] = {"countries_scored": 0, "note": "not found in data"}

        # --- Step 5: Hotspot pre-selection ---
        hotspot_candidates = []
        for country in countries:
            if is_hotspot_candidate(scores[country]):
                hotspot_candidates.append(country)

        step_log.append(("Normalizing indicators", "completed", f"Scored {len(countries)} countries"))
        step_log.append(("Applying hotspot criteria", "completed", f"{len(hotspot_candidates)} hotspot candidates"))

        return {
            "scores": scores,
            "hotspot_candidates": hotspot_candidates,
            "normalization_summary": normalization_summary,
            "current_step": "normalized",
            "step_log": step_log,
            "warnings": warnings,
        }

    except Exception as e:
        step_log.append(("Normalizing indicators", "error", str(e)))
        return {
            "error": f"Normalization failed: {e}",
            "step_log": step_log,
            "warnings": warnings,
        }


def normalize_to_quintiles(countries: list, values: list) -> dict:
    """
    Normalize values to quintile scores 1-5.
    Conservative tie-breaking: identical values get identical scores.

    Uses percentile thresholds: P20, P40, P60, P80.
    value <= P20 -> 1
    P20 < value <= P40 -> 2
    P40 < value <= P60 -> 3
    P60 < value <= P80 -> 4
    value > P80 -> 5

    For ALL indicators, higher value = higher severity = higher score.

    Args:
        countries: list of country names (only those WITH data)
        values: list of corresponding numeric values

    Returns:
        dict {country_name: score} where score is 1-5
    """
    arr = np.array(values)

    p20 = np.percentile(arr, 20)
    p40 = np.percentile(arr, 40)
    p60 = np.percentile(arr, 60)
    p80 = np.percentile(arr, 80)

    scores = {}
    for country, val in zip(countries, values):
        if val <= p20:
            scores[country] = 1
        elif val <= p40:
            scores[country] = 2
        elif val <= p60:
            scores[country] = 3
        elif val <= p80:
            scores[country] = 4
        else:
            scores[country] = 5

    return scores


def is_hotspot_candidate(scores_dict: dict) -> bool:
    """
    A country is a hotspot candidate if:
    - At least ONE of its S1-S4/T1-T4 scores equals 5, OR
    - Its B1 (IPC5 binary) score equals 5
    """
    if scores_dict.get("B1", 0) == 5:
        return True

    for indicator in QUINTILE_INDICATORS:
        if scores_dict.get(indicator, 0) == 5:
            return True

    return False
