from dataclasses import replace
from itertools import product

import numpy as np

from backend.optimization.strategy_engine import (
    simulate,
    build_scenarios
)


def operational_worlds(config):

    fast = max(0, config.transfer_minutes - 45)

    slow = min(
        config.remaining_minutes,
        config.transfer_minutes + 90
    )

    cheap = config.fixed_transfer_cost * 0.5
    expensive = config.fixed_transfer_cost * 2.0

    return [
        {
            "time_state": time_state,
            "cost_state": cost_state,
            "minutes": float(minutes),
            "fixed_cost": float(cost),
            "probability": 0.25
        }

        for (time_state, minutes), (cost_state, cost)
        in product(
            [("fast", fast), ("slow", slow)],
            [("cheap", cheap), ("expensive", expensive)]
        )
    ]


def investigation_options():

    return {
        "act_now": {
            "cost": 0.0,
            "delay": 0,
            "fields": []
        },

        "check_cost": {
            "cost": 1.0,
            "delay": 5,
            "fields": ["cost_state"]
        },

        "check_eta": {
            "cost": 1.0,
            "delay": 5,
            "fields": ["time_state"]
        },

        "check_both": {
            "cost": 2.5,
            "delay": 10,
            "fields": ["time_state", "cost_state"]
        },

        "perfect_information": {
            "cost": 0.0,
            "delay": 0,
            "fields": ["time_state", "cost_state"]
        }
    }


def resolve_operational(case, config, options=None):

    if config.source_stock is None:
        raise ValueError("Explicit source stock required")

    stores = {
        item["role"]: item
        for item in case["stores"]
    }

    demand = build_scenarios(
        stores["source"],
        stores["receiver"],
        config
    )

    worlds = operational_worlds(config)

    if options is None:
        options = investigation_options()

    maximum = min(
        config.capacity,
        max(0, config.source_stock - config.source_reserve)
    )

    quantities = list(range(maximum + 1))

    weights = np.array(
        [w["probability"] for w in worlds]
    )

    if not np.isclose(weights.sum(), 1):
        raise ValueError("Invalid world probabilities")

    tables = {}

    for delay in sorted({
        item["delay"] for item in options.values()
    }):

        matrix = np.zeros(
            (len(quantities), len(worlds))
        )

        for j, world in enumerate(worlds):

            arrival = world["minutes"] + delay

            updated = replace(
                config,
                transfer_minutes=arrival,
                fixed_transfer_cost=world["fixed_cost"]
            )

            for quantity in quantities:

                if (
                    quantity > 0
                    and arrival >= config.remaining_minutes
                ):

                    # Dispatch is cancelled if arrival
                    # would occur after closing.
                    executed_quantity = 0

                else:
                    executed_quantity = quantity

                matrix[quantity, j] = sum(
                    scenario["weight"]
                    * simulate(
                        executed_quantity,
                        0.0,
                        scenario,
                        config.source_stock,
                        updated
                    )["contribution"]

                    for scenario in demand
                )

        tables[delay] = matrix

    policies = {}

    for name, option in options.items():

        groups = {}

        for j, world in enumerate(worlds):

            observed = tuple(
                world[field]
                for field in option["fields"]
            )

            groups.setdefault(observed, []).append(j)

        matrix = tables[option["delay"]]

        actions = {}

        expected_value = 0.0

        for observed, indexes in groups.items():

            probability = weights[indexes].sum()

            posterior = (
                weights[indexes] / probability
            )

            scores = (
                matrix[:, indexes] @ posterior
            )

            best_quantity = int(np.argmax(scores))

            expected_value += (
                probability * float(scores[best_quantity])
            )

            for index in indexes:

                world = worlds[index]

                arrival = (
                    world["minutes"] + option["delay"]
                )

                executed = (
                    best_quantity
                    if arrival < config.remaining_minutes
                    else 0
                )

                actions[index] = {
                    "planned_quantity": best_quantity,
                    "executed_quantity": executed,
                    "observed": list(observed)
                }

        policies[name] = {
            "expected_value": (
                expected_value - option["cost"]
            ),
            "cost": option["cost"],
            "delay": option["delay"],
            "actions": actions
        }

    immediate_value = policies[
        "act_now"
    ]["expected_value"]

    actionable = [
        "act_now",
        "check_cost",
        "check_eta",
        "check_both"
    ]

    best = max(
        actionable,
        key=lambda name:
            policies[name]["expected_value"]
    )

    for policy in policies.values():

        policy["net_information_value"] = (
            policy["expected_value"]
            - immediate_value
        )

    return {
        "case_id": case["case_id"],
        "selected": best,
        "net_information_value": policies[
            best
        ]["net_information_value"],
        "perfect_information_value": policies[
            "perfect_information"
        ]["net_information_value"],
        "worlds": worlds,
        "policies": policies
    }
