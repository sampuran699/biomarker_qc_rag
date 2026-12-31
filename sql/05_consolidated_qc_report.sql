
-- ============================================================
-- 05_consolidated_qc_report.sql
-- Consolidated SQL Data Quality Report
-- ============================================================

WITH qc_checks AS (

    -- 01. Missing assay results
    SELECT
        'Missing assay results' AS check_name,
        'ERROR' AS severity,
        COUNT(*) AS finding_count
    FROM samples s
    WHERE
        (
            s.assay_type IN ('ADA', 'TAB', 'NAB')
            AND NOT EXISTS (
                SELECT 1
                FROM immunogenicity_results ir
                WHERE ir.sample_id = s.sample_id
            )
        )
        OR
        (
            s.assay_type = 'PK'
            AND NOT EXISTS (
                SELECT 1
                FROM pk_results pr
                WHERE pr.sample_id = s.sample_id
            )
        )

    UNION ALL

    -- 02. Invalid subject references
    SELECT
        'Invalid subject references',
        'ERROR',
        COUNT(*)
    FROM samples s
    LEFT JOIN subjects sub
        ON s.subject_id = sub.subject_id
    WHERE sub.subject_id IS NULL

    UNION ALL

    -- 03. Invalid study references
    SELECT
        'Invalid study references',
        'ERROR',
        COUNT(*)
    FROM subjects sub
    LEFT JOIN studies st
        ON sub.study_id = st.study_id
    WHERE st.study_id IS NULL

    UNION ALL

    -- 04. Duplicate sample IDs
    SELECT
        'Duplicate sample IDs',
        'ERROR',
        COUNT(*)
    FROM (
        SELECT sample_id
        FROM samples
        GROUP BY sample_id
        HAVING COUNT(*) > 1
    ) duplicates

    UNION ALL

    -- 05. Invalid immunogenicity values
    SELECT
        'Invalid immunogenicity values',
        'ERROR',
        COUNT(*)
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
        )

    UNION ALL

    -- 06. Invalid PK values
    SELECT
        'Invalid PK values',
        'ERROR',
        COUNT(*)
    FROM pk_results
    WHERE
        timepoint_hr < 0
        OR concentration < 0
        OR blq_flag NOT IN ('Y', 'N')

    UNION ALL

    -- 07. Missing metadata
    SELECT
        'Missing metadata',
        'WARNING',
        (
            SELECT COUNT(*)
            FROM studies
            WHERE study_name IS NULL
               OR TRIM(study_name) = ''
        )
        +
        (
            SELECT COUNT(*)
            FROM subjects
            WHERE study_id IS NULL
               OR TRIM(study_id) = ''
        )
        +
        (
            SELECT COUNT(*)
            FROM samples
            WHERE visit IS NULL
               OR TRIM(visit) = ''
        )
        +
        (
            SELECT COUNT(*)
            FROM samples
            WHERE date_drawn IS NULL
        )

    UNION ALL

    -- 08. Repeated PK subject/visit/timepoint combinations
    SELECT
        'Repeated PK subject/visit/timepoint combinations',
        'WARNING',
        COUNT(*)
    FROM (
        SELECT
            s.subject_id,
            s.visit,
            p.timepoint_hr
        FROM pk_results p
        JOIN samples s
            ON p.sample_id = s.sample_id
        GROUP BY
            s.subject_id,
            s.visit,
            p.timepoint_hr
        HAVING COUNT(*) > 1
    ) repeated_pk

    UNION ALL

    -- 09. Immunogenicity logical consistency
    SELECT
        'Immunogenicity logical consistency',
        'ERROR',
        COUNT(*)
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
        )
)

SELECT
    check_name,
    severity,
    finding_count,
    CASE
        WHEN finding_count = 0 THEN 'PASSED'
        WHEN severity = 'ERROR' THEN 'FAILED'
        ELSE 'WARNING'
    END AS status
FROM qc_checks
ORDER BY
    CASE severity
        WHEN 'ERROR' THEN 1
        WHEN 'WARNING' THEN 2
        ELSE 3
    END,
    check_name;
