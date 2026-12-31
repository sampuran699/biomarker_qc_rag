
-- =====================================================
-- 01. STUDY SUMMARY
-- Study-level overview of subjects and samples
-- =====================================================

SELECT
    st.study_id,
    st.study_name,

    COUNT(DISTINCT sub.subject_id) AS total_subjects,

    COUNT(DISTINCT sam.sample_id) AS total_samples,

    COUNT(DISTINCT sam.assay_type) AS assay_types,

    COUNT(DISTINCT sam.visit) AS total_visits

FROM studies st

LEFT JOIN subjects sub
    ON st.study_id = sub.study_id

LEFT JOIN samples sam
    ON sub.subject_id = sam.subject_id

GROUP BY
    st.study_id,
    st.study_name

ORDER BY
    st.study_id;



-- =====================================================
-- 02. ASSAY-LEVEL SAMPLE DISTRIBUTION
-- =====================================================

SELECT
    assay_type,
    COUNT(*) AS total_samples,
    COUNT(DISTINCT subject_id) AS unique_subjects,
    COUNT(DISTINCT visit) AS total_visits

FROM samples

GROUP BY assay_type

ORDER BY assay_type;



-- =====================================================
-- 03. SUBJECT DISTRIBUTION ACROSS VISITS
-- =====================================================

SELECT
    assay_type,
    visit,
    COUNT(*) AS total_samples,
    COUNT(DISTINCT subject_id) AS unique_subjects

FROM samples

GROUP BY
    assay_type,
    visit

ORDER BY
    assay_type,
    visit;



-- =====================================================
-- 04. DATA COMPLETENESS BY ASSAY
-- =====================================================

SELECT
    'ADA' AS assay_type,
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE screening IS NULL) AS missing_screening,
    COUNT(*) FILTER (WHERE confirmatory IS NULL) AS missing_confirmatory,
    COUNT(*) FILTER (WHERE titer IS NULL) AS missing_titer

FROM immunogenicity_results ir
JOIN samples s ON ir.sample_id = s.sample_id
WHERE s.assay_type = 'ADA'

UNION ALL

SELECT
    'TAB',
    COUNT(*),
    COUNT(*) FILTER (WHERE screening IS NULL),
    COUNT(*) FILTER (WHERE confirmatory IS NULL),
    COUNT(*) FILTER (WHERE titer IS NULL)

FROM immunogenicity_results ir
JOIN samples s ON ir.sample_id = s.sample_id
WHERE s.assay_type = 'TAB'

UNION ALL

SELECT
    'NAB',
    COUNT(*),
    COUNT(*) FILTER (WHERE screening IS NULL),
    COUNT(*) FILTER (WHERE confirmatory IS NULL),
    COUNT(*) FILTER (WHERE titer IS NULL)

FROM immunogenicity_results ir
JOIN samples s ON ir.sample_id = s.sample_id
WHERE s.assay_type = 'NAB';



-- =====================================================
-- 05. CONDITIONAL IMMUNOGENICITY DATA COMPLETENESS
-- =====================================================

SELECT
    s.assay_type,

    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
    ) AS positive_screening,

    COUNT(*) FILTER (
        WHERE ir.screening = 'Negative'
    ) AS negative_screening,

    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
          AND ir.confirmatory IS NULL
    ) AS positive_without_confirmatory,

    COUNT(*) FILTER (
        WHERE ir.screening = 'Positive'
          AND ir.titer IS NULL
    ) AS positive_without_titer,

    COUNT(*) FILTER (
        WHERE ir.screening = 'Negative'
          AND ir.confirmatory IS NOT NULL
    ) AS negative_with_confirmatory,

    COUNT(*) FILTER (
        WHERE ir.screening = 'Negative'
          AND ir.titer IS NOT NULL
    ) AS negative_with_titer

FROM immunogenicity_results ir

JOIN samples s
    ON ir.sample_id = s.sample_id

GROUP BY s.assay_type

ORDER BY s.assay_type;



-- =====================================================
-- 06. RECORDS WITH MISSING TITERS
-- =====================================================

SELECT
    s.assay_type,
    s.sample_id,
    s.subject_id,
    s.visit,
    ir.screening,
    ir.confirmatory,
    ir.titer

FROM immunogenicity_results ir

JOIN samples s
    ON ir.sample_id = s.sample_id

WHERE
    ir.screening = 'Positive'
    AND ir.titer IS NULL

ORDER BY
    s.assay_type,
    s.subject_id;


-- Query 07: Screening and confirmatory result distribution

SELECT
    s.assay_type,
    ir.screening,
    ir.confirmatory,
    COUNT(*) AS total_records
FROM immunogenicity_results ir
JOIN samples s
    ON ir.sample_id = s.sample_id
GROUP BY
    s.assay_type,
    ir.screening,
    ir.confirmatory
ORDER BY
    s.assay_type,
    ir.screening,
    ir.confirmatory;