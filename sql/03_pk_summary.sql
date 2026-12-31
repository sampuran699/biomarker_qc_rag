
-- ============================================================
-- 03_pk_summary.sql
-- Pharmacokinetic assay analytics
-- ============================================================


-- Query 01: Overall PK data summary

SELECT
    COUNT(*) AS total_records,
    COUNT(DISTINCT sample_id) AS unique_samples,
    COUNT(DISTINCT timepoint_hr) AS unique_timepoints,
    COUNT(*) FILTER (
        WHERE concentration IS NOT NULL
    ) AS records_with_concentration,
    COUNT(*) FILTER (
        WHERE blq_flag = 'Y'
    ) AS below_quantification_records,
    COUNT(*) FILTER (
        WHERE blq_flag = 'N'
    ) AS quantifiable_records
FROM pk_results;


-- Query 02: PK concentration statistics by timepoint

SELECT
    timepoint_hr,
    COUNT(*) AS total_records,
    COUNT(concentration) AS records_with_concentration,
    ROUND(AVG(concentration), 2) AS mean_concentration,
    ROUND(MIN(concentration), 2) AS minimum_concentration,
    ROUND(MAX(concentration), 2) AS maximum_concentration,
    ROUND(
        PERCENTILE_CONT(0.5)
        WITHIN GROUP (ORDER BY concentration)::numeric,
        2
    ) AS median_concentration
FROM pk_results
WHERE blq_flag = 'N'
  AND concentration IS NOT NULL
GROUP BY timepoint_hr
ORDER BY timepoint_hr;


-- Query 03: BLQ distribution by timepoint

SELECT
    timepoint_hr,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (
        WHERE blq_flag = 'Y'
    ) AS blq_records,
    COUNT(*) FILTER (
        WHERE blq_flag = 'N'
    ) AS quantifiable_records,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE blq_flag = 'Y'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS blq_percentage
FROM pk_results
GROUP BY timepoint_hr
ORDER BY timepoint_hr;


-- Query 04: PK records by subject

SELECT
    s.subject_id,
    COUNT(*) AS total_pk_records,
    COUNT(DISTINCT p.timepoint_hr) AS unique_timepoints,
    COUNT(*) FILTER (
        WHERE p.blq_flag = 'Y'
    ) AS blq_records,
    COUNT(*) FILTER (
        WHERE p.blq_flag = 'N'
    ) AS quantifiable_records
FROM pk_results p
JOIN samples s
    ON p.sample_id = s.sample_id
GROUP BY s.subject_id
ORDER BY s.subject_id;


-- Query 05: Identify duplicate PK timepoints per subject

SELECT
    s.subject_id,
    p.timepoint_hr,
    COUNT(*) AS record_count
FROM pk_results p
JOIN samples s
    ON p.sample_id = s.sample_id
GROUP BY
    s.subject_id,
    p.timepoint_hr
HAVING COUNT(*) > 1
ORDER BY
    s.subject_id,
    p.timepoint_hr;


-- Query 06: Investigate duplicate subject-timepoint records

SELECT
    s.subject_id,
    s.sample_id,
    s.visit,
    p.timepoint_hr,
    p.concentration,
    p.blq_flag
FROM pk_results p
JOIN samples s
    ON p.sample_id = s.sample_id
WHERE (s.subject_id, p.timepoint_hr) IN (
    SELECT
        s2.subject_id,
        p2.timepoint_hr
    FROM pk_results p2
    JOIN samples s2
        ON p2.sample_id = s2.sample_id
    GROUP BY
        s2.subject_id,
        p2.timepoint_hr
    HAVING COUNT(*) > 1
)
ORDER BY
    s.subject_id,
    p.timepoint_hr,
    s.sample_id;



-- Query 07: Same subject, same visit and same PK timepoint

SELECT
    s.subject_id,
    s.visit,
    p.timepoint_hr,
    COUNT(*) AS record_count,
    STRING_AGG(s.sample_id, ', ') AS sample_ids
FROM pk_results p
JOIN samples s
    ON p.sample_id = s.sample_id
GROUP BY
    s.subject_id,
    s.visit,
    p.timepoint_hr
HAVING COUNT(*) > 1
ORDER BY
    s.subject_id,
    s.visit,
    p.timepoint_hr;
