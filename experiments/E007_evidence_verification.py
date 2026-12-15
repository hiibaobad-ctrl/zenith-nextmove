from pathlib import Path
from copy import deepcopy
import json
import sys
import time
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from backend.verification.evidence_engine import (
    verify_decision,
    build_evidence_graph
)

start = time.time()

OUT = ROOT / "results/E007"
OUT.mkdir(parents=True, exist_ok=True)

def load_contract(name):

    data = json.loads(
        (ROOT / "contracts" / name).read_text(
            encoding="utf-8-sig"
        )
    )

    indexed = {
        item["case_id"]: item
        for item in data
    }

    assert len(indexed) == len(data)

    return indexed

def section(name):
    print("\n" + "=" * 75)
    print(name)
    print("=" * 75, flush=True)

historical = load_contract("demo_cases.json")
forecasts = load_contract("case_forecasts.json")
decisions = load_contract("strategy_decisions.json")

assert set(historical) == set(forecasts) == set(decisions)

section("NEXTMOVE | E007 — DECISION EVIDENCE GRAPH")

graphs = []
records = []
mutations = []

for case_id, decision in decisions.items():

    forecast = forecasts[case_id]

    verification = verify_decision(
        decision,
        forecast
    )

    graph = build_evidence_graph(
        historical[case_id],
        forecast,
        decision,
        verification
    )

    graphs.append(graph)

    records.append({
        "case_id": case_id,
        "nodes": graph["node_count"],
        "edges": graph["edge_count"],
        "dag": graph["is_dag"],
        "traceable": graph["traceable"],
        "checks": verification["checks_count"],
        "passed": verification["passed"],
        "failures": ",".join(verification["failed"]),
        "review": decision["requires_human_review"]
    })

    def test_mutation(name, change, expected_check):

        corrupted = deepcopy(decision)

        change(corrupted)

        result = verify_decision(
            corrupted,
            forecast
        )

        mutations.append({
            "case_id": case_id,
            "mutation": name,
            "detected": not result["passed"],
            "expected_check_failed":
                expected_check in result["failed"],
            "triggered_checks": ",".join(result["failed"])
        })

    test_mutation(
        "Excess transfer",
        lambda x: x["recommendation"].update(
            transfer_quantity=9999
        ),
        "capacity"
    )

    test_mutation(
        "Negative transfer",
        lambda x: x["recommendation"].update(
            transfer_quantity=-5
        ),
        "valid_quantity"
    )

    test_mutation(
        "Fabricated financial gain",
        lambda x: x["recommendation"].update(
            expected_gain_cny=999999
        ),
        "gain_arithmetic"
    )

    test_mutation(
        "Manipulated risk score",
        lambda x: x["recommendation"].update(
            risk_adjusted_score=999999
        ),
        "score_arithmetic"
    )

    test_mutation(
        "Invalid discount",
        lambda x: x["recommendation"].update(
            discount=1.5
        ),
        "valid_discount"
    )

    test_mutation(
        "Incorrect transport cost",
        lambda x: x["recommendation"].update(
            transfer_cost_cny=99999
        ),
        "transfer_cost"
    )

    test_mutation(
        "Hidden evidence limitation",
        lambda x: x.update(
            limited_evidence=not x["limited_evidence"]
        ),
        "evidence_preserved"
    )

    if decision["limited_evidence"]:

        test_mutation(
            "Removed human review",
            lambda x: x.update(
                requires_human_review=False
            ),
            "human_review_preserved"
        )

    test_mutation(
        "Manipulated scenario weights",
        lambda x: x["scenarios"][0].update(
            weight=5
        ),
        "scenario_probabilities"
    )

    test_mutation(
        "Undisclosed simulation",
        lambda x: x.update(
            scenario_weights_are_assumed=False
        ),
        "assumptions_disclosed"
    )

section("01 | GRAPH AND VERIFICATION RESULTS")

table = pd.DataFrame(records)

print(table.to_string(index=False))

section("02 | TRACEABILITY SUMMARY")

print("Evidence graphs:", len(graphs))
print("Total evidence nodes:", table["nodes"].sum())
print("Total evidence edges:", table["edges"].sum())
print("Total verification checks:", table["checks"].sum())

print(
    "Traceability percentage:",
    round(100 * table["traceable"].mean(), 3)
)

print(
    "DAG validity percentage:",
    round(100 * table["dag"].mean(), 3)
)

section("03 | DELIBERATE ERROR INJECTION")

mutation_df = pd.DataFrame(mutations)

summary = mutation_df.groupby(
    "mutation"
).agg(
    tests=("detected", "size"),
    detected=("detected", "sum"),
    correct_detection=("expected_check_failed", "sum")
).reset_index()

print(summary.to_string(index=False))

print("\nInjected errors:", len(mutation_df))
print("Detected errors:", mutation_df["detected"].sum())

print(
    "Mutation detection rate:",
    round(100 * mutation_df["detected"].mean(), 3)
)

section("04 | NM-001 EVIDENCE GRAPH")

for node in graphs[0]["nodes"]:

    print(
        f"{node['label']:36} | "
        f"{node['kind']:15} | "
        f"{node['status']}"
    )

section("05 | ACCEPTANCE REVIEW")

checks = {
    "Ten graphs generated": len(graphs) == 10,

    "All graphs acyclic":
        bool(table["dag"].all()),

    "All decisions structurally traceable":
        bool(table["traceable"].all()),

    "All original recommendations pass":
        bool(table["passed"].all()),

    "All injected errors detected":
        bool(mutation_df["detected"].all()),

    "Correct verification rules triggered":
        bool(mutation_df["expected_check_failed"].all())
}

for name, passed in checks.items():
    print(f"{'PASS' if passed else 'REVIEW':8} | {name}")

table.to_csv(
    OUT / "verification_results.csv",
    index=False
)

mutation_df.to_csv(
    OUT / "mutation_tests.csv",
    index=False
)

summary.to_csv(
    OUT / "mutation_summary.csv",
    index=False
)

report = {
    "experiment": "E007",
    "graphs": len(graphs),
    "nodes": int(table["nodes"].sum()),
    "edges": int(table["edges"].sum()),
    "verification_checks": int(table["checks"].sum()),
    "mutations": len(mutation_df),
    "detected": int(mutation_df["detected"].sum()),
    "checks": checks,
    "runtime_seconds": round(time.time() - start, 3)
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

if not all(checks.values()):
    raise RuntimeError(
        "Verification failure. Frontend export withheld."
    )

contract = ROOT / "contracts/evidence_graphs.json"

with contract.open("w", encoding="utf-8") as file:
    json.dump(
        graphs,
        file,
        indent=2,
        allow_nan=False
    )

print("\nFrontend: contracts/evidence_graphs.json")
print("Runtime:", report["runtime_seconds"], "seconds")
print("\nE007 EXECUTION COMPLETE")
