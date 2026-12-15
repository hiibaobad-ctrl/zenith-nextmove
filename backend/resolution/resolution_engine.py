from dataclasses import replace
from itertools import product
import numpy as np

from backend.optimization.strategy_engine import (
    ScenarioConfig,
    optimize_case,
    simulate,
    strategy_name
)


INVESTIGATIONS = [
    {
        "id": "receiver_demand",
        "label": "Check receiving-store demand",
        "target": "receiver",
        "accuracy": 0.85,
        "cost_cny": 3.0,
        "delay_minutes": 10
    },
    {
        "id": "source_demand",
        "label": "Check source-store demand",
        "target": "source",
        "accuracy": 0.85,
        "cost_cny": 3.0,
        "delay_minutes": 10
    },
    {
        "id": "combined_demand",
        "label": "Check demand at both stores",
        "target": "both",
        "accuracy": 0.90,
        "cost_cny": 8.0,
        "delay_minutes": 20
    }
]


def payoff_matrix(case, config):

    result = optimize_case(case, config)

    scenarios = result["scenarios"]
    stock = result["source_stock"]
    maximum = result["maximum_feasible_transfer"]

    actions = []
    payoff = []

    for quantity, discount in product(
        range(maximum + 1),
        sorted(set(config.discounts))
    ):

        actions.append({
            "strategy": strategy_name(
                quantity,
                discount,
                maximum
            ),
            "quantity": quantity,
            "discount": discount
        })

        payoff.append([
            simulate(
                quantity,
                discount,
                scenario,
                stock,
                config
            )["contribution"]
            for scenario in scenarios
        ])

    weights = np.array([
        s["weight"] for s in scenarios
    ], dtype=float)

    return (
        actions,
        np.array(payoff, dtype=float),
        scenarios,
        weights
    )


def best_action(actions, matrix, weights):

    expected = matrix @ weights

    index = int(np.argmax(expected))

    return {
        **actions[index],
        "expected_contribution_cny":
            float(expected[index])
    }


def signal_likelihoods(
    scenarios,
    forecast,
    config,
    investigation
):

    accuracy = investigation["accuracy"]

    if not 0.5 <= accuracy <= 1:
        raise ValueError("Invalid signal accuracy")

    stores = {
        s["role"]: s
        for s in forecast["stores"]
    }

    targets = (
        ["source", "receiver"]
        if investigation["target"] == "both"
        else [investigation["target"]]
    )

    likelihoods = {}

    for observed in product(
        ["low", "high"],
        repeat=len(targets)
    ):

        label = "_".join(
            f"{role}_{signal}"
            for role, signal in zip(targets, observed)
        )

        probabilities = []

        for scenario in scenarios:

            p = 1.0

            for role, signal in zip(
                targets, observed
            ):

                center = (
                    stores[role]["forecast"]
                    * config.units_per_normalized
                )

                actual = scenario[
                    f"{role}_demand"
                ]

                true_class = (
                    "high" if actual >= center
                    else "low"
                )

                p *= (
                    accuracy
                    if signal == true_class
                    else 1 - accuracy
                )

            probabilities.append(p)

        likelihoods[label] = np.array(
            probabilities,
            dtype=float
        )

    combined = np.sum(
        list(likelihoods.values()),
        axis=0
    )

    assert np.allclose(combined, 1.0)

    return likelihoods


def resolve_case(
    case,
    config=None,
    investigations=None
):

    if config is None:
        config = ScenarioConfig()

    if investigations is None:
        investigations = INVESTIGATIONS

    original = optimize_case(case, config)

    actions, matrix, scenarios, prior = (
        payoff_matrix(case, config)
    )

    immediate = best_action(
        actions, matrix, prior
    )

    now_value = immediate[
        "expected_contribution_cny"
    ]

    perfect_value = float(
        np.max(matrix, axis=0) @ prior
    )

    evpi = perfect_value - now_value

    options = []

    for investigation in investigations:

        if (
            investigation["cost_cny"] < 0
            or investigation["delay_minutes"] < 0
        ):
            raise ValueError("Invalid investigation cost")

        likelihoods = signal_likelihoods(
            scenarios,
            case,
            config,
            investigation
        )

        delayed_config = replace(
            config,
            transfer_minutes=(
                config.transfer_minutes
                + investigation["delay_minutes"]
            )
        )

        (
            delayed_actions,
            delayed_matrix,
            delayed_scenarios,
            delayed_prior
        ) = payoff_matrix(case, delayed_config)

        assert scenarios == delayed_scenarios
        assert np.allclose(prior, delayed_prior)

        gross_value = 0.0
        delayed_value = 0.0
        outcomes = []

        for signal, likelihood in likelihoods.items():

            signal_probability = float(
                prior @ likelihood
            )

            if signal_probability <= 0:
                continue

            posterior = (
                prior * likelihood
                / signal_probability
            )

            assert np.isclose(
                posterior.sum(), 1.0
            )

            immediate_signal_action = best_action(
                actions,
                matrix,
                posterior
            )

            revised = best_action(
                delayed_actions,
                delayed_matrix,
                posterior
            )

            gross_value += (
                signal_probability
                * immediate_signal_action[
                    "expected_contribution_cny"
                ]
            )

            delayed_value += (
                signal_probability
                * revised["expected_contribution_cny"]
            )

            outcomes.append({
                "signal": signal,
                "probability": signal_probability,
                "revised_action": revised,
                "quantity_change": (
                    revised["quantity"]
                    - immediate["quantity"]
                ),
                "posterior_weights":
                    posterior.tolist()
            })

        gross_evsi = gross_value - now_value

        delay_loss = gross_value - delayed_value

        net_value = (
            delayed_value
            - now_value
            - investigation["cost_cny"]
        )

        if gross_evsi < -1e-6:
            raise ValueError("Negative gross EVSI")

        if gross_evsi > evpi + 1e-6:
            raise ValueError(
                "EVSI exceeds perfect information value"
            )

        options.append({
            **investigation,
            "gross_evsi_cny": max(0.0, gross_evsi),
            "modeled_delay_loss_cny": delay_loss,
            "net_value_cny": net_value,
            "outcomes": outcomes
        })

    options.sort(
        key=lambda item: item["net_value_cny"],
        reverse=True
    )

    best = options[0] if options else None

    investigate = (
        best is not None
        and best["net_value_cny"] > 1e-6
    )

    return {
        "case_id": case["case_id"],
        "mode": "simulated_information_acquisition",
        "objective": "expected_contribution",
        "risk_adjusted_reference":
            original["recommendation"],
        "immediate_action": immediate,
        "evpi_cny": max(0.0, evpi),
        "resolution": (
            "investigate"
            if investigate
            else "act_now"
        ),
        "recommended_investigation": (
            best["id"] if investigate else None
        ),
        "best_net_value_cny": (
            best["net_value_cny"]
            if investigate else 0.0
        ),
        "options": options,
        "signal_accuracy_is_assumed": True,
        "costs_are_assumed": True,
        "delay_model":
            "Additional minutes before transfer arrival",
        "requires_human_review":
            original["requires_human_review"]
    }
