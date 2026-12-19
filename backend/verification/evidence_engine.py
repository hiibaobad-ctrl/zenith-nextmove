from math import isclose, ceil, isfinite
import networkx as nx

from backend.verification.independent_audit import independent_audit


def close(a, b):
    return isclose(
        float(a),
        float(b),
        rel_tol=1e-7,
        abs_tol=1e-6
    )


def verify_decision(result, forecast):

    checks = {}

    decision = result["recommendation"]
    baseline = result["baseline"]
    config = result["assumptions"]

    qty = decision["transfer_quantity"]
    discount = decision["discount"]

    source_stock = result["source_stock"]

    stores = {
        store["role"]: store
        for store in forecast["stores"]
    }

    source = stores["source"]
    receiver = stores["receiver"]

    checks["case_identity"] = (
        result["case_id"] == forecast["case_id"]
    )

    checks["store_identity"] = (
        result["source_store"] == source["store_id"]
        and result["receiving_store"] == receiver["store_id"]
        and result["source_store"] != result["receiving_store"]
    )

    checks["valid_quantity"] = (
        isinstance(qty, int)
        and not isinstance(qty, bool)
        and qty >= 0
    )

    checks["capacity"] = (
        qty <= config["capacity"]
    )

    checks["inventory"] = (
        qty <= source_stock
    )

    checks["source_reserve"] = (
        qty <= max(
            0,
            source_stock - config["source_reserve"]
        )
    )

    expected_source_stock = config["source_stock"]

    if expected_source_stock is None:

        expected_source_stock = ceil(
            source["forecast"]
            * config["units_per_normalized"]
            * config["source_stock_multiplier"]
        )

    checks["stock_assumption"] = (
        source_stock == expected_source_stock
    )

    checks["receiver_stock"] = (
        result["receiver_stock"] == config["receiver_stock"]
    )

    checks["delivery_feasibility"] = (
        qty == 0
        or config["transfer_minutes"]
        < config["remaining_minutes"]
    )

    checks["valid_discount"] = (
        discount in config["discounts"]
        and 0 <= discount < 1
    )

    expected_cost = (
        config["fixed_transfer_cost"]
        + qty * config["variable_transfer_cost"]
        if qty > 0 else 0.0
    )

    checks["transfer_cost"] = close(
        decision["transfer_cost_cny"],
        expected_cost
    )

    checks["baseline_identity"] = (
        baseline["transfer_quantity"] == 0
        and baseline["discount"] == 0
        and baseline["strategy"] == "hold"
    )

    expected_gain = (
        decision["expected_contribution_cny"]
        - baseline["expected_contribution_cny"]
    )

    checks["gain_arithmetic"] = close(
        decision["expected_gain_cny"],
        expected_gain
    )

    expected_score = (
        decision["expected_contribution_cny"]
        - config["risk_aversion"]
        * decision["maximum_regret_cny"]
    )

    checks["score_arithmetic"] = close(
        decision["risk_adjusted_score"],
        expected_score
    )

    checks["nonnegative_regret"] = (
        decision["maximum_regret_cny"] >= -1e-8
    )

    checks["finite_economic_values"] = all(
        isfinite(decision[key])
        for key in [
            "expected_contribution_cny",
            "maximum_regret_cny",
            "expected_gain_cny",
            "risk_adjusted_score"
        ]
    )

    checks["valid_forecast_intervals"] = all(
        0 <= store["lower"]
        <= store["forecast"]
        <= store["upper"]
        for store in stores.values()
    )

    scenarios = result["scenarios"]

    checks["scenario_probabilities"] = (
        len(scenarios) > 0
        and all(
            0 <= s["weight"] <= 1
            for s in scenarios
        )
        and close(
            sum(s["weight"] for s in scenarios),
            1
        )
    )

    checks["nonnegative_scenario_demand"] = all(
        s["source_demand"] >= 0
        and s["receiver_demand"] >= 0
        for s in scenarios
    )

    expected_limited = any(
        store["evidence_limited"]
        for store in stores.values()
    )

    checks["evidence_preserved"] = (
        result["limited_evidence"] == expected_limited
    )

    checks["human_review_preserved"] = (
        not expected_limited
        or result["requires_human_review"]
    )

    checks["assumptions_disclosed"] = (
        result["scenario_weights_are_assumed"] is True
        and result["data_mode"]
        == "model_forecast_simulated_operations"
    )

    checks["best_exported_strategy"] = (
        len(result["alternatives"]) > 0
        and all(
            decision["risk_adjusted_score"]
            >= alternative["risk_adjusted_score"] - 1e-7
            for alternative in result["alternatives"]
        )
    )

    # E018: independently reconstruct the complete economic decision.
    independent = independent_audit(result, forecast)

    for name, passed in independent["checks"].items():
        checks[f"independent_{name}"] = bool(passed)

    failed = [
        name for name, passed in checks.items()
        if not passed
    ]

    return {
        "passed": len(failed) == 0,
        "checks": checks,
        "failed": failed,
        "checks_count": len(checks)
    }


def build_evidence_graph(
    historical,
    forecast,
    result,
    verification
):

    graph = nx.DiGraph()

    def add(node_id, label, kind, value, source, status):

        graph.add_node(
            node_id,
            label=label,
            kind=kind,
            value=value,
            source=source,
            status=status
        )

    add(
        "historical",
        "Historical observations",
        "observed",
        {
            "date": historical["date"],
            "product_id": historical["product_id"],
            "city_id": historical["city_id"],
            "observations": historical["observations"]
        },
        "FreshRetailNet-50K / E001",
        "observed"
    )

    add(
        "model",
        "Demand estimation model",
        "model",
        {
            "model": forecast["model"],
            "features": 21
        },
        "E003",
        "trained"
    )

    for store in forecast["stores"]:

        role = store["role"]

        add(
            f"{role}_forecast",
            f"{role.title()} demand forecast",
            "predicted",
            {
                "store_id": store["store_id"],
                "forecast": store["forecast"],
                "unit": forecast["unit"]
            },
            "E003 / E005-A",
            "predicted"
        )

        add(
            f"{role}_uncertainty",
            f"{role.title()} uncertainty",
            "uncertainty",
            {
                "lower": store["lower"],
                "upper": store["upper"],
                "historical_days": store["historical_days"],
                "calibration_source":
                    store["calibration_source"],
                "calibration_samples":
                    store["calibration_group_samples"]
            },
            "E004 / E005-A",
            "limited" if store["evidence_limited"]
            else "group_calibrated"
        )

        graph.add_edge(
            "historical",
            f"{role}_forecast"
        )

        graph.add_edge(
            "model",
            f"{role}_forecast"
        )

        graph.add_edge(
            f"{role}_forecast",
            f"{role}_uncertainty"
        )

    add(
        "assumptions",
        "Operational assumptions",
        "assumed",
        result["assumptions"],
        "E005-B scenario configuration",
        "assumed"
    )

    add(
        "scenarios",
        "Simulated demand scenarios",
        "simulated",
        result["scenarios"],
        "E005-B scenario generator",
        "simulated"
    )

    add(
        "strategies",
        "Strategy comparison",
        "computed",
        {
            "evaluated": result["strategies_evaluated"],
            "alternatives": result["alternatives"]
        },
        "E005-B optimizer",
        "computed"
    )

    add(
        "objective",
        "Risk-adjusted decision score",
        "computed",
        {
            "expected_contribution":
                result["recommendation"][
                    "expected_contribution_cny"
                ],
            "maximum_regret":
                result["recommendation"][
                    "maximum_regret_cny"
                ],
            "risk_aversion":
                result["assumptions"]["risk_aversion"],
            "score":
                result["recommendation"][
                    "risk_adjusted_score"
                ]
        },
        "E005-B objective function",
        "computed"
    )

    add(
        "verification",
        "Operational verification",
        "verification",
        verification,
        "E007 verification module",
        "passed" if verification["passed"]
        else "failed"
    )

    add(
        "decision",
        "Recommended action",
        "decision",
        result["recommendation"],
        "E005-B / E007",
        "verified_checks" if verification["passed"]
        else "invalid"
    )

    add(
        "review",
        "Evidence review",
        "review",
        {
            "requires_review":
                result["requires_human_review"],
            "limited_evidence":
                result["limited_evidence"]
        },
        "E007",
        "review_required"
        if result["requires_human_review"]
        else "standard"
    )

    graph.add_edges_from([
        ("source_uncertainty", "scenarios"),
        ("receiver_uncertainty", "scenarios"),
        ("assumptions", "scenarios"),
        ("scenarios", "strategies"),
        ("assumptions", "strategies"),
        ("strategies", "objective"),
        ("objective", "verification"),
        ("assumptions", "verification"),
        ("verification", "decision"),
        ("objective", "decision"),
        ("decision", "review"),
        ("receiver_uncertainty", "review"),
        ("source_uncertainty", "review")
    ])

    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Evidence graph contains a cycle")

    required = [
        "historical",
        "model",
        "source_forecast",
        "receiver_forecast",
        "source_uncertainty",
        "receiver_uncertainty",
        "assumptions",
        "scenarios",
        "strategies",
        "objective",
        "verification"
    ]

    traceable = all(
        nx.has_path(graph, node, "decision")
        for node in required
    )

    return {
        "case_id": result["case_id"],
        "is_dag": True,
        "traceable": traceable,
        "node_count": graph.number_of_nodes(),
        "edge_count": graph.number_of_edges(),
        "nodes": [
            {"id": node, **attributes}
            for node, attributes in graph.nodes(data=True)
        ],
        "edges": [
            {
                "id": f"{source}-{target}",
                "source": source,
                "target": target
            }
            for source, target in graph.edges()
        ]
    }
