from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import (
    DATABASE_URL,
    LOCAL_CORS_ORIGINS,
    PCMC_WARDS_GEOJSON,
    PMC_WARDS_GEOJSON,
)
from .db import ensure_local_dirs
from .routers import civiceye, monsoon
from .schemas import HealthOut
from .ward_lookup import WardResolver

_resolver: WardResolver | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _resolver
    ensure_local_dirs()
    _resolver = WardResolver(PMC_WARDS_GEOJSON, PCMC_WARDS_GEOJSON)
    civiceye.set_ward_resolver(_resolver)
    yield


app = FastAPI(
    title="VarshaGrid — Pune Civic Flood Intelligence MVP API",
    version="0.1.0",
    description=(
        "Local-only MVP backend for VarshaGrid (India-first Civic Flood Intelligence & "
        "Urban Resilience Platform — Pune PMC/PCMC pilot). Provides CivicEye citizen "
        "reporting/triage endpoints and read-only Monsoon Memory endpoints for Pune "
        "historical flood events and GeoJSON footprints. Authority write endpoints do "
        "not yet implement authentication and must not be exposed publicly."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=LOCAL_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
)

app.include_router(civiceye.router)
app.include_router(monsoon.router)


@app.get("/api/v1/health", response_model=HealthOut)
def health_check():
    db_kind = "sqlite" if DATABASE_URL.startswith("sqlite") else "postgresql"
    pmc_count = _resolver.pmc_count if _resolver else 0
    pcmc_count = _resolver.pcmc_count if _resolver else 0
    return HealthOut(
        status="ok",
        database=db_kind,
        wards_loaded={"pmc": pmc_count, "pcmc": pcmc_count},
        auth_mode="none-local-mvp-only",
    )
