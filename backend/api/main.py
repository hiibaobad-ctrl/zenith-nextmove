from pathlib import Path
from typing import Optional
from dataclasses import asdict
import json
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from backend.optimization.strategy_engine import (
    ScenarioConfig,
    optimize_case
)

from backend.resolution.resolution_engine import (
    resolve_case
)

from backend.resolution.operational_resolution import (
    resolve_operational
)

from backend.verification.evidence_engine import (
    verify_decision,
    build_evidence_graph
)


ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"


def load_contract(filename):

    path = CONTRACTS / filename

    records = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    indexed = {
        item["case_id"]: item
        for item in records
    }

    if len(indexed) != len(records):
        raise ValueError(
            f"Duplicate case IDs in {filename}"
        )

    return indexed


historical = load_contract("demo_cases.json")
forecasts = load_contract("case_forecasts.json")
decisions = load_contract("strategy_decisions.json")
evidence = load_contract("evidence_graphs.json")
resolutions = load_contract("resolution_decisions.json")

if not all(
    set(data) == set(historical)
    for data in [
        forecasts,
        decisions,
        evidence,
        resolutions
    ]
):
    raise ValueError("Contract case IDs do not match")


app = FastAPI(
    title="NEXTMOVE Decision Intelligence API",
    description=(
        "Interactive strategy optimization, "
        "uncertainty resolution and evidence verification."
    ),
    version="1.0.0"
)


origins = [
    origin.strip()
    for origin in os.getenv(
        "NEXTMOVE_ORIGINS",
        "http://localhost:5173,"
        "http://localhost:5174,"
        "http://localhost:5175,"
        "http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)


class DecisionRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False
    )

    case_id: str = Field(
        default="NM-001",
        pattern=r"^NM-\d{3}$"
    )

    source_stock: Optional[int] = Field(
        default=None,
        ge=0,
        le=10000
    )

    receiver_stock: int = Field(
        default=0,
        ge=0,
        le=10000
    )

    selling_price: float = Field(
        default=18.0,
        gt=0,
        le=10000
    )

    fixed_transfer_cost: float = Field(
        default=12.0,
        ge=0,
        le=10000
    )

    variable_transfer_cost: float = Field(
        default=1.5,
        ge=0,
        le=1000
    )

    disposal_cost: float = Field(
        default=1.0,
        ge=0,
        le=1000
    )

    transfer_minutes: int = Field(
        default=60,
        ge=0,
        le=300
    )

    capacity: int = Field(
        default=30,
        ge=0,
        le=100
    )

    source_reserve: int = Field(
        default=2,
        ge=0,
        le=10000
    )

    risk_aversion: float = Field(
        default=0.25,
        ge=0,
        le=1
    )

    markdown_elasticity: float = Field(
        default=1.2,
        ge=0,
        le=5
    )

    source_stock_multiplier: float = Field(
        default=1.3,
        ge=0,
        le=5
    )

    allow_markdown: bool = True


def require_case(case_id):

    if case_id not in forecasts:
        raise HTTPException(
            status_code=404,
            detail="Unknown NEXTMOVE case."
        )

    return forecasts[case_id]


def make_config(request):

    values = request.model_dump(
        exclude={"case_id", "allow_markdown"}
    )

    values["discounts"] = (
        (0.0, 0.1, 0.2, 0.3)
        if request.allow_markdown
        else (0.0,)
    )

    return ScenarioConfig(**values)


def verified_decision(request):

    forecast = require_case(request.case_id)

    config = make_config(request)

    result = optimize_case(
        forecast,
        config
    )

    verification = verify_decision(
        result,
        forecast
    )

    if not verification["passed"]:

        raise HTTPException(
            status_code=500,
            detail={
                "message": "Decision verification failed",
                "checks": verification["failed"]
            }
        )

    result.pop("all_candidates", None)

    result["verification"] = verification

    result["forecast_mode"] = (
        "precomputed_historical_model_forecast"
    )

    result["decision_mode"] = (
        "live_optimization"
    )

    result["financial_values_simulated"] = True

    return result


@app.get("/")
def root():

    return {
        "product": "NEXTMOVE",
        "version": app.version,
        "documentation": "/docs",
        "health": "/api/health"
    }


@app.get("/api/health")
def health():

    return {
        "status": "healthy",
        "product": "NEXTMOVE",
        "version": app.version,
        "cases_available": len(forecasts),
        "optimization": "ready",
        "resolution": "ready",
        "verification": "ready"
    }


@app.get("/api/cases")
def list_cases():

    return {
        "total": len(historical),
        "cases": [
            {
                "case_id": case_id,
                "date": item["date"],
                "city_id": item["city_id"],
                "product_id": item["product_id"],
                "receiving_store": item["receiving_store"],
                "source_store":
                    item["candidate_source_store"],
                "recommendation":
                    decisions[case_id]["recommendation"],
                "review_required":
                    decisions[case_id][
                        "requires_human_review"
                    ]
            }
            for case_id, item in historical.items()
        ]
    }


@app.get("/api/cases/{case_id}")
def get_case(case_id: str):

    require_case(case_id)

    return {
        "case_id": case_id,
        "historical": historical[case_id],
        "forecast": forecasts[case_id],
        "decision": decisions[case_id],
        "evidence": evidence[case_id],
        "resolution": resolutions[case_id]
    }


@app.post("/api/simulate")
def simulate_decision(request: DecisionRequest):

    return verified_decision(request)


@app.post("/api/resolve")
def resolve_demand(request: DecisionRequest):

    forecast = require_case(request.case_id)

    config = make_config(request)

    result = resolve_case(
        forecast,
        config
    )

    result["assumptions"] = asdict(config)

    result["financial_values_simulated"] = True

    return result


@app.post("/api/operational-resolution")
def operational_resolution(request: DecisionRequest):

    forecast = require_case(request.case_id)

    configuration = make_config(request)

    from dataclasses import replace
    from math import ceil

    source = next(
        item for item in forecast["stores"]
        if item["role"] == "source"
    )

    stock = configuration.source_stock

    if stock is None:

        stock = ceil(
            source["forecast"]
            * configuration.units_per_normalized
            * configuration.source_stock_multiplier
        )

    configuration = replace(
        configuration,
        source_stock=stock,
        discounts=(0.0,)
    )

    result = resolve_operational(
        forecast,
        configuration
    )

    result["assumptions"] = asdict(configuration)

    result["transfer_only"] = True

    result["financial_values_simulated"] = True

    result["perfect_operational_checks_assumed"] = True

    result["requires_human_review"] = any(
        store["evidence_limited"]
        for store in forecast["stores"]
    )

    return result


@app.post("/api/evidence")
def generate_evidence(request: DecisionRequest):

    result = verified_decision(request)

    forecast = forecasts[request.case_id]

    graph = build_evidence_graph(
        historical[request.case_id],
        forecast,
        result,
        result["verification"]
    )

    graph["mode"] = "live_decision_evidence"

    return graph
