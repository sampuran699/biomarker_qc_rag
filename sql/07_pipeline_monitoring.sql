
-- ============================================
-- 1. PIPELINE EXECUTION HISTORY
-- ============================================

SELECT
    run_id,
    start_time,
    end_time,
    duration_seconds,
    pipeline_status,
    python_qc_status,
    sql_qc_status,
    error_count,
    warning_count

FROM pipeline_runs

ORDER BY start_time DESC;


-- ============================================
-- 2. OVERALL PIPELINE STATISTICS
-- ============================================

SELECT
    COUNT(*) AS total_runs,

    COUNT(*) FILTER (
        WHERE pipeline_status = 'SUCCESS'
    ) AS successful_runs,

    COUNT(*) FILTER (
        WHERE pipeline_status = 'FAILED'
    ) AS failed_runs,

    COUNT(*) FILTER (
        WHERE pipeline_status = 'RUNNING'
    ) AS running_runs,

    ROUND(
        AVG(duration_seconds),
        3
    ) AS average_duration_seconds,

    ROUND(
        MAX(duration_seconds),
        3
    ) AS maximum_duration_seconds,

    ROUND(
        MIN(duration_seconds),
        3
    ) AS minimum_duration_seconds

FROM pipeline_runs;


-- ============================================
-- 3. QC FINDINGS ACROSS PIPELINE RUNS
-- ============================================

SELECT
    pipeline_status,

    SUM(error_count) AS total_errors,

    SUM(warning_count) AS total_warnings,

    COUNT(*) AS number_of_runs

FROM pipeline_runs

GROUP BY pipeline_status

ORDER BY pipeline_status;


-- ============================================
-- 4. LATEST PIPELINE EXECUTION
-- ============================================

SELECT
    run_id,
    start_time,
    duration_seconds,
    pipeline_status,
    error_count,
    warning_count

FROM pipeline_runs

ORDER BY start_time DESC

LIMIT 1;
