import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.api.deps import DbConn, run_query
from backend.api.routers.analytics import router as analytics_router

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "hazard_warehouse.duckdb"


def resolve_db_path() -> Path:
    configured = os.getenv("DUCKDB_PATH")
    return Path(configured) if configured else DEFAULT_DB_PATH


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.db_path = resolve_db_path()
    yield


app = FastAPI(
    title="Hazard Impact Warehouse API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analytics_router)


@app.get("/api/health")
def health_check(request: Request) -> dict[str, Any]:
    db_path: Path = request.app.state.db_path
    return {
        "status": "ok",
        "db_path": str(db_path),
        "db_exists": db_path.exists(),
    }


@app.get("/api/tables")
def list_gold_tables(con: DbConn) -> list[dict[str, Any]]:
    return run_query(
        con,
        """
        SELECT table_schema, table_name, table_type
        FROM information_schema.tables
        WHERE table_schema = ?
        ORDER BY table_name
        """,
        ["gold"],
    )