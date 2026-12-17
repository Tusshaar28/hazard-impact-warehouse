from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel

from backend.api.deps import DbConn, run_query

router = APIRouter(prefix="/api", tags=["analytics"])


class KpiResponse(BaseModel):
    total_events: int
    avg_significance: float | None
    max_magnitude: float | None
    tsunami_alerts: int
    total_felt_reports: int


def _build_hazard_filters(
    category: str | None,
    agency: str | None,
) -> tuple[str, list[Any]]:
    filters: list[str] = []
    params: list[Any] = []

    if category:
        filters.append("ht.hazard_category = ?")
        params.append(category)
    if agency:
        filters.append("ht.source_agency = ?")
        params.append(agency)

    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
    return where_clause, params


@router.get("/kpis", response_model=KpiResponse)
def get_kpis(
    con: DbConn,
    category: str | None = Query(default=None, min_length=1),
    agency: str | None = Query(default=None, min_length=1),
) -> dict[str, Any]:
    where_clause, params = _build_hazard_filters(category, agency)

    rows = run_query(
        con,
        f"""
        SELECT
            COUNT(*) AS total_events,
            ROUND(AVG(f.significance_score), 2) AS avg_significance,
            MAX(f.magnitude) AS max_magnitude,
            COUNT(*) FILTER (WHERE f.tsunami_alert_flag) AS tsunami_alerts,
            COALESCE(SUM(f.felt_reports_count), 0) AS total_felt_reports
        FROM gold.fact_hazard_events f
        JOIN gold.dim_hazard_type ht
            ON f.hazard_type_key = ht.hazard_type_key
        {where_clause}
        """,
        params,
    )
    return rows[0]


@router.get("/events")
def list_events(
    con: DbConn,
    category: str | None = Query(default=None, min_length=1),
    agency: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=200, ge=1, le=500),
) -> list[dict[str, Any]]:
    where_clause, params = _build_hazard_filters(category, agency)
    params.append(limit)

    return run_query(
        con,
        f"""
        SELECT
            f.*,
            ht.hazard_category,
            ht.source_agency
        FROM gold.fact_hazard_events f
        JOIN gold.dim_hazard_type ht
            ON f.hazard_type_key = ht.hazard_type_key
        {where_clause}
        ORDER BY f.date_key DESC
        LIMIT ?
        """,
        params,
    )


@router.get("/anomalies")
def get_anomalies(
    con: DbConn,
    category: str | None = Query(default=None, min_length=1),
    agency: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=30, ge=1, le=365),
) -> list[dict[str, Any]]:
    where_clause, params = _build_hazard_filters(category, agency)
    params.append(limit)

    return run_query(
        con,
        f"""
        WITH daily AS (
            SELECT
                CAST(d.full_date AS VARCHAR) AS event_date,
                COUNT(*) AS event_count,
                ROUND(AVG(f.significance_score), 2) AS avg_significance
            FROM gold.fact_hazard_events f
            JOIN gold.dim_date d
                ON f.date_key = d.date_key
            JOIN gold.dim_hazard_type ht
                ON f.hazard_type_key = ht.hazard_type_key
            {where_clause}
            GROUP BY d.full_date
        )
        SELECT
            event_date,
            event_count,
            ROUND(
                AVG(event_count) OVER (
                    ORDER BY event_date
                    ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
                ),
                2
            ) AS rolling_30d_avg_events,
            avg_significance
        FROM daily
        ORDER BY event_date DESC
        LIMIT ?
        """,
        params,
    )


@router.get("/depth-impact")
def get_depth_impact(
    con: DbConn,
    category: str | None = Query(default=None, min_length=1),
    agency: str | None = Query(default=None, min_length=1),
) -> list[dict[str, Any]]:
    where_clause, params = _build_hazard_filters(category, agency)
    depth_condition = (
        "AND f.depth_km IS NOT NULL" if where_clause else "WHERE f.depth_km IS NOT NULL"
    )

    return run_query(
        con,
        f"""
        SELECT
            CASE
                WHEN f.depth_km < 70 THEN 'Shallow (<70 km)'
                WHEN f.depth_km <= 300 THEN 'Intermediate (70-300 km)'
                ELSE 'Deep (>300 km)'
            END AS depth_bucket,
            COUNT(*) AS event_count,
            ROUND(AVG(f.magnitude), 2) AS avg_magnitude,
            ROUND(AVG(f.significance_score), 2) AS avg_significance
        FROM gold.fact_hazard_events f
        JOIN gold.dim_hazard_type ht
            ON f.hazard_type_key = ht.hazard_type_key
        {where_clause}
        {depth_condition}
        GROUP BY 1
        ORDER BY event_count DESC
        """,
        params,
    )