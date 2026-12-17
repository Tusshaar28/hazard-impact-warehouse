from collections.abc import Generator
from pathlib import Path
from typing import Annotated, Any

import duckdb
from fastapi import Depends, HTTPException, Request, status


def get_db(request: Request) -> Generator[duckdb.DuckDBPyConnection, None, None]:
    db_path: Path = request.app.state.db_path
    if not db_path.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Warehouse database not found at {db_path}",
        )

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        yield con
    finally:
        con.close()


DbConn = Annotated[duckdb.DuckDBPyConnection, Depends(get_db)]


def run_query(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    params: list[Any] | None = None,
) -> list[dict[str, Any]]:
    try:
        cursor = con.execute(sql, params or [])
        cols = [col[0] for col in cursor.description]
        return [dict(zip(cols, row)) for row in cursor.fetchall()]
    except duckdb.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"DuckDB query failed: {exc}",
        ) from exc