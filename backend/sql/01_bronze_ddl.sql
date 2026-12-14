CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS bronze.raw_usgs_events (
    source_event_id VARCHAR PRIMARY KEY,
    raw_payload JSON NOT NULL,
    ingested_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bronze.raw_eonet_events (
    source_event_id VARCHAR PRIMARY KEY,
    raw_payload JSON NOT NULL,
    ingested_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);