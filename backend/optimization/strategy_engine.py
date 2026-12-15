from dataclasses import dataclass, asdict
from itertools import product
from math import ceil, isfinite


@dataclass(frozen=True)
class ScenarioConfig:

    units_per_normalized: float = 10.0

    selling_price: float = 18.0

    fixed_transfer_cost: float = 12.0

    variable_transfer_cost: float = 1.50

    disposal_cost: float = 1.0

    transfer_minutes: float = 60.0

    remaining_minutes: float = 300.0

    capacity: int = 30

    source_reserve: int = 2

    risk_aversion: float = 0.25

    markdown_elasticity: float = 1.2

    source_stock_multiplier: float = 1.30

    receiver_stock: int = 0

    source_stock: int | None = None

    discounts: tuple = (0.0, 0.1, 0.2, 0.3)


def validate_config(config):

    for name, value in asdict(config).items():

        if name == "discounts" or value is None:
            continue

        if not isfinite(value) or value < 0:
            raise ValueError(f"Invalid parameter: {name}")

    if config.remaining_minutes <= 0:
        raise ValueError("Selling window must be positive")

    if config.units_per_normalized <= 0:
        raise ValueError("Conversion factor must be positive")

    for name in (
        "capacity",
        "source_reserve",
        "receiver_stock",
        "source_stock"
    ):
        value = getattr(config, name)

        if value is not None and not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")

    if 0 not in config.discounts:
        raise ValueError("Zero discount must be included")

    if any(
        not 0 <= discount < 1
        for discount in config.discounts
    ):
        raise ValueError("Invalid discount level")


def demand_scenarios(store, scale):

    lower = store["lower"] * scale
    center = store["forecast"] * scale
    upper = store["upper"] * scale

    if not all(
        isfinite(x)
        for x in (lower, center, upper)
    ):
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


def build_scenarios(source, receiver, config):

    source_cases = demand_scenarios(
        source,
        config.units_per_normalized
    )

    receiver_cases = demand_scenarios(
        receiver,
        config.units_per_normalized
    )

    scenarios = []

    for left, right in product(
        source_cases, receiver_cases
    ):

        scenarios.append({
            "name": f"{left[0]}__{right[0]}",
            "source_demand": left[1],
            "receiver_demand": right[1],
            "weight": left[2] * right[2]
        })

    return scenarios


def strategy_name(quantity, discount, maximum):

    if quantity == 0 and discount == 0:
        return "hold"

    if quantity == 0:
        return "markdown"

    if discount > 0:
        return "hybrid"

    if quantity == maximum:
        return "maximum_transfer"

    return "partial_transfer"


def simulate(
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
        * (1 + config.markdown_elasticity * discount)
    )

    source_remaining = source_stock - quantity

    source_sales = min(
        source_remaining,
        adjusted_source_demand
    )

    arrival_fraction = min(
        1.0,
        config.transfer_minutes / config.remaining_minutes
    )

    before_arrival_demand = (
        receiver_demand * arrival_fraction
    )

    after_arrival_demand = (
        receiver_demand - before_arrival_demand
    )

    early_sales = min(
        config.receiver_stock,
        before_arrival_demand
    )

    available_after_arrival = (
        config.receiver_stock
        - early_sales
        + quantity
    )

    late_sales = min(
        available_after_arrival,
        after_arrival_demand
    )

    receiver_sales = early_sales + late_sales

    source_unsold = source_remaining - source_sales

    receiver_unsold = (
        config.receiver_stock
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
        config.fixed_transfer_cost
        + config.variable_transfer_cost * quantity
        if quantity > 0
        else 0.0
    )

    source_revenue = (
        source_sales
        * config.selling_price
        * (1 - discount)
    )

    receiver_revenue = (
        receiver_sales * config.selling_price
    )

    contribution = (
        source_revenue
        + receiver_revenue
        - transfer_cost
        - unsold * config.disposal_cost
    )

    return {
        "contribution": contribution,
        "source_sales": source_sales,
        "receiver_sales": receiver_sales,
        "unsold": unsold,
        "unmet": unmet,
        "transfer_cost": transfer_cost
    }


def optimize_case(case, config=None):

    if config is None:
        config = ScenarioConfig()

    validate_config(config)

    stores = {
        store["role"]: store
        for store in case["stores"]
    }

    source = stores["source"]
    receiver = stores["receiver"]

    source_stock = config.source_stock

    if source_stock is None:

        source_stock = ceil(
            source["forecast"]
            * config.units_per_normalized
            * config.source_stock_multiplier
        )

    maximum = min(
        config.capacity,
        max(0, source_stock - config.source_reserve)
    )

    if config.transfer_minutes >= config.remaining_minutes:
        maximum = 0

    scenarios = build_scenarios(
        source, receiver, config
    )

    if abs(sum(s["weight"] for s in scenarios) - 1) > 1e-9:
        raise ValueError("Invalid scenario weights")

    candidates = []

    for quantity, discount in product(
        range(maximum + 1),
        sorted(set(config.discounts))
    ):

        outcomes = [
            simulate(
                quantity,
                discount,
                scenario,
                source_stock,
                config
            )
            for scenario in scenarios
        ]

        candidates.append({
            "strategy": strategy_name(
                quantity, discount, maximum
            ),
            "transfer_quantity": quantity,
            "discount": discount,
            "outcomes": outcomes
        })

    best_by_scenario = [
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
                    scenarios, outcomes
                )
            )

        profits = [
            outcome["contribution"]
            for outcome in outcomes
        ]

        max_regret = max(
            best - actual
            for best, actual in zip(
                best_by_scenario, profits
            )
        )

        expected_profit = expected("contribution")

        score = (
            expected_profit
            - config.risk_aversion * max_regret
        )

        results.append({
            "strategy": candidate["strategy"],
            "transfer_quantity": candidate["transfer_quantity"],
            "discount": candidate["discount"],
            "expected_contribution_cny": expected_profit,
            "worst_contribution_cny": min(profits),
            "maximum_regret_cny": max_regret,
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

    best_per_strategy = {}

    for row in results:
        best_per_strategy.setdefault(
            row["strategy"], row
        )

    recommendation = results[0]

    return {
        "case_id": case["case_id"],
        "data_mode": "model_forecast_simulated_operations",
        "source_store": source["store_id"],
        "receiving_store": receiver["store_id"],
        "source_stock": source_stock,
        "receiver_stock": config.receiver_stock,
        "maximum_feasible_transfer": maximum,
        "strategies_evaluated": len(results),
        "scenarios_evaluated": len(scenarios),
        "simulation_count": len(results) * len(scenarios),
        "limited_evidence": bool(
            source["evidence_limited"]
            or receiver["evidence_limited"]
        ),
        "requires_human_review": bool(
            source["evidence_limited"]
            or receiver["evidence_limited"]
        ),
        "assumptions": asdict(config),
        "scenario_weights_are_assumed": True,
        "scenarios": scenarios,
        "recommendation": recommendation,
        "baseline": baseline,
        "alternatives": list(best_per_strategy.values()),
        "all_candidates": results
    }
