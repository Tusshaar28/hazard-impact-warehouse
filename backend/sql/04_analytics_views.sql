CREATE OR REPLACE VIEW gold.v_daily_hazard_anomaly AS
WITH daily_stats AS (
    SELECT
        d.full_date AS event_date,
        ht.hazard_category,
        COUNT(*) AS event_count,
        AVG(f.significance_score) AS avg_significance,
        MAX(f.magnitude) AS max_magnitude
    FROM gold.fact_hazard_events f
    JOIN gold.dim_date d
        ON f.date_key = d.date_key
    JOIN gold.dim_hazard_type ht
        ON f.hazard_type_key = ht.hazard_type_key
    GROUP BY
        d.full_date,
        ht.hazard_category
),
rolling_baseline AS (
    SELECT
        event_date,
        hazard_category,
        event_count,
        avg_significance,
        max_magnitude,
        AVG(event_count) OVER (
            PARTITION BY hazard_category
            ORDER BY event_date
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS rolling_30d_avg_events,
        STDDEV_POP(event_count) OVER (
            PARTITION BY hazard_category
            ORDER BY event_date
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS rolling_30d_stddev_events
    FROM daily_stats
)
SELECT
    event_date,
    hazard_category,
    event_count,
    ROUND(rolling_30d_avg_events, 2) AS rolling_30d_avg_events,
    ROUND(event_count - rolling_30d_avg_events, 2) AS event_delta_30d,
    CASE
        WHEN rolling_30d_stddev_events IS NULL OR rolling_30d_stddev_events = 0 THEN 0.0
        ELSE ROUND((event_count - rolling_30d_avg_events) / rolling_30d_stddev_events, 2)
    END AS z_score_30d,
    ROUND(avg_significance, 2) AS avg_significance,
    max_magnitude
FROM rolling_baseline;

CREATE OR REPLACE VIEW gold.v_depth_impact AS
SELECT
    ht.source_agency,
    ht.hazard_category,
    CASE
        WHEN f.depth_km IS NULL THEN 'No Depth / Surface'
        WHEN f.depth_km < 70 THEN 'Shallow (< 70 km)'
        WHEN f.depth_km < 300 THEN 'Intermediate (70-300 km)'
        ELSE 'Deep (>= 300 km)'
    END AS depth_tier,
    COUNT(*) AS event_count,
    COUNT(*) FILTER (WHERE f.tsunami_alert_flag) AS tsunami_alert_count,
    SUM(f.felt_reports_count) AS total_felt_reports,
    ROUND(AVG(f.significance_score), 2) AS avg_significance,
    MAX(f.magnitude) AS max_magnitude
FROM gold.fact_hazard_events f
JOIN gold.dim_hazard_type ht
    ON f.hazard_type_key = ht.hazard_type_key
GROUP BY
    ht.source_agency,
    ht.hazard_category,
    depth_tier;