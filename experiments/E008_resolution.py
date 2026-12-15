from pathlib import Path
import sys
import json
import time
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.resolution.resolution_engine import (
    resolve_case,
    INVESTIGATIONS
)

start = time.time()

OUT = ROOT / "results/E008"
OUT.mkdir(parents=True, exist_ok=True)

cases = json.loads(
    (ROOT / "contracts/case_forecasts.json").read_text(
        encoding="utf-8-sig"
    )
)

def section(title):
    print("\n" + "=" * 76)
    print(title)
    print("=" * 76, flush=True)

section("NEXTMOVE | E008 — ADAPTIVE UNCERTAINTY RESOLUTION")

results = [
    resolve_case(case)
    for case in cases
]

summary = []
options = []

for result in results:

    summary.append({
        "case": result["case_id"],
        "immediate_quantity":
            result["immediate_action"]["quantity"],
        "EVPI": result["evpi_cny"],
        "resolution": result["resolution"],
        "investigation":
            result["recommended_investigation"],
        "net_value":
            result["best_net_value_cny"]
    })

    for option in result["options"]:

        options.append({
            "case": result["case_id"],
            "investigation": option["id"],
            "accuracy": option["accuracy"],
            "cost": option["cost_cny"],
            "delay": option["delay_minutes"],
            "gross_EVSI": option["gross_evsi_cny"],
            "delay_loss":
                option["modeled_delay_loss_cny"],
            "net_value": option["net_value_cny"]
        })

table = pd.DataFrame(summary)
option_table = pd.DataFrame(options)

section("01 | RESOLUTION DECISIONS")

print(table.round(4).to_string(index=False))

section("02 | INVESTIGATION VALUE COMPARISON")

comparison = option_table.groupby(
    "investigation"
).agg(
    mean_EVSI=("gross_EVSI", "mean"),
    mean_net_value=("net_value", "mean"),
    maximum_net_value=("net_value", "max"),
    worthwhile=(
        "net_value",
        lambda values: int((values > 1e-6).sum())
    )
)

print(comparison.round(5).to_string())

section("03 | NM-001 INFORMATION VALUE")

first = results[0]

print(
    "Immediate action:",
    first["immediate_action"]
)

print(
    "Value of perfect information:",
    round(first["evpi_cny"], 4)
)

print(
    "Resolution:",
    first["resolution"]
)

for option in first["options"]:

    print("\nInvestigation:", option["label"])

    print(
        "Gross EVSI:",
        round(option["gross_evsi_cny"], 4)
    )

    print(
        "Delay loss:",
        round(option["modeled_delay_loss_cny"], 4)
    )

    print(
        "Investigation cost:",
        option["cost_cny"]
    )

    print(
        "Net value:",
        round(option["net_value_cny"], 4)
    )

    for outcome in option["outcomes"]:

        action = outcome["revised_action"]

        print(
            f"  {outcome['signal']} | "
            f"P={outcome['probability']:.3f} | "
            f"{action['strategy']} | "
            f"quantity={action['quantity']} | "
            f"discount={action['discount']:.0%}"
        )

section("04 | MATHEMATICAL STRESS TESTS")

uninformative = [
    {
        **INVESTIGATIONS[0],
        "accuracy": 0.5,
        "cost_cny": 0.0,
        "delay_minutes": 0
    }
]

expensive = [
    {
        **INVESTIGATIONS[0],
        "cost_cny": 1000000.0
    }
]

zero_signal = [
    resolve_case(
        case,
        investigations=uninformative
    )
    for case in cases
]

high_cost = [
    resolve_case(
        case,
        investigations=expensive
    )
    for case in cases
]

checks = {

    "All ten cases processed":
        len(results) == 10,

    "Nonnegative perfect information value":
        all(
            result["evpi_cny"] >= 0
            for result in results
        ),

    "EVSI bounded by EVPI":
        all(
            0 <= option["gross_evsi_cny"]
            <= result["evpi_cny"] + 1e-6
            for result in results
            for option in result["options"]
        ),

    "Signal probabilities sum to one":
        all(
            np.isclose(
                sum(
                    outcome["probability"]
                    for outcome in option["outcomes"]
                ),
                1.0
            )
            for result in results
            for option in result["options"]
        ),

    "Posterior probabilities sum to one":
        all(
            np.isclose(
                sum(outcome["posterior_weights"]),
                1.0
            )
            for result in results
            for option in result["options"]
            for outcome in option["outcomes"]
        ),

    "Uninformative observations have zero EVSI":
        all(
            abs(
                result["options"][0]["gross_evsi_cny"]
            ) < 1e-6
            for result in zero_signal
        ),

    "Prohibitive investigation costs rejected":
        all(
            result["resolution"] == "act_now"
            for result in high_cost
        ),

    "Resolution follows net information value":
        all(
            (result["resolution"] == "investigate")
            == (result["options"][0]["net_value_cny"] > 1e-6)
            for result in results
        ),

    "Financial decomposition consistent":
        all(
            np.isclose(
                option["gross_evsi_cny"]
                - option["modeled_delay_loss_cny"]
                - option["cost_cny"],
                option["net_value_cny"],
                atol=1e-6
            )
            for result in results
            for option in result["options"]
        )
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

section("05 | RESOLUTION SUMMARY")

print(
    "Investigate:",
    int((table["resolution"] == "investigate").sum())
)

print(
    "Act immediately:",
    int((table["resolution"] == "act_now").sum())
)

print(
    "Total investigation options:",
    len(option_table)
)

print(
    "Investigations with positive net value:",
    int((option_table["net_value"] > 1e-6).sum())
)

print(
    "Mean best modeled information value:",
    round(table["net_value"].mean(), 5)
)

print(
    "Maximum modeled information value:",
    round(table["net_value"].max(), 5)
)

table.to_csv(
    OUT / "resolution_summary.csv",
    index=False
)

option_table.to_csv(
    OUT / "investigation_values.csv",
    index=False
)

comparison.to_csv(
    OUT / "investigation_comparison.csv"
)

report = {
    "experiment": "E008",
    "cases": len(results),
    "investigation_options": len(option_table),

    "investigate": int(
        (table["resolution"] == "investigate").sum()
    ),

    "act_now": int(
        (table["resolution"] == "act_now").sum()
    ),

    "mean_best_net_value": float(
        table["net_value"].mean()
    ),

    "checks": {
        key: bool(value)
        for key, value in checks.items()
    },

    "runtime_seconds": round(
        time.time() - start, 3
    )
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

if not all(checks.values()):
    raise RuntimeError("E008 checks require review")

contract = ROOT / "contracts/resolution_decisions.json"

with contract.open("w", encoding="utf-8") as file:
    json.dump(
        results,
        file,
        indent=2,
        allow_nan=False
    )

print("\nFrontend: contracts/resolution_decisions.json")
print("Runtime:", report["runtime_seconds"], "seconds")
print("\nE008 EXECUTION COMPLETE")
