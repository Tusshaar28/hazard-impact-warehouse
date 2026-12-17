CREATE SCHEMA IF NOT EXISTS gold;

CREATE OR REPLACE TABLE gold.dim_date AS
SELECT
    CAST(STRFTIME(dt, '%Y%m%d') AS INTEGER) AS date_key,
    CAST(dt AS DATE) AS full_date,
    EXTRACT(YEAR FROM dt)::INTEGER AS year,
    EXTRACT(QUARTER FROM dt)::INTEGER AS quarter,
    EXTRACT(MONTH FROM dt)::INTEGER AS month_num,
    STRFTIME(dt, '%B') AS month_name,
    EXTRACT(DAY FROM dt)::INTEGER AS day_of_month,
    STRFTIME(dt, '%A') AS day_name,
    EXTRACT(ISODOW FROM dt)::INTEGER IN (6, 7) AS is_weekend
FROM RANGE(DATE '2020-01-01', DATE '2030-12-31', INTERVAL 1 DAY) AS t(dt);

CREATE OR REPLACE TABLE gold.dim_location AS
WITH distinct_coords AS (
    SELECT DISTINCT
        ROUND(latitude, 1) AS lat_bucket,
        ROUND(longitude, 1) AS lon_bucket
    FROM silver.stg_hazards
)
SELECT
    ROW_NUMBER() OVER (ORDER BY lat_bucket, lon_bucket)::INTEGER AS location_key,
    lat_bucket,
    lon_bucket,
    CASE
        WHEN lat_bucket >= 23.5 THEN 'Northern Temperate/Polar'
        WHEN lat_bucket <= -23.5 THEN 'Southern Temperate/Polar'
        ELSE 'Tropical Belt'
    END AS climate_zone,
    CASE
        WHEN lon_bucket < 0 THEN 'Western Hemisphere'
        ELSE 'Eastern Hemisphere'
    END AS hemisphere
FROM distinct_coords;

CREATE OR REPLACE TABLE gold.dim_hazard_type AS
WITH distinct_types AS (
    SELECT DISTINCT
        source_agency,
        hazard_category,
        COALESCE(magnitude_unit, 'none') AS magnitude_unit
    FROM silver.stg_hazards
)
SELECT
    ROW_NUMBER() OVER (ORDER BY source_agency, hazard_category, magnitude_unit)::INTEGER AS hazard_type_key,
    source_agency,
    hazard_category,
    magnitude_unit
FROM distinct_types;

CREATE OR REPLACE TABLE gold.fact_hazard_events AS
SELECT
    ROW_NUMBER() OVER (ORDER BY s.event_timestamp_utc, s.source_event_id)::BIGINT AS hazard_event_sk,
    s.source_event_id,
    s.event_title,
    d.date_key,
    loc.location_key,
    ht.hazard_type_key,
    s.event_timestamp_utc,
    s.latitude,
    s.longitude,
    s.magnitude,
    s.depth_km,
    s.felt_reports_count,
    s.tsunami_alert_flag,
    s.significance_score
FROM silver.stg_hazards s
JOIN gold.dim_date d
    ON s.event_date_utc = d.full_date
JOIN gold.dim_location loc
    ON ROUND(s.latitude, 1) = loc.lat_bucket
   AND ROUND(s.longitude, 1) = loc.lon_bucket
JOIN gold.dim_hazard_type ht
    ON s.source_agency = ht.source_agency
   AND s.hazard_category = ht.hazard_category
   AND COALESCE(s.magnitude_unit, 'none') = ht.magnitude_unit;