CREATE SCHEMA IF NOT EXISTS silver;

CREATE OR REPLACE VIEW silver.stg_hazards AS
WITH usgs_parsed AS (
    SELECT
        source_event_id,
        'USGS' AS source_agency,
        'Earthquake' AS hazard_category,
        CAST(json_extract_string(raw_payload, '$.properties.title') AS VARCHAR) AS event_title,
        CAST(json_extract_string(raw_payload, '$.properties.mag') AS DOUBLE) AS magnitude,
        'mw' AS magnitude_unit,
        CAST(json_extract(raw_payload, '$.geometry.coordinates')[2] AS DOUBLE) AS depth_km,
        CAST(json_extract(raw_payload, '$.geometry.coordinates')[1] AS DOUBLE) AS latitude,
        CAST(json_extract(raw_payload, '$.geometry.coordinates')[0] AS DOUBLE) AS longitude,
        COALESCE(CAST(json_extract_string(raw_payload, '$.properties.felt') AS BIGINT), 0) AS felt_reports_count,
        COALESCE(CAST(json_extract_string(raw_payload, '$.properties.tsunami') AS INTEGER), 0) = 1 AS tsunami_alert_flag,
        COALESCE(CAST(json_extract_string(raw_payload, '$.properties.sig') AS DOUBLE), 0.0) AS significance_score,
        TO_TIMESTAMP(CAST(json_extract_string(raw_payload, '$.properties.time') AS BIGINT) / 1000.0) AS event_timestamp_utc
    FROM bronze.raw_usgs_events
    WHERE json_extract(raw_payload, '$.geometry.coordinates')[1] IS NOT NULL
      AND json_extract(raw_payload, '$.geometry.coordinates')[0] IS NOT NULL
),
eonet_parsed AS (
    SELECT
        source_event_id,
        'NASA EONET' AS source_agency,
        COALESCE(
            CAST(json_extract_string(json_extract(raw_payload, '$.categories')[0], '$.title') AS VARCHAR),
            'Natural Hazard'
        ) AS hazard_category,
        CAST(json_extract_string(raw_payload, '$.title') AS VARCHAR) AS event_title,
        CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.magnitudeValue') AS DOUBLE) AS magnitude,
        CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.magnitudeUnit') AS VARCHAR) AS magnitude_unit,
        CAST(NULL AS DOUBLE) AS depth_km,
        CASE
            WHEN CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.type') AS VARCHAR) = 'Point'
                THEN CAST(json_extract(json_extract(raw_payload, '$.geometry')[0], '$.coordinates')[1] AS DOUBLE)
            WHEN CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.type') AS VARCHAR) = 'Polygon'
                THEN CAST(json_extract(json_extract(raw_payload, '$.geometry')[0], '$.coordinates')[0][0][1] AS DOUBLE)
            ELSE CAST(NULL AS DOUBLE)
        END AS latitude,
        CASE
            WHEN CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.type') AS VARCHAR) = 'Point'
                THEN CAST(json_extract(json_extract(raw_payload, '$.geometry')[0], '$.coordinates')[0] AS DOUBLE)
            WHEN CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.type') AS VARCHAR) = 'Polygon'
                THEN CAST(json_extract(json_extract(raw_payload, '$.geometry')[0], '$.coordinates')[0][0][0] AS DOUBLE)
            ELSE CAST(NULL AS DOUBLE)
        END AS longitude,
        CAST(0 AS BIGINT) AS felt_reports_count,
        FALSE AS tsunami_alert_flag,
        COALESCE(CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.magnitudeValue') AS DOUBLE) * 10.0, 25.0) AS significance_score,
        CAST(json_extract_string(json_extract(raw_payload, '$.geometry')[0], '$.date') AS TIMESTAMPTZ) AS event_timestamp_utc
    FROM bronze.raw_eonet_events
    WHERE json_array_length(json_extract(raw_payload, '$.geometry')) > 0
)
SELECT
    source_event_id,
    source_agency,
    hazard_category,
    event_title,
    magnitude,
    magnitude_unit,
    depth_km,
    latitude,
    longitude,
    felt_reports_count,
    tsunami_alert_flag,
    significance_score,
    event_timestamp_utc,
    CAST(event_timestamp_utc AT TIME ZONE 'UTC' AS DATE) AS event_date_utc
FROM usgs_parsed
WHERE latitude BETWEEN -90 AND 90
  AND longitude BETWEEN -180 AND 180
  AND event_timestamp_utc IS NOT NULL

UNION ALL

SELECT
    source_event_id,
    source_agency,
    hazard_category,
    event_title,
    magnitude,
    magnitude_unit,
    depth_km,
    latitude,
    longitude,
    felt_reports_count,
    tsunami_alert_flag,
    significance_score,
    event_timestamp_utc,
    CAST(event_timestamp_utc AT TIME ZONE 'UTC' AS DATE) AS event_date_utc
FROM eonet_parsed
WHERE latitude BETWEEN -90 AND 90
  AND longitude BETWEEN -180 AND 180
  AND event_timestamp_utc IS NOT NULL;