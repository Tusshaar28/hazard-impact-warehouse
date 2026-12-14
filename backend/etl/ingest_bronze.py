import json
import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import requests
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DUCKDB_PATH", "data/hazard_warehouse.duckdb")
USGS_URL = os.getenv("USGS_API_URL", "https://earthquake.usgs.gov/fdsnws/event/1/query")
EONET_URL = os.getenv("NASA_EONET_API_URL", "https://eonet.gsfc.nasa.gov/api/v3/events")
DDL_PATH = Path("backend/sql/01_bronze_ddl.sql")


def _env_int(name: str, default: int) -> int:
    """Parse an integer environment variable safely with a fallback default."""
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default
    return int(raw_value)


def _env_float(name: str, default: float) -> float:
    """Parse a float environment variable safely with a fallback default."""
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default
    return float(raw_value)


def fetch_usgs_earthquakes(
    days_back: int = 30, min_magnitude: float = 2.5
) -> list[tuple[str, str]]:
    """Fetch GeoJSON earthquake features from USGS for the past N days."""
    end_date = datetime.now(UTC)
    start_date = end_date - timedelta(days=days_back)

    params = {
        "format": "geojson",
        "starttime": start_date.strftime("%Y-%m-%d"),
        "endtime": end_date.strftime("%Y-%m-%d"),
        "minmagnitude": min_magnitude,
    }

    logger.info(
        "Fetching USGS earthquakes since %s (M >= %s)...",
        params["starttime"],
        min_magnitude,
    )
    response = requests.get(USGS_URL, params=params, timeout=30)
    response.raise_for_status()

    features = response.json().get("features", [])
    records = [(item["id"], json.dumps(item)) for item in features if "id" in item]
    logger.info("Fetched %d earthquake records from USGS.", len(records))
    return records


def fetch_eonet_hazards(days_back: int = 90) -> list[tuple[str, str]]:
    """Fetch natural hazard events (wildfires, volcanoes, storms) from NASA EONET."""
    params = {
        "days": days_back,
        "status": "all",
    }

    logger.info("Fetching NASA EONET hazards for the past %d days...", days_back)
    response = requests.get(EONET_URL, params=params, timeout=30)
    response.raise_for_status()

    events = response.json().get("events", [])
    records = [(item["id"], json.dumps(item)) for item in events if "id" in item]
    logger.info("Fetched %d hazard records from NASA EONET.", len(records))
    return records


def load_to_bronze(
    usgs_records: list[tuple[str, str]],
    eonet_records: list[tuple[str, str]],
) -> None:
    """Create Bronze tables if missing and upsert raw JSON payloads into DuckDB."""
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(DB_PATH) as con:
        con.execute(DDL_PATH.read_text(encoding="utf-8"))

        if usgs_records:
            con.executemany(
                """
                INSERT OR REPLACE INTO bronze.raw_usgs_events (source_event_id, raw_payload, ingested_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                """,
                usgs_records,
            )

        if eonet_records:
            con.executemany(
                """
                INSERT OR REPLACE INTO bronze.raw_eonet_events (source_event_id, raw_payload, ingested_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                """,
                eonet_records,
            )

        usgs_count = con.execute(
            "SELECT COUNT(*) FROM bronze.raw_usgs_events"
        ).fetchone()[0]
        eonet_count = con.execute(
            "SELECT COUNT(*) FROM bronze.raw_eonet_events"
        ).fetchone()[0]
        logger.info(
            "Bronze row counts -> USGS: %d | NASA EONET: %d",
            usgs_count,
            eonet_count,
        )


def main() -> None:
    """Run Bronze extraction and loading for USGS and NASA EONET."""
    usgs_days = _env_int("USGS_DAYS_BACK", 30)
    usgs_min_mag = _env_float("USGS_MIN_MAGNITUDE", 2.5)
    eonet_days = _env_int("EONET_DAYS_BACK", 90)

    usgs_data = fetch_usgs_earthquakes(days_back=usgs_days, min_magnitude=usgs_min_mag)
    eonet_data = fetch_eonet_hazards(days_back=eonet_days)
    load_to_bronze(usgs_data, eonet_data)


if __name__ == "__main__":
    main()
