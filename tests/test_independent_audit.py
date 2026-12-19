from pathlib import Path
import copy
import json
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.optimization.strategy_engine import optimize_case
from backend.verification.independent_audit import independent_audit


with (ROOT / "contracts" / "case_forecasts.json").open(
    encoding="utf-8"
) as file:
    FORECASTS = json.load(file)


def get_forecast(case_id):
    return next(
        item for item in FORECASTS
        if item["case_id"] == case_id
    )


@pytest.mark.parametrize(
    "forecast",
    FORECASTS,
    ids=lambda x: x["case_id"]
)
def test_all_historical_cases_reconstruct(forecast):
    result = optimize_case(forecast)

    audit = independent_audit(result, forecast)

    assert audit["passed"], audit["failed"]
    assert audit["checks_count"] == 11


def make_result():
    forecast = get_forecast("NM-001")
    result = optimize_case(forecast)

    return forecast, copy.deepcopy(result)


@pytest.mark.parametrize(
    "attack",
    [
        "contribution",
        "transfer_cost",
        "inventory",
        "scenario_probability",
        "suboptimal_decision",
        "baseline"
    ]
)
def test_adversarial_manipulations_are_rejected(attack):
    forecast, result = make_result()

    if attack == "contribution":
        result["recommendation"]["expected_contribution_cny"] += 100

    elif attack == "transfer_cost":
        result["recommendation"]["transfer_cost_cny"] += 50

    elif attack == "inventory":
        result["recommendation"]["expected_unsold"] += 10

    elif attack == "scenario_probability":
        result["scenarios"][0]["weight"] += 0.01

    elif attack == "suboptimal_decision":
        result["recommendation"]["transfer_quantity"] = 0
        result["recommendation"]["strategy"] = "hold"

    elif attack == "baseline":
        result["baseline"] = copy.deepcopy(result["baseline"])
        result["baseline"]["expected_contribution_cny"] += 100

    audit = independent_audit(result, forecast)

    assert not audit["passed"], f"Attack escaped: {attack}"


def test_isolated_baseline_fails_its_own_check():
    forecast, result = make_result()

    result["baseline"] = copy.deepcopy(result["baseline"])
    result["baseline"]["expected_contribution_cny"] += 100

    audit = independent_audit(result, forecast)

    assert "baseline_economics" in audit["failed"]


def test_original_recommendation_passes():
    forecast, result = make_result()

    audit = independent_audit(result, forecast)

    assert audit["passed"]


def test_candidate_count_is_reconstructed():
    forecast, result = make_result()

    result["all_candidates"].pop()

    audit = independent_audit(result, forecast)

    assert "candidate_count" in audit["failed"]


def test_alternatives_are_reconstructed():
    forecast, result = make_result()

    result["alternatives"][0]["risk_adjusted_score"] += 100

    audit = independent_audit(result, forecast)

    assert "alternatives_reconstructed" in audit["failed"]
