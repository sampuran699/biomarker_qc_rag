
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import text

from src.database import engine


def get_current_time():
    """Return current UTC time as a naive datetime for PostgreSQL."""

    return datetime.now(timezone.utc).replace(tzinfo=None)


def start_pipeline_run():
    """Create a new pipeline execution record."""

    run_id = str(uuid4())
    start_time = get_current_time()

    query = text("""
        INSERT INTO pipeline_runs (
            run_id,
            start_time,
            pipeline_status
        )
        VALUES (
            :run_id,
            :start_time,
            'RUNNING'
        )
    """)

    with engine.begin() as connection:
        connection.execute(
            query,
            {
                "run_id": run_id,
                "start_time": start_time,
            }
        )

    return run_id, start_time


def finish_pipeline_run(
    run_id,
    start_time,
    pipeline_status,
    python_qc_status=None,
    sql_qc_status=None,
    error_count=0,
    warning_count=0,
):
    """Update a pipeline execution record with final results."""

    if pipeline_status not in {"SUCCESS", "FAILED"}:
        raise ValueError("Invalid pipeline status.")

    end_time = get_current_time()

    duration_seconds = round(
        (end_time - start_time).total_seconds(),
        3
    )

    query = text("""
        UPDATE pipeline_runs

        SET
            end_time = :end_time,
            duration_seconds = :duration_seconds,
            pipeline_status = :pipeline_status,
            python_qc_status = :python_qc_status,
            sql_qc_status = :sql_qc_status,
            error_count = :error_count,
            warning_count = :warning_count

        WHERE run_id = :run_id
    """)

    with engine.begin() as connection:

        result = connection.execute(
            query,
            {
                "run_id": run_id,
                "end_time": end_time,
                "duration_seconds": duration_seconds,
                "pipeline_status": pipeline_status,
                "python_qc_status": python_qc_status,
                "sql_qc_status": sql_qc_status,
                "error_count": error_count,
                "warning_count": warning_count,
            }
        )

        if result.rowcount != 1:
            raise RuntimeError(
                f"Pipeline run not found: {run_id}"
            )

    return duration_seconds
