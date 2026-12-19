"""FastAPI application serving the Fake Data Generator Studio & live Mock REST API."""

from __future__ import annotations

import asyncio
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.db import (
    DatabaseConnectionError,
    DatabaseIntegrityError,
    delete_mock_record,
    get_db_status,
    get_mock_record,
    insert_mock_record,
    load_active_schema,
    query_mock_table,
    reset_demo_database,
    seed_database,
    update_mock_record,
)
from app.engine import generate_dataset
from app.exporters import export_csv, export_json, export_sql, export_xlsx
from app.locales import LOCALES
from app.models import ExportRequest, GenerateRequest, SeedDatabaseRequest, SimulationConfig
from app.presets import get_presets

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Live mock API simulation settings (runtime-adjustable from UI)
_simulation_state = SimulationConfig(latency_ms=0, error_rate=0.0)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure the built-in SQLite demo DB is ready on startup for instant mock API demos
    try:
        if load_active_schema() is None:
            preset = get_presets()["ecommerce"]
            seed_database(preset, target_url=None, drop_existing=True)
    except Exception:
        # Never prevent server boot if local file cannot be initialized
        pass
    yield


app = FastAPI(
    title=settings.app_name,
    description="Deterministic, relational, localized synthetic data studio with SQL/CSV/JSON/Excel export, DB seeding, one-click reset, and a live mock REST API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins) or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _check_mock_auth(x_api_key: str | None = Header(default=None)) -> None:
    if settings.mock_api_key and x_api_key != settings.mock_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


async def _apply_simulation() -> None:
    if _simulation_state.latency_ms > 0:
        await asyncio.sleep(_simulation_state.latency_ms / 1000.0)
    if _simulation_state.error_rate > 0 and random.random() < _simulation_state.error_rate:
        raise HTTPException(
            status_code=503,
            detail="Simulated transient API failure (configured in Demo Studio).",
        )


# ---------------------------------------------------------------------------
# Health & Metadata
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "default_seed": settings.default_seed,
        "default_locale": settings.default_locale,
        "max_rows_per_table": settings.max_rows_per_table,
    }


@app.get("/api/locales")
def list_locales() -> list[dict[str, str]]:
    return [
        {
            "code": loc.code,
            "label": loc.label,
            "country": loc.country,
            "currency": loc.currency,
            "currency_symbol": loc.currency_symbol,
            "phone_code": loc.phone_code,
        }
        for loc in LOCALES.values()
    ]


@app.get("/api/presets")
def list_presets() -> dict[str, Any]:
    presets = get_presets()
    return {
        key: {
            "id": key,
            "name": ds.name,
            "locale": ds.locale,
            "seed": ds.seed,
            "table_count": len(ds.tables),
            "total_rows": sum(t.row_count for t in ds.tables),
            "schema": ds.model_dump(),
        }
        for key, ds in presets.items()
    }


# ---------------------------------------------------------------------------
# Generation & Export Endpoints
# ---------------------------------------------------------------------------


@app.post("/api/generate")
def generate_preview(req: GenerateRequest) -> dict[str, Any]:
    for t in req.dataset.tables:
        if t.row_count > settings.max_rows_per_table:
            raise HTTPException(
                status_code=400,
                detail=f"Table '{t.name}' exceeds MAX_ROWS_PER_TABLE ({settings.max_rows_per_table}).",
            )
    try:
        data, stats = generate_dataset(req.dataset)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    preview = {table_name: rows[: req.preview_limit] for table_name, rows in data.items()}
    return {
        "stats": stats,
        "preview_limit": req.preview_limit,
        "tables": preview,
    }


@app.post("/api/export")
def export_dataset(req: ExportRequest) -> Response:
    for t in req.dataset.tables:
        if t.row_count > settings.max_rows_per_table:
            raise HTTPException(
                status_code=400,
                detail=f"Table '{t.name}' exceeds MAX_ROWS_PER_TABLE ({settings.max_rows_per_table}).",
            )
    try:
        data, _stats = generate_dataset(req.dataset)
        if req.table_name and req.table_name not in data:
            raise HTTPException(status_code=404, detail=f"Table '{req.table_name}' not found.")

        if req.format == "csv":
            payload, media_type, filename = export_csv(data, req.table_name)
        elif req.format == "json":
            payload, media_type, filename = export_json(req.dataset, data, req.table_name)
        elif req.format == "sql":
            payload, media_type, filename = export_sql(
                req.dataset,
                data,
                dialect=req.sql_dialect,
                include_create_table=req.include_create_table,
                batch_size=req.batch_size,
                table_name=req.table_name,
            )
        elif req.format == "xlsx":
            payload, media_type, filename = export_xlsx(req.dataset, data, req.table_name)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {req.format}")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Direct Database Seeding & One-Click Reset
# ---------------------------------------------------------------------------


@app.get("/api/db/status")
def db_status() -> dict[str, Any]:
    return get_db_status()


@app.post("/api/db/seed")
def db_seed(req: SeedDatabaseRequest) -> dict[str, Any]:
    target_url: str | None = None
    if req.target == "external":
        target_url = (req.external_url or settings.external_database_url or "").strip()
        if not target_url:
            raise HTTPException(
                status_code=400,
                detail="Provide an external PostgreSQL/MySQL SQLAlchemy URL or set EXTERNAL_DATABASE_URL in .env.",
            )
        if not (
            target_url.startswith("postgresql")
            or target_url.startswith("mysql")
            or target_url.startswith("sqlite")
        ):
            raise HTTPException(
                status_code=400,
                detail="Only PostgreSQL, MySQL, or SQLite SQLAlchemy URLs are supported.",
            )
    try:
        return seed_database(req.dataset, target_url=target_url, drop_existing=req.drop_existing)
    except ModuleNotFoundError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Database driver missing: {exc}. Install e.g. 'psycopg2-binary' for PostgreSQL or 'pymysql' for MySQL.",
        ) from exc
    except (DatabaseConnectionError, DatabaseIntegrityError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Database seeding failed: {exc}") from exc


@app.post("/api/db/reset")
def db_reset() -> dict[str, Any]:
    """One-click reset back to the exact initial deterministic demo dataset."""
    try:
        return reset_demo_database()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Reset failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Mock API Simulation Controls & Live CRUD Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/simulation")
def get_simulation() -> SimulationConfig:
    return _simulation_state


@app.post("/api/simulation")
def set_simulation(cfg: SimulationConfig) -> SimulationConfig:
    _simulation_state.latency_ms = cfg.latency_ms
    _simulation_state.error_rate = cfg.error_rate
    return _simulation_state


@app.get("/api/mock/{table_name}", dependencies=[Depends(_check_mock_auth)])
async def mock_list_records(
    table_name: str,
    request: Request,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=200),
    search: str | None = Query(default=None),
    sort: str | None = Query(default=None),
    order: str = Query(default="asc", pattern="^(asc|desc|ASC|DESC)$"),
) -> dict[str, Any]:
    await _apply_simulation()
    reserved = {"page", "limit", "search", "sort", "order"}
    filters = {k: v for k, v in request.query_params.items() if k not in reserved}
    try:
        return query_mock_table(table_name, page=page, limit=limit, search=search, sort=sort, order=order, filters=filters)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/mock/{table_name}/{record_id}", dependencies=[Depends(_check_mock_auth)])
async def mock_get_record(
    table_name: str,
    record_id: str,
    expand: bool = Query(default=False),
) -> dict[str, Any]:
    await _apply_simulation()
    try:
        rec = get_mock_record(table_name, record_id, expand=expand)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found in '{table_name}'.")
    return rec


@app.post("/api/mock/{table_name}", status_code=201, dependencies=[Depends(_check_mock_auth)])
async def mock_create_record(table_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    await _apply_simulation()
    try:
        return insert_mock_record(table_name, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, DatabaseIntegrityError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/mock/{table_name}/{record_id}", dependencies=[Depends(_check_mock_auth)])
async def mock_update_record(table_name: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    await _apply_simulation()
    try:
        updated = update_mock_record(table_name, record_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, DatabaseIntegrityError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found in '{table_name}'.")
    return updated


@app.delete("/api/mock/{table_name}/{record_id}", dependencies=[Depends(_check_mock_auth)])
async def mock_delete_record(table_name: str, record_id: str) -> dict[str, Any]:
    await _apply_simulation()
    try:
        deleted = delete_mock_record(table_name, record_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found in '{table_name}'.")
    return {"deleted": True, "table": table_name, "id": record_id}


# ---------------------------------------------------------------------------
# Static Frontend UI
# ---------------------------------------------------------------------------


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
