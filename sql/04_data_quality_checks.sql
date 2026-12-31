
-- ============================================================
-- 04_data_quality_checks.sql
-- SQL-based Data Quality Monitoring
-- ============================================================


-- Query 01: Missing assay results
-- Identify samples without corresponding result records.

SELECT
    s.assay_type,
    COUNT(*) AS samples_without_results
FROM samples s
LEFT JOIN immunogenicity_results ir
    ON s.sample_id = ir.sample_id
LEFT JOIN pk_results pr
    ON s.sample_id = pr.sample_id
WHERE
    (s.assay_type IN ('ADA', 'TAB', 'NAB') AND ir.sample_id IS NULL)
    OR
    (s.assay_type = 'PK' AND pr.sample_id IS NULL)
GROUP BY s.assay_type
ORDER BY s.assay_type;


-- Query 02: Invalid subject references
-- ERROR: Samples referencing subjects that do not exist.

SELECT
    s.sample_id,
    s.subject_id,
    s.assay_type
FROM samples s
LEFT JOIN subjects sub
    ON s.subject_id = sub.subject_id
WHERE sub.subject_id IS NULL;


-- Query 03: Invalid study references
-- ERROR: Subjects referencing studies that do not exist.

SELECT
    sub.subject_id,
    sub.study_id
FROM subjects sub
LEFT JOIN studies st
    ON sub.study_id = st.study_id
WHERE st.study_id IS NULL;


-- Query 04: Duplicate sample identifiers
-- ERROR: Sample IDs should be unique.

SELECT
    sample_id,
    COUNT(*) AS record_count
FROM samples
GROUP BY sample_id
HAVING COUNT(*) > 1;


-- Query 05: Invalid immunogenicity values
-- ERROR: Values outside the current project QC rules.

SELECT
    s.assay_type,
    ir.sample_id,
    ir.screening,
    ir.confirmatory,
    ir.titer,
    ir.inhibition_percent
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
WHERE
    (
        ir.screening IS NOT NULL
        AND ir.screening NOT IN ('Positive', 'Negative')
    )
    OR
    (
        ir.confirmatory IS NOT NULL
        AND ir.confirmatory NOT IN ('Positive', 'Negative')
    )
    OR
    (
        ir.titer IS NOT NULL
        AND ir.titer <= 0
    )
    OR
    (
        s.assay_type = 'NAB'
        AND ir.inhibition_percent IS NOT NULL
        AND (
            ir.inhibition_percent < 0
            OR ir.inhibition_percent > 100
        )
    );


-- Query 06: Invalid PK values
-- ERROR: Negative timepoints or concentrations,
-- and invalid BLQ flags.

SELECT
    sample_id,
    timepoint_hr,
    concentration,
    blq_flag
FROM pk_results
WHERE
    timepoint_hr < 0
    OR concentration < 0
    OR blq_flag NOT IN ('Y', 'N');


-- Query 07: Missing metadata
-- WARNING: Missing important study, subject or sample information.

SELECT
    'STUDY' AS entity_type,
    study_id AS entity_id,
    'Missing study name' AS issue
FROM studies
WHERE study_name IS NULL
   OR TRIM(study_name) = ''

UNION ALL

SELECT
    'SUBJECT',
    subject_id,
    'Missing study reference'
FROM subjects
WHERE study_id IS NULL
   OR TRIM(study_id) = ''

UNION ALL

SELECT
    'SAMPLE',
    sample_id,
    'Missing visit information'
FROM samples
WHERE visit IS NULL
   OR TRIM(visit) = ''

UNION ALL

SELECT
    'SAMPLE',
    sample_id,
    'Missing collection date'
FROM samples
WHERE date_drawn IS NULL;


-- Query 08: Repeated PK subject/visit/timepoint combinations
-- WARNING: Could represent duplicate records or legitimate replicates.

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


-- Query 09: Immunogenicity logical consistency
-- ERROR: Confirmatory/titer combinations inconsistent
-- with the current project QC rules.

SELECT
    s.assay_type,
    ir.sample_id,
    ir.screening,
    ir.confirmatory,
    ir.titer
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
WHERE
    (
        ir.screening = 'Negative'
        AND (
            ir.confirmatory IS NOT NULL
            OR ir.titer IS NOT NULL
        )
    )
    OR
    (
        ir.screening = 'Positive'
        AND ir.confirmatory IS NULL
    )
    OR
    (
        ir.screening = 'Positive'
        AND ir.confirmatory = 'Positive'
        AND (
            ir.titer IS NULL
            OR ir.titer <= 0
        )
    )
    OR
    (
        ir.screening = 'Positive'
        AND ir.confirmatory = 'Negative'
        AND ir.titer IS NOT NULL
    );
