
from math import ceil, isclose, isfinite
from itertools import product


TOLERANCE = 1e-6


def close(a, b):
    return isclose(
        float(a),
        float(b),
        rel_tol=1e-7,
        abs_tol=TOLERANCE
    )


def _demand_cases(store, scale):
    lower = store["lower"] * scale
    center = store["forecast"] * scale
    upper = store["upper"] * scale

    values = (lower, center, upper)

    if not all(isfinite(x) for x in values):
        raise ValueError("Non-finite forecast")

    if not 0 <= lower <= center <= upper:
        raise ValueError("Invalid forecast bounds")

    if store["evidence_limited"]:
        return [
            ("stress_low", 0.0, 0.10),
            ("low", lower, 0.20),
            ("central", center, 0.40),
            ("high", upper, 0.20),
            ("stress_high", max(upper, center * 1.5), 0.10)
        ]

    return [
        ("low", lower, 0.25),
        ("central", center, 0.50),
        ("high", upper, 0.25)
    ]


def _build_reference_scenarios(source, receiver, config):
    source_cases = _demand_cases(
        source,
        config["units_per_normalized"]
    )

    receiver_cases = _demand_cases(
        receiver,
        config["units_per_normalized"]
    )

    scenarios = []

    for left, right in product(
        source_cases,
        receiver_cases
    ):
        scenarios.append({
            "name": f"{left[0]}__{right[0]}",
            "source_demand": left[1],
            "receiver_demand": right[1],
            "weight": left[2] * right[2]
        })

    return scenarios


def _reference_outcome(
    quantity,
    discount,
    scenario,
    source_stock,
    config
):
    source_demand = scenario["source_demand"]
    receiver_demand = scenario["receiver_demand"]

    adjusted_source_demand = (
        source_demand
        * (1 + config["markdown_elasticity"] * discount)
    )

    source_sales = min(
        source_stock - quantity,
        adjusted_source_demand
    )

    arrival_fraction = min(
        1.0,
        config["transfer_minutes"]
        / config["remaining_minutes"]
    )

    demand_before_arrival = (
        receiver_demand * arrival_fraction
    )

    demand_after_arrival = (
        receiver_demand - demand_before_arrival
    )

    early_sales = min(
        config["receiver_stock"],
        demand_before_arrival
    )

    available_after_arrival = (
        config["receiver_stock"]
        - early_sales
        + quantity
    )

    late_sales = min(
        available_after_arrival,
        demand_after_arrival
    )

    receiver_sales = early_sales + late_sales

    source_unsold = (
        source_stock - quantity - source_sales
    )

    receiver_unsold = (
        config["receiver_stock"]
        + quantity
        - receiver_sales
    )

    unsold = max(
        0.0,
        source_unsold + receiver_unsold
    )

    unmet = (
        max(0.0, adjusted_source_demand - source_sales)
        + max(0.0, receiver_demand - receiver_sales)
    )

    transfer_cost = (
        config["fixed_transfer_cost"]
        + config["variable_transfer_cost"] * quantity
        if quantity > 0 else 0.0
    )

    source_revenue = (
        source_sales
        * config["selling_price"]
        * (1 - discount)
    )

    receiver_revenue = (
        receiver_sales * config["selling_price"]
    )

    contribution = (
        source_revenue
        + receiver_revenue
        - transfer_cost
        - unsold * config["disposal_cost"]
    )

    return {
        "source_sales": source_sales,
        "receiver_sales": receiver_sales,
        "source_unsold": source_unsold,
        "receiver_unsold": receiver_unsold,
        "unsold": unsold,
        "unmet": unmet,
        "transfer_cost": transfer_cost,
        "source_revenue": source_revenue,
        "receiver_revenue": receiver_revenue,
        "contribution": contribution
    }


def _strategy_name(quantity, discount, maximum):
    if quantity == 0 and discount == 0:
        return "hold"

    if quantity == 0:
        return "markdown"

    if discount > 0:
        return "hybrid"

    if quantity == maximum:
        return "maximum_transfer"

    return "partial_transfer"


def _reference_optimize(forecast, config):
    stores = {
        store["role"]: store
        for store in forecast["stores"]
    }

    source = stores["source"]
    receiver = stores["receiver"]

    source_stock = config["source_stock"]

    if source_stock is None:
        source_stock = ceil(
            source["forecast"]
            * config["units_per_normalized"]
            * config["source_stock_multiplier"]
        )

    maximum = min(
        config["capacity"],
        max(0, source_stock - config["source_reserve"])
    )

    if config["transfer_minutes"] >= config["remaining_minutes"]:
        maximum = 0

    scenarios = _build_reference_scenarios(
        source,
        receiver,
        config
    )

    if not close(
        sum(s["weight"] for s in scenarios),
        1.0
    ):
        raise ValueError("Invalid reference scenario probabilities")

    candidates = []

    for quantity, discount in product(
        range(maximum + 1),
        sorted(set(config["discounts"]))
    ):
        outcomes = [
            _reference_outcome(
                quantity,
                discount,
                scenario,
                source_stock,
                config
            )
            for scenario in scenarios
        ]

        candidates.append({
            "strategy": _strategy_name(
                quantity,
                discount,
                maximum
            ),
            "transfer_quantity": quantity,
            "discount": discount,
            "outcomes": outcomes
        })

    best_per_scenario = [
        max(
            candidate["outcomes"][i]["contribution"]
            for candidate in candidates
        )
        for i in range(len(scenarios))
    ]

    results = []

    for candidate in candidates:
        outcomes = candidate["outcomes"]

        def expected(metric):
            return sum(
                scenario["weight"] * outcome[metric]
                for scenario, outcome in zip(
                    scenarios,
                    outcomes
                )
            )

        profits = [
            outcome["contribution"]
            for outcome in outcomes
        ]

        regret = max(
            best - actual
            for best, actual in zip(
                best_per_scenario,
                profits
            )
        )

        expected_profit = expected("contribution")

        score = (
            expected_profit
            - config["risk_aversion"] * regret
        )

        results.append({
            "strategy": candidate["strategy"],
            "transfer_quantity": candidate["transfer_quantity"],
            "discount": candidate["discount"],
            "expected_contribution_cny": expected_profit,
            "worst_contribution_cny": min(profits),
            "maximum_regret_cny": regret,
            "expected_unsold": expected("unsold"),
            "expected_unmet": expected("unmet"),
            "transfer_cost_cny": expected("transfer_cost"),
            "risk_adjusted_score": score
        })

    baseline = next(
        row for row in results
        if row["strategy"] == "hold"
    )

    for row in results:
        row["expected_gain_cny"] = (
            row["expected_contribution_cny"]
            - baseline["expected_contribution_cny"]
        )

        row["unsold_reduction"] = (
            baseline["expected_unsold"]
            - row["expected_unsold"]
        )

    results.sort(
        key=lambda row: (
            -row["risk_adjusted_score"],
            row["transfer_quantity"],
            row["discount"]
        )
    )

    return results, scenarios, source_stock, maximum


def independent_audit(result, forecast):
    """
    Independently reconstruct the economic model and
    verify every candidate and the selected recommendation.
    """

    checks = {}

    try:
        config = result["assumptions"]

        candidates, scenarios, source_stock, maximum = (
            _reference_optimize(forecast, config)
        )

        actual_scenarios = result["scenarios"]

        checks["scenario_count"] = (
            len(actual_scenarios) == len(scenarios)
        )

        checks["scenario_reconstruction"] = (
            checks["scenario_count"]
            and all(
                actual["name"] == expected["name"]
                and close(
                    actual["source_demand"],
                    expected["source_demand"]
                )
                and close(
                    actual["receiver_demand"],
                    expected["receiver_demand"]
                )
                and close(
                    actual["weight"],
                    expected["weight"]
                )
                for actual, expected in zip(
                    actual_scenarios,
                    scenarios
                )
            )
        )

        checks["source_stock_reconstruction"] = (
            result["source_stock"] == source_stock
        )

        checks["maximum_transfer_reconstruction"] = (
            result["maximum_feasible_transfer"] == maximum
        )

        checks["candidate_count"] = (
            len(result["all_candidates"]) == len(candidates)
        )

        economic_fields = [
            "expected_contribution_cny",
            "worst_contribution_cny",
            "maximum_regret_cny",
            "expected_unsold",
            "expected_unmet",
            "transfer_cost_cny",
            "risk_adjusted_score",
            "expected_gain_cny",
            "unsold_reduction"
        ]

        expected_best = candidates[0]
        recommendation = result["recommendation"]

        checks["recommendation_matches_reference"] = (
            recommendation["strategy"] == expected_best["strategy"]
            and recommendation["transfer_quantity"]
            == expected_best["transfer_quantity"]
            and close(
                recommendation["discount"],
                expected_best["discount"]
            )
            and all(
                close(recommendation[key], expected_best[key])
                for key in economic_fields
            )
        )

        checks["recommendation_identity"] = (
            recommendation["strategy"] == expected_best["strategy"]
            and recommendation["transfer_quantity"]
            == expected_best["transfer_quantity"]
            and close(
                recommendation["discount"],
                expected_best["discount"]
            )
        )

        economic_fields = [
            "expected_contribution_cny",
            "worst_contribution_cny",
            "maximum_regret_cny",
            "expected_unsold",
            "expected_unmet",
            "transfer_cost_cny",
            "risk_adjusted_score",
            "expected_gain_cny",
            "unsold_reduction"
        ]

        checks["recommendation_economics"] = all(
            close(
                recommendation[key],
                expected_best[key]
            )
            for key in economic_fields
        )

        expected_hold = next(
            candidate for candidate in candidates
            if candidate["strategy"] == "hold"
            and candidate["transfer_quantity"] == 0
            and close(candidate["discount"], 0)
        )

        actual_baseline = result["baseline"]

        checks["baseline_economics"] = (
            actual_baseline["strategy"] == expected_hold["strategy"]
            and actual_baseline["transfer_quantity"]
            == expected_hold["transfer_quantity"]
            and close(
                actual_baseline["discount"],
                expected_hold["discount"]
            )
            and all(
                close(actual_baseline[key], expected_hold[key])
                for key in economic_fields
            )
        )

        checks["all_candidates_reconstructed"] = (
            len(result["all_candidates"]) == len(candidates)
            and all(
                actual["strategy"] == expected["strategy"]
                and actual["transfer_quantity"]
                == expected["transfer_quantity"]
                and close(
                    actual["discount"],
                    expected["discount"]
                )
                and all(
                    close(actual[key], expected[key])
                    for key in economic_fields
                )
                for actual, expected in zip(
                    result["all_candidates"],
                    candidates
                )
            )
        )

        expected_alternatives = {}

        for candidate in candidates:
            expected_alternatives.setdefault(
                candidate["strategy"],
                candidate
            )

        expected_alternatives = list(
            expected_alternatives.values()
        )

        actual_alternatives = result["alternatives"]

        checks["alternatives_reconstructed"] = (
            len(actual_alternatives)
            == len(expected_alternatives)
            and all(
                actual["strategy"] == expected["strategy"]
                and actual["transfer_quantity"]
                == expected["transfer_quantity"]
                and close(
                    actual["discount"],
                    expected["discount"]
                )
                and all(
                    close(actual[key], expected[key])
                    for key in economic_fields
                )
                for actual, expected in zip(
                    actual_alternatives,
                    expected_alternatives
                )
            )
        )

    except (
        KeyError,
        TypeError,
        ValueError,
        ZeroDivisionError,
        OverflowError
    ):
        checks["independent_reconstruction"] = False

    failed = [
        name for name, passed in checks.items()
        if not passed
    ]

    return {
        "passed": len(failed) == 0,
        "checks": checks,
        "failed": failed,
        "checks_count": len(checks),
        "audit_type": "independent_economic_reconstruction"
    }
