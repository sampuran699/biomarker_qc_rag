
import time

from src.ingestion import ingest_all
from src.standardisation import standardise_data
from src.qc import run_qc
from src.database_loader import load_data
from src.sql_qc import run_sql_qc
from src.pipeline_logger import setup_logger
from src.pipeline_tracker import (
    start_pipeline_run,
    finish_pipeline_run,
)


logger = setup_logger()


def execute_stage(stage_name, function, *args, **kwargs):

    logger.info("Starting stage: %s", stage_name)

    start_time = time.perf_counter()

    try:

        result = function(*args, **kwargs)

        elapsed_time = time.perf_counter() - start_time

        logger.info(
            "Completed stage: %s | Duration: %.2f seconds",
            stage_name,
            elapsed_time
        )

        return result

    except Exception:

        elapsed_time = time.perf_counter() - start_time

        logger.exception(
            "Failed stage: %s | Duration: %.2f seconds",
            stage_name,
            elapsed_time
        )

        raise


def run_pipeline():

    pipeline_start = time.perf_counter()

    run_id = None
    start_time = None

    python_qc = None
    sql_qc = None

    pipeline_status = "FAILED"

    logger.info("=" * 60)
    logger.info("BIOMARKER DATA ENGINEERING PIPELINE STARTED")
    logger.info("=" * 60)

    try:

        # Register pipeline execution

        run_id, start_time = start_pipeline_run()

        logger.info("Pipeline Run ID: %s", run_id)

        # STEP 1: INGESTION

        raw_data = execute_stage(
            "Data Ingestion",
            ingest_all
        )

        # STEP 2: STANDARDISATION

        standardised_data = execute_stage(
            "Data Standardisation",
            standardise_data,
            raw_data
        )

        # STEP 3: PYTHON QC

        python_qc = execute_stage(
            "Python QC",
            run_qc,
            standardised_data
        )

        python_errors = int(
            python_qc["summary"]["errors"].sum()
        )

        python_warnings = int(
            python_qc["summary"]["warnings"].sum()
        )

        logger.info(
            "Python QC findings: %s errors, %s warnings",
            python_errors,
            python_warnings
        )

        if not python_qc["passed"]:

            logger.error("Pipeline stopped: Python QC failed.")

            return {
                "passed": False,
                "stage": "Python QC",
                "python_qc": python_qc,
            }

        # STEP 4: DATABASE LOADING

        execute_stage(
            "Database Loading",
            load_data,
            standardised_data
        )

        # STEP 5: SQL QC

        sql_qc = execute_stage(
            "SQL QC",
            run_sql_qc
        )

        sql_errors = len(sql_qc["errors"])
        sql_warnings = len(sql_qc["warnings"])

        pipeline_status = (
            "SUCCESS" if sql_qc["passed"] else "FAILED"
        )

        logger.info(
            "SQL QC findings: %s errors, %s warnings",
            sql_errors,
            sql_warnings
        )

        return {
            "passed": sql_qc["passed"],
            "python_qc": python_qc,
            "sql_qc": sql_qc,
        }

    except Exception:

        logger.exception("Pipeline execution failed.")

        raise

    finally:

        # Update execution record

        if run_id is not None:

            try:

                python_qc_status = (
                    "PASSED"
                    if python_qc is not None
                    and python_qc["passed"]
                    else "FAILED"
                    if python_qc is not None
                    else None
                )

                sql_qc_status = (
                    "PASSED"
                    if sql_qc is not None
                    and sql_qc["passed"]
                    else "FAILED"
                    if sql_qc is not None
                    else None
                )

                error_count = 0
                warning_count = 0

                if python_qc is not None:

                    error_count += int(
                        python_qc["summary"]["errors"].sum()
                    )

                    warning_count += int(
                        python_qc["summary"]["warnings"].sum()
                    )

                if sql_qc is not None:

                    error_count += int(
                        sql_qc["errors"]["finding_count"].sum()
                    )

                    warning_count += int(
                        sql_qc["warnings"]["finding_count"].sum()
                    )

                duration = finish_pipeline_run(
                    run_id=run_id,
                    start_time=start_time,
                    pipeline_status=pipeline_status,
                    python_qc_status=python_qc_status,
                    sql_qc_status=sql_qc_status,
                    error_count=error_count,
                    warning_count=warning_count,
                )

                logger.info(
                    "Pipeline execution record updated. "
                    "Run ID: %s | Status: %s | Duration: %.3f seconds",
                    run_id,
                    pipeline_status,
                    duration
                )

            except Exception:

                logger.exception(
                    "Failed to update pipeline execution record."
                )


if __name__ == "__main__":

    results = run_pipeline()
