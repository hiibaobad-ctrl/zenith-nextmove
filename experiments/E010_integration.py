from pathlib import Path
import sys
import json
import hashlib
import time
import zipfile
import math

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.optimization.strategy_engine import optimize_case

from backend.resolution.resolution_engine import resolve_case

from backend.verification.evidence_engine import verify_decision

start = time.time()

OUT = ROOT / "results/E010"
OUT.mkdir(parents=True, exist_ok=True)

files = [
    "demo_cases.json",
    "case_forecasts.json",
    "strategy_decisions.json",
    "counterfactuals.json",
    "evidence_graphs.json",
    "resolution_decisions.json"
]

def load(name):

    path = ROOT / "contracts" / name

    data = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    indexed = {
        item["case_id"]: item
        for item in data
    }

    assert len(indexed) == len(data) == 10

    return indexed

def close(a, b):

    return math.isclose(
        float(a),
        float(b),
        rel_tol=1e-7,
        abs_tol=1e-6
    )

def section(name):
    print("\n" + "=" * 76)
    print(name)
    print("=" * 76)

section("NEXTMOVE | E010 — BACKEND INTEGRATION")

datasets = {
    name: load(name)
    for name in files
}

identifiers = set(datasets[files[0]])

assert all(
    set(data) == identifiers
    for data in datasets.values()
)

checks = []
timings = []

def check(name, passed):

    checks.append({
        "check": name,
        "passed": bool(passed)
    })

section("01 | CONTRACT VALIDATION")

manifest = {}

for name in files:

    path = ROOT / "contracts" / name

    size = path.stat().st_size

    digest = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    manifest[name] = {
        "bytes": size,
        "sha256": digest,
        "cases": len(datasets[name])
    }

    print(
        f"{name:32} | "
        f"{size / 1024:9.2f} KB | "
        f"{len(datasets[name])} cases"
    )

section("02 | END-TO-END DECISION REPLAY")

for case_id in sorted(identifiers):

    historical = datasets[files[0]][case_id]
    forecast = datasets[files[1]][case_id]
    decision = datasets[files[2]][case_id]
    counterfactual = datasets[files[3]][case_id]
    graph = datasets[files[4]][case_id]
    resolution = datasets[files[5]][case_id]

    begin = time.perf_counter()

    reproduced = optimize_case(forecast)

    repeated_resolution = resolve_case(forecast)

    elapsed = (
        time.perf_counter() - begin
    ) * 1000

    timings.append(elapsed)

    original = decision["recommendation"]
    replay = reproduced["recommendation"]

    check(
        f"{case_id}: source identity",
        historical["candidate_source_store"]
        == decision["source_store"]
    )

    check(
        f"{case_id}: receiver identity",
        historical["receiving_store"]
        == decision["receiving_store"]
    )

    check(
        f"{case_id}: product identity",
        historical["product_id"]
        == forecast["product_id"]
    )

    check(
        f"{case_id}: strategy replay",
        original["strategy"] == replay["strategy"]
    )

    check(
        f"{case_id}: transfer replay",
        original["transfer_quantity"]
        == replay["transfer_quantity"]
    )

    check(
        f"{case_id}: financial replay",
        close(
            original["expected_gain_cny"],
            replay["expected_gain_cny"]
        )
    )

    check(
        f"{case_id}: verification",
        verify_decision(
            decision,
            forecast
        )["passed"]
    )

    check(
        f"{case_id}: evidence traceability",
        graph["traceable"] and graph["is_dag"]
    )

    check(
        f"{case_id}: evidence decision consistency",
        next(
            node["value"]
            for node in graph["nodes"]
            if node["id"] == "decision"
        ) == original
    )

    check(
        f"{case_id}: counterfactual baseline",
        counterfactual["baseline"] == original
    )

    check(
        f"{case_id}: scenario count",
        len(counterfactual["counterfactuals"]) == 74
    )

    check(
        f"{case_id}: scenario constraints",
        all(
            0 <= item["updated_quantity"]
            <= item["maximum_transfer"]
            for item in counterfactual["counterfactuals"]
        )
    )

    check(
        f"{case_id}: resolution replay",
        resolution["resolution"]
        == repeated_resolution["resolution"]
    )

    check(
        f"{case_id}: investigation replay",
        resolution["recommended_investigation"]
        == repeated_resolution["recommended_investigation"]
    )

    check(
        f"{case_id}: information value replay",
        close(
            resolution["best_net_value_cny"],
            repeated_resolution["best_net_value_cny"]
        )
    )

    check(
        f"{case_id}: human review retained",
        decision["requires_human_review"]
        == resolution["requires_human_review"]
    )

    print(
        f"{case_id} | "
        f"{replay['strategy']:20} | "
        f"{resolution['resolution']:12} | "
        f"{elapsed:.3f} ms"
    )

section("03 | ACCEPTANCE REVIEW")

failed = [
    item for item in checks
    if not item["passed"]
]

print("Contracts:", len(files))
print("Cases:", len(identifiers))
print("Integration checks:", len(checks))
print("Passed:", len(checks)-len(failed))
print("Failed:", len(failed))

print(
    "Mean backend replay milliseconds:",
    round(sum(timings)/len(timings), 3)
)

print(
    "Maximum backend replay milliseconds:",
    round(max(timings), 3)
)

print(
    "Total contract size KB:",
    round(
        sum(
            info["bytes"]
            for info in manifest.values()
        ) / 1024,
        2
    )
)

for failure in failed:
    print("FAILED:", failure["check"])

report = {
    "experiment": "E010",
    "scope": "backend_contract_integration",
    "contracts": len(files),
    "cases": len(identifiers),
    "checks": len(checks),
    "passed": len(checks)-len(failed),
    "failed": failed,
    "mean_replay_ms":sum(timings)/len(timings),
    "maximum_replay_ms":max(timings),
    "public_website_tested": False,
    "runtime_seconds": round(time.time()-start, 3)
}

with (OUT / "report.json").open("w") as file:
    json.dump(report, file, indent=2)

with (OUT / "checks.json").open("w") as file:
    json.dump(checks, file, indent=2)

if failed:
    raise RuntimeError(
        "Integration checks failed. Package withheld."
    )

section("04 | PREPARING HAJAR DELIVERY PACKAGE")

with (OUT / "manifest.json").open("w") as file:
    json.dump(manifest, file, indent=2)

package = OUT / "NEXTMOVE_Hajar_Integration.zip"

with zipfile.ZipFile(
    package,
    mode="w",
    compression=zipfile.ZIP_DEFLATED
) as archive:

    for name in files:

        archive.write(
            ROOT / "contracts" / name,
            arcname=f"contracts/{name}"
        )

    archive.write(
        OUT / "manifest.json",
        arcname="manifest.json"
    )

    archive.write(
        OUT / "report.json",
        arcname="integration_report.json"
    )

with zipfile.ZipFile(package) as archive:

    assert archive.testzip() is None
    assert len(archive.namelist()) == 8

print("Package verified:", package)

print(
    "Compressed size KB:",
    round(package.stat().st_size / 1024, 2)
)

print("\nE010 BACKEND INTEGRATION COMPLETE")
