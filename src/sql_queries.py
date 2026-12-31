
from sqlalchemy import text

from src.database import engine


def execute_query(query, params=None):
    """
    Execute a read-only investigation query
    and return results as a list of dictionaries.
    """

    with engine.connect() as connection:
        results = connection.execute(
            text(query),
            params or {}
        ).mappings().all()

    return [dict(row) for row in results]


def get_qc_summary():
    """Retrieve the consolidated QC report."""

    # Use the existing consolidated SQL QC implementation.
    from src.sql_qc import run_sql_qc

    return run_sql_qc()["summary"].to_dict(
        orient="records"
    )


def get_repeated_pk_details():
    """Find repeated subject/visit/timepoint combinations."""

    query = """
        SELECT
            s.subject_id,
            s.visit,
            p.timepoint_hr,
            COUNT(*) AS record_count,
            ARRAY_AGG(
                p.sample_id ORDER BY p.sample_id
            ) AS sample_ids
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
    """

    return execute_query(query)


def get_invalid_pk_records():
    """Find PK records violating basic value constraints."""

    query = """
        SELECT
            p.result_id,
            p.sample_id,
            s.subject_id,
            s.visit,
            p.timepoint_hr,
            p.concentration,
            p.blq_flag
        FROM pk_results p
        JOIN samples s
            ON p.sample_id = s.sample_id
        WHERE
            p.timepoint_hr < 0
            OR p.concentration < 0
            OR (
                p.blq_flag IS NOT NULL
                AND p.blq_flag NOT IN ('Y', 'N')
            )
        ORDER BY p.sample_id;
    """

    return execute_query(query)


def get_missing_assay_results():
    """Find samples without corresponding assay results."""

    query = """
        SELECT
            s.sample_id,
            s.subject_id,
            s.assay_type,
            s.visit,
            s.date_drawn
        FROM samples s
        LEFT JOIN immunogenicity_results ir
            ON s.sample_id = ir.sample_id
        LEFT JOIN pk_results pr
            ON s.sample_id = pr.sample_id
        WHERE
            (
                s.assay_type IN ('ADA', 'TAB', 'NAB')
                AND ir.sample_id IS NULL
            )
            OR
            (
                s.assay_type = 'PK'
                AND pr.sample_id IS NULL
            )
        ORDER BY
            s.assay_type,
            s.subject_id;
    """

    return execute_query(query)


def get_immunogenicity_summary():
    """Summarise immunogenicity screening and confirmatory results."""

    query = """
        SELECT
            s.assay_type,
            COUNT(*) AS total_records,

            COUNT(*) FILTER (
                WHERE ir.screening = 'Positive'
            ) AS screening_positive,

            COUNT(*) FILTER (
                WHERE ir.screening = 'Negative'
            ) AS screening_negative,

            COUNT(*) FILTER (
                WHERE ir.confirmatory = 'Positive'
            ) AS confirmatory_positive,

            COUNT(*) FILTER (
                WHERE ir.confirmatory = 'Negative'
            ) AS confirmatory_negative

        FROM immunogenicity_results ir
        JOIN samples s
            ON ir.sample_id = s.sample_id
        GROUP BY s.assay_type
        ORDER BY s.assay_type;
    """

    return execute_query(query)


def get_pipeline_history(limit=10):
    """Retrieve recent pipeline execution history."""

    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= 100
    ):
        raise ValueError("Limit must be an integer between 1 and 100.")

    query = """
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
        ORDER BY start_time DESC
        LIMIT :limit;
    """

    return execute_query(
        query,
        {"limit": limit}
    )


# Registry of available investigation queries.

QUERY_REGISTRY = {
    "qc_summary": get_qc_summary,
    "repeated_pk": get_repeated_pk_details,
    "invalid_pk": get_invalid_pk_records,
    "missing_assay_results": get_missing_assay_results,
    "immunogenicity_summary": get_immunogenicity_summary,
    "pipeline_history": get_pipeline_history,
}


def run_investigation_query(query_name, **kwargs):
    """
    Execute a registered investigation query.

    Arbitrary SQL is not accepted.
    """

    if query_name not in QUERY_REGISTRY:
        raise ValueError(
            f"Unknown investigation query: {query_name}. "
            f"Available queries: {list(QUERY_REGISTRY)}"
        )

    query_function = QUERY_REGISTRY[query_name]

    return query_function(**kwargs)


if __name__ == "__main__":

    test_queries = [
        "qc_summary",
        "repeated_pk",
        "invalid_pk",
        "missing_assay_results",
        "immunogenicity_summary",
        "pipeline_history"
    ]

    for query_name in test_queries:

        print("\n" + "=" * 75)
        print(f"INVESTIGATION QUERY: {query_name}")
        print("=" * 75)

        results = run_investigation_query(query_name)

        print(f"Records returned: {len(results)}")

        for record in results[:5]:
            print(record)

        if len(results) > 5:
            print(f"... and {len(results) - 5} more records")
