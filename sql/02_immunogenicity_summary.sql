
-- ============================================================
-- 02_immunogenicity_summary.sql
-- Immunogenicity assay analytics
-- ============================================================


-- Query 01: Screening positivity rate by assay

SELECT
    s.assay_type,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
    ) AS positive_screening,
    COUNT(*) FILTER (
        WHERE ir.screening = 'Negative'
    ) AS negative_screening,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ir.screening = 'Positive'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS screening_positivity_rate
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
GROUP BY s.assay_type
ORDER BY s.assay_type;


-- Query 02: Confirmatory positivity rate
-- Denominator: screening-positive records only

SELECT
    s.assay_type,
    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
    ) AS screening_positive_records,
    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
          AND ir.confirmatory = 'Positive'
    ) AS confirmatory_positive_records,
    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
          AND ir.confirmatory = 'Negative'
    ) AS confirmatory_negative_records,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE ir.screening = 'Positive'
              AND ir.confirmatory = 'Positive'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE ir.screening = 'Positive'
            ),
            0
        ),
        2
    ) AS confirmatory_positivity_rate
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
GROUP BY s.assay_type
ORDER BY s.assay_type;


-- Query 03: Titer statistics
-- Only confirmatory-positive records are included

SELECT
    s.assay_type,
    COUNT(ir.titer) AS records_with_titer,
    ROUND(AVG(ir.titer), 2) AS mean_titer,
    ROUND(MIN(ir.titer), 2) AS minimum_titer,
    ROUND(MAX(ir.titer), 2) AS maximum_titer,
    ROUND(
        PERCENTILE_CONT(0.5)
        WITHIN GROUP (ORDER BY ir.titer)::numeric,
        2
    ) AS median_titer,
    ROUND(STDDEV(ir.titer), 2) AS standard_deviation
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
WHERE ir.screening = 'Positive'
  AND ir.confirmatory = 'Positive'
  AND ir.titer IS NOT NULL
GROUP BY s.assay_type
ORDER BY s.assay_type;


-- Query 04: NAB inhibition statistics

SELECT
    COUNT(ir.inhibition_percent) AS records_with_inhibition,
    ROUND(AVG(ir.inhibition_percent), 2) AS mean_inhibition,
    ROUND(MIN(ir.inhibition_percent), 2) AS minimum_inhibition,
    ROUND(MAX(ir.inhibition_percent), 2) AS maximum_inhibition,
    ROUND(
        PERCENTILE_CONT(0.5)
        WITHIN GROUP (ORDER BY ir.inhibition_percent)::numeric,
        2
    ) AS median_inhibition,
    ROUND(STDDEV(ir.inhibition_percent), 2) AS standard_deviation
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
WHERE s.assay_type = 'NAB';
