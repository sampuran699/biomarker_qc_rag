
import logging

from prefect import flow, task

from src.ingestion import ingest_all
from src.standardisation import standardise_data
from src.qc import run_qc
from src.database_loader import load_data
from src.sql_qc import run_sql_qc

from src.pipeline_tracker import (
    start_pipeline_run,
    finish_pipeline_run,
)

from src.pipeline_logger import setup_logger


logger = setup_logger()


# ==================================================
# PREFECT TASKS
# ==================================================

@task(name="Data Ingestion")
def ingestion_task():

    return ingest_all()


@task(name="Data Standardisation")
def standardisation_task(raw_data):

    return standardise_data(raw_data)


@task(name="Python QC")
def python_qc_task(standardised_data):

    return run_qc(standardised_data)


@task(name="PostgreSQL Data Loading")
def database_loading_task(standardised_data):

    load_data(standardised_data)

    return True


@task(name="SQL QC")
def sql_qc_task():

    return run_sql_qc()


# ==================================================
# PREFECT FLOW
# ==================================================

@flow(
    name="Biomarker Data Engineering Pipeline",
    log_prints=True
)
def biomarker_pipeline():

    run_id = None
    start_time = None

    python_qc = None
    sql_qc = None

    pipeline_status = "FAILED"

    logger.info("BIOMARKER PIPELINE STARTED")

    try:

        # Register execution

        run_id, start_time = start_pipeline_run()

        logger.info("Pipeline Run ID: %s", run_id)

        # STEP 1: INGESTION

        raw_data = ingestion_task()

        # STEP 2: STANDARDISATION

        standardised_data = standardisation_task(
            raw_data
        )

        # STEP 3: PYTHON QC

        python_qc = python_qc_task(
            standardised_data
        )

        logger.info(
            "Python QC errors: %s | warnings: %s",
            python_qc["summary"]["errors"].sum(),
            python_qc["summary"]["warnings"].sum()
        )

        if not python_qc["passed"]:

            logger.error(
                "Pipeline stopped because Python QC failed."
            )

            return {
                "passed": False,
                "stage": "Python QC",
                "python_qc": python_qc,
            }

        # STEP 4: DATABASE LOADING

        database_loading_task(
            standardised_data
        )

        # STEP 5: SQL QC

        sql_qc = sql_qc_task()

        pipeline_status = (
            "SUCCESS"
            if sql_qc["passed"]
            else "FAILED"
        )

        logger.info(
            "SQL QC errors: %s | warnings: %s",
            len(sql_qc["errors"]),
            len(sql_qc["warnings"])
        )

        return {
            "passed": sql_qc["passed"],
            "python_qc": python_qc,
            "sql_qc": sql_qc,
        }

    except Exception:

        logger.exception(
            "Prefect pipeline execution failed."
        )

        raise

    finally:

        # Update PostgreSQL execution history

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
                    "Pipeline tracking updated. "
                    "Status: %s | Duration: %.3f seconds",
                    pipeline_status,
                    duration
                )

            except Exception:

                logger.exception(
                    "Failed to update pipeline tracking."
                )


if __name__ == "__main__":

    biomarker_pipeline()
