-- ============================================================================
-- Creative & Landing Page A/B Testing Analysis (Kaggle marketing_AB.csv)
-- Compatible with SQLite / DuckDB / PostgreSQL (standard ANSI CTEs)
-- Table: marketing_ab (
--   row_id INTEGER,
--   user_id BIGINT,
--   test_group TEXT,       -- 'ad' or 'psa'
--   converted INTEGER,     -- 1 = converted, 0 = not converted
--   total_ads INTEGER,     -- impression frequency per user
--   most_ads_day TEXT,     -- Monday .. Sunday
--   most_ads_hour INTEGER  -- 0 .. 23
-- )
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. DATA INTEGRITY & ALLOCATION AUDIT
-- ----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT user_id) AS unique_users,
    SUM(CASE WHEN test_group IS NULL OR converted IS NULL OR total_ads IS NULL THEN 1 ELSE 0 END) AS null_records,
    SUM(CASE WHEN test_group = 'ad' THEN 1 ELSE 0 END) AS ad_users,
    SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END) AS psa_users,
    ROUND(100.0 * SUM(CASE WHEN test_group = 'ad' THEN 1 ELSE 0 END) / COUNT(*), 3) AS ad_split_pct,
    ROUND(100.0 * SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END) / COUNT(*), 3) AS psa_split_pct
FROM marketing_ab;


-- ----------------------------------------------------------------------------
-- 2. CORE A/B TEST CONVERSION SUMMARY & TWO-PROPORTION Z-STATISTIC INPUTS
-- ----------------------------------------------------------------------------
WITH group_stats AS (
    SELECT
        test_group,
        COUNT(*) AS users,
        SUM(converted) AS conversions,
        1.0 * SUM(converted) / COUNT(*) AS cvr,
        SUM(total_ads) AS total_impressions,
        AVG(1.0 * total_ads) AS avg_ads_per_user
    FROM marketing_ab
    GROUP BY test_group
),
pivoted AS (
    SELECT
        MAX(CASE WHEN test_group = 'ad'  THEN users END) AS n_ad,
        MAX(CASE WHEN test_group = 'ad'  THEN conversions END) AS x_ad,
        MAX(CASE WHEN test_group = 'ad'  THEN cvr END) AS p_ad,
        MAX(CASE WHEN test_group = 'psa' THEN users END) AS n_psa,
        MAX(CASE WHEN test_group = 'psa' THEN conversions END) AS x_psa,
        MAX(CASE WHEN test_group = 'psa' THEN cvr END) AS p_psa
    FROM group_stats
),
test_calc AS (
    SELECT
        *,
        (p_ad - p_psa) AS abs_lift,
        (p_ad - p_psa) / p_psa AS rel_lift,
        1.0 * (x_ad + x_psa) / (n_ad + n_psa) AS p_pooled
    FROM pivoted
)
SELECT
    n_ad,
    x_ad,
    ROUND(p_ad * 100.0, 4) AS ad_cvr_pct,
    n_psa,
    x_psa,
    ROUND(p_psa * 100.0, 4) AS psa_cvr_pct,
    ROUND(abs_lift * 100.0, 4) AS abs_lift_pp,
    ROUND(rel_lift * 100.0, 2) AS rel_lift_pct,
    ROUND(
        abs_lift / SQRT(p_pooled * (1.0 - p_pooled) * (1.0 / n_ad + 1.0 / n_psa)),
        4
    ) AS z_statistic
FROM test_calc;


-- ----------------------------------------------------------------------------
-- 3. CREATIVE FATIGUE & DIMINISHING RETURNS BY IMPRESSION FREQUENCY TIER
-- ----------------------------------------------------------------------------
WITH bucketed AS (
    SELECT
        test_group,
        converted,
        total_ads,
        CASE
            WHEN total_ads BETWEEN 1 AND 5     THEN '01. 01-05'
            WHEN total_ads BETWEEN 6 AND 10    THEN '02. 06-10'
            WHEN total_ads BETWEEN 11 AND 20   THEN '03. 11-20'
            WHEN total_ads BETWEEN 21 AND 30   THEN '04. 21-30'
            WHEN total_ads BETWEEN 31 AND 50   THEN '05. 31-50'
            WHEN total_ads BETWEEN 51 AND 75   THEN '06. 51-75'
            WHEN total_ads BETWEEN 76 AND 100  THEN '07. 76-100'
            WHEN total_ads BETWEEN 101 AND 125 THEN '08. 101-125'
            WHEN total_ads BETWEEN 126 AND 150 THEN '09. 126-150'
            WHEN total_ads BETWEEN 151 AND 200 THEN '10. 151-200'
            WHEN total_ads BETWEEN 201 AND 300 THEN '11. 201-300'
            ELSE '12. 301+'
        END AS freq_bucket
    FROM marketing_ab
),
agg AS (
    SELECT
        freq_bucket,
        SUM(CASE WHEN test_group = 'ad'  THEN 1 ELSE 0 END) AS ad_users,
        SUM(CASE WHEN test_group = 'ad'  THEN converted ELSE 0 END) AS ad_conv,
        SUM(CASE WHEN test_group = 'ad'  THEN total_ads ELSE 0 END) AS ad_imps,
        SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END) AS psa_users,
        SUM(CASE WHEN test_group = 'psa' THEN converted ELSE 0 END) AS psa_conv
    FROM bucketed
    GROUP BY freq_bucket
)
SELECT
    freq_bucket,
    ad_users,
    ad_conv,
    ROUND(100.0 * ad_conv / ad_users, 3) AS ad_cvr_pct,
    psa_users,
    psa_conv,
    ROUND(100.0 * psa_conv / psa_users, 3) AS psa_cvr_pct,
    ROUND(100.0 * (1.0 * ad_conv / ad_users - 1.0 * psa_conv / psa_users), 3) AS incremental_lift_pp,
    ad_imps,
    ROUND(10000.0 * ad_conv / ad_imps, 2) AS conv_per_10k_imps
FROM agg
ORDER BY freq_bucket;


-- ----------------------------------------------------------------------------
-- 4. FREQUENCY CAP WASTE AUDIT (EXCESS IMPRESSIONS ABOVE CAP = 125 & 150)
-- ----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_ad_users,
    SUM(total_ads) AS total_ad_impressions,
    SUM(CASE WHEN total_ads > 125 THEN 1 ELSE 0 END) AS users_over_125,
    SUM(CASE WHEN total_ads > 125 THEN total_ads - 125 ELSE 0 END) AS excess_imps_cap_125,
    ROUND(100.0 * SUM(CASE WHEN total_ads > 125 THEN total_ads - 125 ELSE 0 END) / SUM(total_ads), 2) AS excess_pct_cap_125,
    SUM(CASE WHEN total_ads > 150 THEN 1 ELSE 0 END) AS users_over_150,
    SUM(CASE WHEN total_ads > 150 THEN total_ads - 150 ELSE 0 END) AS excess_imps_cap_150,
    ROUND(100.0 * SUM(CASE WHEN total_ads > 150 THEN total_ads - 150 ELSE 0 END) / SUM(total_ads), 2) AS excess_pct_cap_150
FROM marketing_ab
WHERE test_group = 'ad';


-- ----------------------------------------------------------------------------
-- 5. DAYPARTING: DAY OF WEEK PERFORMANCE & INCREMENTAL LIFT
-- ----------------------------------------------------------------------------
WITH day_agg AS (
    SELECT
        most_ads_day,
        CASE most_ads_day
            WHEN 'Monday' THEN 1
            WHEN 'Tuesday' THEN 2
            WHEN 'Wednesday' THEN 3
            WHEN 'Thursday' THEN 4
            WHEN 'Friday' THEN 5
            WHEN 'Saturday' THEN 6
            WHEN 'Sunday' THEN 7
        END AS day_num,
        SUM(CASE WHEN test_group = 'ad'  THEN 1 ELSE 0 END) AS ad_users,
        SUM(CASE WHEN test_group = 'ad'  THEN converted ELSE 0 END) AS ad_conv,
        SUM(CASE WHEN test_group = 'ad'  THEN total_ads ELSE 0 END) AS ad_imps,
        SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END) AS psa_users,
        SUM(CASE WHEN test_group = 'psa' THEN converted ELSE 0 END) AS psa_conv
    FROM marketing_ab
    GROUP BY most_ads_day
)
SELECT
    most_ads_day,
    ad_users,
    ROUND(100.0 * ad_users / SUM(ad_users) OVER (), 2) AS ad_traffic_share_pct,
    ROUND(100.0 * ad_conv / ad_users, 3) AS ad_cvr_pct,
    psa_users,
    ROUND(100.0 * psa_conv / psa_users, 3) AS psa_cvr_pct,
    ROUND(100.0 * (1.0 * ad_conv / ad_users - 1.0 * psa_conv / psa_users), 3) AS incremental_lift_pp,
    ROUND(1.0 * ad_imps / ad_users, 1) AS avg_ad_freq
FROM day_agg
ORDER BY day_num;


-- ----------------------------------------------------------------------------
-- 6. DAYPARTING: HOURLY & DAY-x-HOUR HIGH-EFFICIENCY WINDOWS
-- ----------------------------------------------------------------------------
SELECT
    most_ads_hour,
    SUM(CASE WHEN test_group = 'ad' THEN 1 ELSE 0 END) AS ad_users,
    ROUND(100.0 * SUM(CASE WHEN test_group = 'ad' AND converted = 1 THEN 1 ELSE 0 END) /
          NULLIF(SUM(CASE WHEN test_group = 'ad' THEN 1 ELSE 0 END), 0), 3) AS ad_cvr_pct,
    SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END) AS psa_users,
    ROUND(100.0 * SUM(CASE WHEN test_group = 'psa' AND converted = 1 THEN 1 ELSE 0 END) /
          NULLIF(SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END), 0), 3) AS psa_cvr_pct,
    ROUND(100.0 * (
        1.0 * SUM(CASE WHEN test_group = 'ad' AND converted = 1 THEN 1 ELSE 0 END) /
            NULLIF(SUM(CASE WHEN test_group = 'ad' THEN 1 ELSE 0 END), 0)
        - 1.0 * SUM(CASE WHEN test_group = 'psa' AND converted = 1 THEN 1 ELSE 0 END) /
            NULLIF(SUM(CASE WHEN test_group = 'psa' THEN 1 ELSE 0 END), 0)
    ), 3) AS incremental_lift_pp
FROM marketing_ab
GROUP BY most_ads_hour
ORDER BY most_ads_hour;
