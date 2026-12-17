import logging
import os
from pathlib import Path

import duckdb
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

DB_PATH = os.getenv("DUCKDB_PATH", "data/hazard_warehouse.duckdb")
SILVER_SQL_PATH = Path("backend/sql/02_silver_ddl.sql")
GOLD_SQL_PATH = Path("backend/sql/03_gold_star_schema.sql")


def run_transformations() -> None:
    """Build Silver staging view and Gold Star Schema tables in DuckDB."""
    logger.info("Connecting to DuckDB warehouse at %s...", DB_PATH)
    with duckdb.connect(DB_PATH) as con:
        logger.info("Applying Silver staging SQL (%s)...", SILVER_SQL_PATH)
        con.execute(SILVER_SQL_PATH.read_text(encoding="utf-8"))

        silver_count = con.execute(
            "SELECT COUNT(*) FROM silver.stg_hazards"
        ).fetchone()[0]
        logger.info("Silver stg_hazards row count: %d", silver_count)

        logger.info("Building Gold Star Schema SQL (%s)...", GOLD_SQL_PATH)
        con.execute(GOLD_SQL_PATH.read_text(encoding="utf-8"))

        fact_count = con.execute(
            "SELECT COUNT(*) FROM gold.fact_hazard_events"
        ).fetchone()[0]
        date_count = con.execute(
            "SELECT COUNT(*) FROM gold.dim_date"
        ).fetchone()[0]
        loc_count = con.execute(
            "SELECT COUNT(*) FROM gold.dim_location"
        ).fetchone()[0]
        type_count = con.execute(
            "SELECT COUNT(*) FROM gold.dim_hazard_type"
        ).fetchone()[0]
        logger.info(
            "Gold counts -> fact_hazard_events: %d | dim_date: %d | dim_location: %d | dim_hazard_type: %d",
            fact_count,
            date_count,
            loc_count,
            type_count,
        )


if __name__ == "__main__":
    run_transformations()