from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory
import subprocess
import hashlib
import json
import sys

ROOT = Path.cwd()

OUTPUT = ROOT / "results" / "production"
OUTPUT.mkdir(parents=True, exist_ok=True)

PACKAGE = OUTPUT / "NEXTMOVE_Production_Backend.zip"
TEMP_PACKAGE = OUTPUT / "NEXTMOVE_Production_Backend.tmp"

print("=" * 72)
print("NEXTMOVE | PRODUCTION BACKEND PACKAGING")
print("=" * 72)

files = {
    "deploy/api/Dockerfile": "Dockerfile",
    "deploy/api/requirements.txt": "requirements.txt",
}

backend_files = [
    "backend/api/main.py",
    "backend/optimization/strategy_engine.py",
    "backend/resolution/resolution_engine.py",
    "backend/resolution/operational_resolution.py",
    "backend/verification/evidence_engine.py",
]

contracts = [
    "demo_cases.json",
    "case_forecasts.json",
    "strategy_decisions.json",
    "counterfactuals.json",
    "evidence_graphs.json",
    "resolution_decisions.json",
]

for name in backend_files:
    files[name] = name

for name in contracts:
    path = f"contracts/{name}"
    files[path] = path

print("\n01 | REQUIRED FILES\n")

for source, destination in files.items():
    path = ROOT / source

    if not path.is_file():
        raise FileNotFoundError(source)

    if path.stat().st_size == 0:
        raise ValueError(f"Empty file: {source}")

    print(f"PASS | {destination}")

print("\n02 | JSON VALIDATION\n")

for name in contracts:
    path = ROOT / "contracts" / name
    data = json.loads(path.read_text(encoding="utf-8-sig"))

    if not data:
        raise ValueError(f"Empty contract: {name}")

    print(f"PASS | {name}")

print("\n03 | BUILDING PRODUCTION ARCHIVE\n")

with ZipFile(TEMP_PACKAGE, "w", ZIP_DEFLATED) as archive:
    for source, destination in files.items():
        archive.write(ROOT / source, destination)

with ZipFile(TEMP_PACKAGE) as archive:
    if archive.testzip() is not None:
        raise RuntimeError("Archive integrity failure")

    if set(archive.namelist()) != set(files.values()):
        raise RuntimeError("Unexpected archive contents")

    print("PASS | Archive integrity")
    print("PASS | Exact deployment file list")
    print("PASS | Raw datasets excluded")
    print("PASS | Training artifacts excluded")
    print("PASS | Virtual environment excluded")
    print("PASS | Environment files excluded")

    print("\n04 | ISOLATED PACKAGE TEST\n")

    with TemporaryDirectory() as temp:
        archive.extractall(temp)

        test_code = """
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from fastapi.testclient import TestClient
from backend.api.main import app

with TestClient(app) as client:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["cases_available"] == 10

    print("PASS | Packaged API health")

    for i in range(1, 11):
        case_id = f"NM-{i:03d}"

        result = client.post(
            "/api/simulate",
            json={"case_id": case_id}
        )

        assert result.status_code == 200, result.text
        data = result.json()

        assert data["case_id"] == case_id
        assert "recommendation" in data
        assert data["financial_values_simulated"] is True

        print(f"PASS | {case_id} packaged simulation")

    result = client.post(
        "/api/simulate",
        json={
            "case_id": "NM-001",
            "source_stock": 87,
            "transfer_minutes": 60,
            "risk_aversion": 0.25
        }
    )

    assert result.status_code == 200
    assert result.json()["recommendation"]["transfer_quantity"] == 21

    print("PASS | NM-001 expected transfer")

    late = client.post(
        "/api/simulate",
        json={
            "case_id": "NM-001",
            "transfer_minutes": 300
        }
    )

    assert late.status_code == 200
    assert late.json()["recommendation"]["transfer_quantity"] == 0

    print("PASS | Late delivery protection")

    invalid = client.post(
        "/api/simulate",
        json={"case_id": "NM-001", "source_stock": -1}
    )

    assert invalid.status_code == 422

    print("PASS | Invalid inventory rejected")
"""

        subprocess.run(
            [sys.executable, "-I", "-c", test_code],
            cwd=temp,
            check=True
        )

TEMP_PACKAGE.replace(PACKAGE)

digest = hashlib.sha256(PACKAGE.read_bytes()).hexdigest()

print("\n05 | FINAL PACKAGE\n")
print("Files:", len(files))
print("Compressed size KB:", round(PACKAGE.stat().st_size / 1024, 2))
print("SHA256:", digest)
print("Location:", PACKAGE)

print("\n" + "=" * 72)
print("PRODUCTION PACKAGE VERIFIED LOCALLY")
print("=" * 72)
