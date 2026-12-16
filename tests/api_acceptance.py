from pathlib import Path
import sys
import time
import json
import math

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)

checks = []
timings = []

def check(name, condition):

    checks.append({
        "name": name,
        "passed": bool(condition)
    })

    print(
        f"{'PASS' if condition else 'FAIL':6} | {name}"
    )


print("=" * 72)
print("NEXTMOVE | LIVE API ACCEPTANCE TEST")
print("=" * 72)

health = client.get("/api/health")

check(
    "API health",
    health.status_code == 200
    and health.json()["status"] == "healthy"
)

cases = client.get("/api/cases")

check(
    "Ten available cases",
    cases.status_code == 200
    and cases.json()["total"] == 10
)

check(
    "Unknown case rejected",
    client.get("/api/cases/NM-999").status_code == 404
)

check(
    "Invalid stock rejected",
    client.post(
        "/api/simulate",
        json={"source_stock": -10}
    ).status_code == 422
)

check(
    "Invalid risk preference rejected",
    client.post(
        "/api/simulate",
        json={"risk_aversion": 10}
    ).status_code == 422
)

for number in range(1, 11):

    case_id = f"NM-{number:03d}"

    original = client.get(
        f"/api/cases/{case_id}"
    )

    check(
        f"{case_id} historical case",
        original.status_code == 200
    )

    reference = original.json()[
        "decision"
    ]["recommendation"]

    start = time.perf_counter()

    response = client.post(
        "/api/simulate",
        json={"case_id": case_id}
    )

    timings.append(
        (time.perf_counter()-start)*1000
    )

    check(
        f"{case_id} live optimization",
        response.status_code == 200
    )

    decision = response.json()

    action = decision["recommendation"]

    check(
        f"{case_id} default contract replay",
        action["strategy"] == reference["strategy"]
        and action["transfer_quantity"]
        == reference["transfer_quantity"]
        and math.isclose(
            action["expected_gain_cny"],
            reference["expected_gain_cny"],
            abs_tol=1e-6
        )
    )

    check(
        f"{case_id} verified action",
        decision["verification"]["passed"]
    )

    delayed = client.post(
        "/api/simulate",
        json={
            "case_id": case_id,
            "transfer_minutes": 300
        }
    ).json()

    check(
        f"{case_id} late transfer protected",
        delayed["recommendation"][
            "transfer_quantity"
        ] == 0
    )

    zero = client.post(
        "/api/simulate",
        json={
            "case_id": case_id,
            "source_stock": 0
        }
    ).json()

    check(
        f"{case_id} zero inventory protected",
        zero["recommendation"][
            "transfer_quantity"
        ] == 0
    )

    combined = client.post(
        "/api/simulate",
        json={
            "case_id": case_id,
            "source_stock": 15,
            "receiver_stock": 2,
            "transfer_minutes": 180,
            "fixed_transfer_cost": 40,
            "risk_aversion": 0.6,
            "capacity": 8
        }
    )

    check(
        f"{case_id} simultaneous parameter changes",
        combined.status_code == 200
        and combined.json()["recommendation"][
            "transfer_quantity"
        ] <= 8
    )

    evidence = client.post(
        "/api/evidence",
        json={
            "case_id": case_id,
            "transfer_minutes": 180
        }
    ).json()

    check(
        f"{case_id} dynamic evidence graph",
        evidence["traceable"]
        and evidence["is_dag"]
    )

    resolution = client.post(
        "/api/resolve",
        json={"case_id": case_id}
    ).json()

    check(
        f"{case_id} demand resolution",
        resolution["resolution"]
        in ["act_now", "investigate"]
    )

    operational = client.post(
        "/api/operational-resolution",
        json={"case_id": case_id}
    ).json()

    check(
        f"{case_id} operational resolution",
        operational["selected"] in [
            "act_now",
            "check_cost",
            "check_eta",
            "check_both"
        ]
    )

print("\n" + "=" * 72)
print("FINAL API ACCEPTANCE")
print("=" * 72)

failed = [
    item for item in checks
    if not item["passed"]
]

print("Total checks:", len(checks))
print("Passed:", len(checks)-len(failed))
print("Failed:", len(failed))

print(
    "Mean local simulation latency:",
    round(sum(timings)/len(timings), 3),
    "ms"
)

print(
    "Maximum local simulation latency:",
    round(max(timings), 3),
    "ms"
)

OUT = ROOT / "results/API"
OUT.mkdir(parents=True, exist_ok=True)

report = {
    "checks": len(checks),
    "passed": len(checks)-len(failed),
    "failed": failed,
    "mean_local_latency_ms": sum(timings)/len(timings),
    "maximum_local_latency_ms": max(timings),
    "public_deployment_tested": False
}

with (OUT / "acceptance.json").open("w") as file:
    json.dump(report, file, indent=2)

if failed:
    raise RuntimeError("API acceptance failures")

print("\nAPI ACCEPTANCE COMPLETE")
