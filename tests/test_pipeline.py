
import pandas as pd
import pytest

from unittest.mock import patch, MagicMock, call

from src import pipeline


@pytest.fixture
def sample_data():
    return {"samples": pd.DataFrame({"sample_id": ["S001"]})}


@pytest.fixture
def passing_python_qc():
    return {
        "passed": True,
        "summary": pd.DataFrame({
            "errors": [0, 0],
            "warnings": [1, 0]
        })
    }


@pytest.fixture
def passing_sql_qc():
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
def pipeline_mocks():
    """Mock external stages and pipeline tracking."""

    with (
        patch.object(pipeline, "start_pipeline_run",
                     return_value=(101, "2026-12-31 10:00:00")) as start_run,

        patch.object(pipeline, "ingest_all",
                     return_value={"raw": "data"}) as ingestion,

        patch.object(pipeline, "standardise_data",
                     return_value={"standardised": "data"}) as standardisation,

        patch.object(pipeline, "run_qc") as python_qc,

        patch.object(pipeline, "load_data") as database_load,

        patch.object(pipeline, "run_sql_qc") as sql_qc,

        patch.object(pipeline, "finish_pipeline_run",
                     return_value=12.5) as finish_run
    ):
        yield {
            "start_run": start_run,
            "ingestion": ingestion,
            "standardisation": standardisation,
            "python_qc": python_qc,
            "database_load": database_load,
            "sql_qc": sql_qc,
            "finish_run": finish_run,
        }


def test_run_pipeline_success(
    pipeline_mocks,
    passing_python_qc,
    passing_sql_qc
):
    """All pipeline stages should execute successfully."""

    mocks = pipeline_mocks

    mocks["python_qc"].return_value = passing_python_qc
    mocks["sql_qc"].return_value = passing_sql_qc

    result = pipeline.run_pipeline()

    assert result["passed"] is True
    assert result["python_qc"] == passing_python_qc
    assert result["sql_qc"] == passing_sql_qc

    mocks["start_run"].assert_called_once()
    mocks["ingestion"].assert_called_once()
    mocks["standardisation"].assert_called_once_with({"raw": "data"})
    mocks["python_qc"].assert_called_once_with({"standardised": "data"})
    mocks["database_load"].assert_called_once_with({"standardised": "data"})
    mocks["sql_qc"].assert_called_once()

    mocks["finish_run"].assert_called_once()


def test_run_pipeline_python_qc_failure_stops_pipeline(
    pipeline_mocks
):
    """Failed Python QC should prevent database loading and SQL QC."""

    mocks = pipeline_mocks

    failed_qc = {
        "passed": False,
        "summary": pd.DataFrame({
            "errors": [2],
            "warnings": [1]
        })
    }

    mocks["python_qc"].return_value = failed_qc

    result = pipeline.run_pipeline()

    assert result["passed"] is False
    assert result["stage"] == "Python QC"

    mocks["database_load"].assert_not_called()
    mocks["sql_qc"].assert_not_called()

    finish_kwargs = mocks["finish_run"].call_args.kwargs

    assert finish_kwargs["pipeline_status"] == "FAILED"
    assert finish_kwargs["python_qc_status"] == "FAILED"
    assert finish_kwargs["sql_qc_status"] is None
    assert finish_kwargs["error_count"] == 2
    assert finish_kwargs["warning_count"] == 1


def test_run_pipeline_sql_qc_failure(
    pipeline_mocks,
    passing_python_qc
):
    """Failed SQL QC should mark the pipeline as failed."""

    mocks = pipeline_mocks

    mocks["python_qc"].return_value = passing_python_qc

    failed_sql_qc = {
        "passed": False,
        "errors": pd.DataFrame({
            "finding_count": [3]
        }),
        "warnings": pd.DataFrame({
            "finding_count": [2]
        })
    }

    mocks["sql_qc"].return_value = failed_sql_qc

    result = pipeline.run_pipeline()

    assert result["passed"] is False

    finish_kwargs = mocks["finish_run"].call_args.kwargs

    assert finish_kwargs["pipeline_status"] == "FAILED"
    assert finish_kwargs["python_qc_status"] == "PASSED"
    assert finish_kwargs["sql_qc_status"] == "FAILED"
    assert finish_kwargs["error_count"] == 3
    assert finish_kwargs["warning_count"] == 3


def test_run_pipeline_ingestion_failure(pipeline_mocks):
    """An ingestion exception should propagate."""

    mocks = pipeline_mocks

    mocks["ingestion"].side_effect = RuntimeError(
        "Ingestion failed"
    )

    with pytest.raises(RuntimeError, match="Ingestion failed"):
        pipeline.run_pipeline()

    mocks["standardisation"].assert_not_called()
    mocks["python_qc"].assert_not_called()
    mocks["database_load"].assert_not_called()
    mocks["sql_qc"].assert_not_called()

    finish_kwargs = mocks["finish_run"].call_args.kwargs

    assert finish_kwargs["pipeline_status"] == "FAILED"
    assert finish_kwargs["python_qc_status"] is None
    assert finish_kwargs["sql_qc_status"] is None


def test_run_pipeline_database_loading_failure(
    pipeline_mocks,
    passing_python_qc
):
    """A database loading exception should propagate."""

    mocks = pipeline_mocks

    mocks["python_qc"].return_value = passing_python_qc

    mocks["database_load"].side_effect = RuntimeError(
        "Database loading failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database loading failed"
    ):
        pipeline.run_pipeline()

    mocks["sql_qc"].assert_not_called()

    finish_kwargs = mocks["finish_run"].call_args.kwargs

    assert finish_kwargs["pipeline_status"] == "FAILED"
    assert finish_kwargs["python_qc_status"] == "PASSED"
    assert finish_kwargs["sql_qc_status"] is None


def test_run_pipeline_tracking_failure_does_not_hide_result(
    pipeline_mocks,
    passing_python_qc,
    passing_sql_qc
):
    """Tracking failure should not hide a successful pipeline result."""

    mocks = pipeline_mocks

    mocks["python_qc"].return_value = passing_python_qc
    mocks["sql_qc"].return_value = passing_sql_qc

    mocks["finish_run"].side_effect = RuntimeError(
        "Tracking database unavailable"
    )

    result = pipeline.run_pipeline()

    assert result["passed"] is True
    mocks["finish_run"].assert_called_once()


def test_run_pipeline_does_not_finish_without_run_id(
    pipeline_mocks
):
    """Tracking should not be updated if run registration fails."""

    mocks = pipeline_mocks

    mocks["start_run"].return_value = (None, None)

    mocks["python_qc"].return_value = {
        "passed": True,
        "summary": pd.DataFrame({
            "errors": [0],
            "warnings": [0]
        })
    }

    mocks["sql_qc"].return_value = {
        "passed": True,
        "errors": pd.DataFrame({
            "finding_count": [0]
        }),
        "warnings": pd.DataFrame({
            "finding_count": [0]
        })
    }

    result = pipeline.run_pipeline()

    assert result["passed"] is True
    mocks["finish_run"].assert_not_called()


def test_execute_stage_returns_function_result():
    """execute_stage should return the stage output."""

    expected = {"result": "success"}
    stage_function = MagicMock(return_value=expected)

    result = pipeline.execute_stage(
        "Test Stage",
        stage_function,
        "input"
    )

    assert result == expected
    stage_function.assert_called_once_with("input")


def test_execute_stage_reraises_exception():
    """execute_stage should log and propagate stage failures."""

    stage_function = MagicMock(
        side_effect=ValueError("Stage failed")
    )

    with pytest.raises(ValueError, match="Stage failed"):
        pipeline.execute_stage(
            "Test Stage",
            stage_function
        )

    stage_function.assert_called_once()
