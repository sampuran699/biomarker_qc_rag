
import pandas as pd
import pytest

from prefect.testing.utilities import prefect_test_harness
from unittest.mock import patch

from src import prefect_pipeline

@pytest.fixture(autouse=True)
def prefect_test_environment():
    with prefect_test_harness():
        yield

@pytest.fixture
def successful_python_qc():
    return {
        "passed": True,
        "summary": pd.DataFrame({
            "errors": [0, 0],
            "warnings": [1, 0]
        })
    }


@pytest.fixture
def successful_sql_qc():
    return {
        "passed": True,
        "errors": pd.DataFrame({
            "finding_count": [0]
        }),
        "warnings": pd.DataFrame({
            "finding_count": [2]
        })
    }


@pytest.fixture
def standardised_data():
    return {"assay": "ADA", "records": 10}


# --------------------------------------------------
# Successful pipeline execution
# --------------------------------------------------

def test_biomarker_pipeline_success(
    successful_python_qc,
    successful_sql_qc,
    standardised_data
):

    with patch.object(
        prefect_pipeline,
        "start_pipeline_run",
        return_value=("run_001", "start_time")
    ) as mock_start:

        with patch.object(
            prefect_pipeline,
            "ingestion_task",
            return_value={"raw": "data"}
        ) as mock_ingestion:

            with patch.object(
                prefect_pipeline,
                "standardisation_task",
                return_value=standardised_data
            ) as mock_standardisation:

                with patch.object(
                    prefect_pipeline,
                    "python_qc_task",
                    return_value=successful_python_qc
                ) as mock_python_qc:

                    with patch.object(
                        prefect_pipeline,
                        "database_loading_task"
                    ) as mock_loading:

                        with patch.object(
                            prefect_pipeline,
                            "sql_qc_task",
                            return_value=successful_sql_qc
                        ) as mock_sql_qc:

                            with patch.object(
                                prefect_pipeline,
                                "finish_pipeline_run",
                                return_value=12.5
                            ) as mock_finish:

                                result = (
                                    prefect_pipeline.biomarker_pipeline()
                                )

    assert result["passed"] is True
    assert result["python_qc"] == successful_python_qc
    assert result["sql_qc"] == successful_sql_qc

    mock_start.assert_called_once()
    mock_ingestion.assert_called_once()
    mock_standardisation.assert_called_once_with({"raw": "data"})
    mock_python_qc.assert_called_once_with(standardised_data)
    mock_loading.assert_called_once_with(standardised_data)
    mock_sql_qc.assert_called_once()

    mock_finish.assert_called_once_with(
        run_id="run_001",
        start_time="start_time",
        pipeline_status="SUCCESS",
        python_qc_status="PASSED",
        sql_qc_status="PASSED",
        error_count=0,
        warning_count=3
    )


# --------------------------------------------------
# Python QC failure
# --------------------------------------------------

def test_biomarker_pipeline_stops_when_python_qc_fails(
    standardised_data
):

    failed_qc = {
        "passed": False,
        "summary": pd.DataFrame({
            "errors": [2],
            "warnings": [1]
        })
    }

    with patch.object(
        prefect_pipeline,
        "start_pipeline_run",
        return_value=("run_002", "start_time")
    ):

        with patch.object(
            prefect_pipeline,
            "ingestion_task",
            return_value={"raw": "data"}
        ):

            with patch.object(
                prefect_pipeline,
                "standardisation_task",
                return_value=standardised_data
            ):

                with patch.object(
                    prefect_pipeline,
                    "python_qc_task",
                    return_value=failed_qc
                ):

                    with patch.object(
                        prefect_pipeline,
                        "database_loading_task"
                    ) as mock_loading:

                        with patch.object(
                            prefect_pipeline,
                            "sql_qc_task"
                        ) as mock_sql_qc:

                            with patch.object(
                                prefect_pipeline,
                                "finish_pipeline_run"
                            ) as mock_finish:

                                result = (
                                    prefect_pipeline.biomarker_pipeline()
                                )

    assert result["passed"] is False
    assert result["stage"] == "Python QC"

    mock_loading.assert_not_called()
    mock_sql_qc.assert_not_called()

    mock_finish.assert_called_once()

    assert (
        mock_finish.call_args.kwargs["pipeline_status"]
        == "FAILED"
    )

    assert (
        mock_finish.call_args.kwargs["python_qc_status"]
        == "FAILED"
    )

    assert mock_finish.call_args.kwargs["error_count"] == 2
    assert mock_finish.call_args.kwargs["warning_count"] == 1


# --------------------------------------------------
# SQL QC failure
# --------------------------------------------------

def test_biomarker_pipeline_marks_sql_qc_failure(
    successful_python_qc,
    standardised_data
):

    failed_sql_qc = {
        "passed": False,
        "errors": pd.DataFrame({
            "finding_count": [3]
        }),
        "warnings": pd.DataFrame({
            "finding_count": [2]
        })
    }

    with patch.object(
        prefect_pipeline,
        "start_pipeline_run",
        return_value=("run_003", "start_time")
    ):

        with patch.object(
            prefect_pipeline,
            "ingestion_task",
            return_value={"raw": "data"}
        ):

            with patch.object(
                prefect_pipeline,
                "standardisation_task",
                return_value=standardised_data
            ):

                with patch.object(
                    prefect_pipeline,
                    "python_qc_task",
                    return_value=successful_python_qc
                ):

                    with patch.object(
                        prefect_pipeline,
                        "database_loading_task"
                    ):

                        with patch.object(
                            prefect_pipeline,
                            "sql_qc_task",
                            return_value=failed_sql_qc
                        ):

                            with patch.object(
                                prefect_pipeline,
                                "finish_pipeline_run"
                            ) as mock_finish:

                                result = (
                                    prefect_pipeline.biomarker_pipeline()
                                )

    assert result["passed"] is False

    assert (
        mock_finish.call_args.kwargs["pipeline_status"]
        == "FAILED"
    )

    assert mock_finish.call_args.kwargs["error_count"] == 3
    assert mock_finish.call_args.kwargs["warning_count"] == 3


# --------------------------------------------------
# Exception handling
# --------------------------------------------------

def test_biomarker_pipeline_propagates_ingestion_failure():

    with patch.object(
        prefect_pipeline,
        "start_pipeline_run",
        return_value=("run_004", "start_time")
    ):

        with patch.object(
            prefect_pipeline,
            "ingestion_task",
            side_effect=RuntimeError("Ingestion failed")
        ):

            with patch.object(
                prefect_pipeline,
                "finish_pipeline_run"
            ) as mock_finish:

                with pytest.raises(
                    RuntimeError,
                    match="Ingestion failed"
                ):
                    prefect_pipeline.biomarker_pipeline()

    mock_finish.assert_called_once()

    assert (
        mock_finish.call_args.kwargs["pipeline_status"]
        == "FAILED"
    )


def test_biomarker_pipeline_handles_tracking_failure(
    successful_python_qc,
    successful_sql_qc,
    standardised_data
):

    with patch.object(
        prefect_pipeline,
        "start_pipeline_run",
        return_value=("run_005", "start_time")
    ):

        with patch.object(
            prefect_pipeline,
            "ingestion_task",
            return_value={"raw": "data"}
        ):

            with patch.object(
                prefect_pipeline,
                "standardisation_task",
                return_value=standardised_data
            ):

                with patch.object(
                    prefect_pipeline,
                    "python_qc_task",
                    return_value=successful_python_qc
                ):

                    with patch.object(
                        prefect_pipeline,
                        "database_loading_task"
                    ):

                        with patch.object(
                            prefect_pipeline,
                            "sql_qc_task",
                            return_value=successful_sql_qc
                        ):

                            with patch.object(
                                prefect_pipeline,
                                "finish_pipeline_run",
                                side_effect=RuntimeError(
                                    "Tracking database unavailable"
                                )
                            ):

                                result = (
                                    prefect_pipeline.biomarker_pipeline()
                                )

    assert result["passed"] is True


def test_biomarker_pipeline_skips_tracking_without_run_id():

    with patch.object(
        prefect_pipeline,
        "start_pipeline_run",
        return_value=(None, None)
    ):

        with patch.object(
            prefect_pipeline,
            "finish_pipeline_run"
        ) as mock_finish:

            with patch.object(
                prefect_pipeline,
                "ingestion_task",
                side_effect=RuntimeError("Ingestion failed")
            ):

                with pytest.raises(
                    RuntimeError,
                    match="Ingestion failed"
                ):
                    prefect_pipeline.biomarker_pipeline()

    mock_finish.assert_not_called()
