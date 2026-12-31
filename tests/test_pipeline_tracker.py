
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from src import pipeline_tracker


def test_get_current_time_returns_naive_utc_datetime():
    """The returned datetime should be UTC-based and timezone-naive."""

    result = pipeline_tracker.get_current_time()

    assert isinstance(result, datetime)
    assert result.tzinfo is None


def test_start_pipeline_run_inserts_running_record():
    """Starting a run should insert a RUNNING record."""

    mock_engine = MagicMock()
    mock_connection = mock_engine.begin.return_value.__enter__.return_value

    fixed_time = datetime(2026, 12, 31, 10, 0, 0)

    with patch.object(pipeline_tracker, "engine", mock_engine):
        with patch.object(
            pipeline_tracker,
            "get_current_time",
            return_value=fixed_time
        ):
            with patch.object(
                pipeline_tracker,
                "uuid4",
                return_value="test-run-id"
            ):
                run_id, start_time = pipeline_tracker.start_pipeline_run()

    assert run_id == "test-run-id"
    assert start_time == fixed_time

    mock_engine.begin.assert_called_once()
    mock_connection.execute.assert_called_once()

    query, params = mock_connection.execute.call_args.args

    assert "INSERT INTO pipeline_runs" in str(query)
    assert "RUNNING" in str(query)
    assert params["run_id"] == "test-run-id"
    assert params["start_time"] == fixed_time


def test_finish_pipeline_run_updates_record():
    """Finishing a run should update its execution record."""

    mock_engine = MagicMock()
    mock_connection = mock_engine.begin.return_value.__enter__.return_value

    mock_connection.execute.return_value.rowcount = 1

    start_time = datetime(2026, 12, 31, 10, 0, 0)
    end_time = start_time + timedelta(seconds=12.3456)

    with patch.object(pipeline_tracker, "engine", mock_engine):
        with patch.object(
            pipeline_tracker,
            "get_current_time",
            return_value=end_time
        ):
            duration = pipeline_tracker.finish_pipeline_run(
                run_id="test-run-id",
                start_time=start_time,
                pipeline_status="SUCCESS",
                python_qc_status="PASSED",
                sql_qc_status="PASSED",
                error_count=0,
                warning_count=2
            )

    assert duration == 12.346

    mock_engine.begin.assert_called_once()
    mock_connection.execute.assert_called_once()

    query, params = mock_connection.execute.call_args.args

    assert "UPDATE pipeline_runs" in str(query)
    assert params["run_id"] == "test-run-id"
    assert params["pipeline_status"] == "SUCCESS"
    assert params["python_qc_status"] == "PASSED"
    assert params["sql_qc_status"] == "PASSED"
    assert params["error_count"] == 0
    assert params["warning_count"] == 2
    assert params["duration_seconds"] == 12.346


@pytest.mark.parametrize(
    "status",
    ["RUNNING", "PENDING", "COMPLETED", "INVALID"]
)
def test_finish_pipeline_run_rejects_invalid_status(status):
    """Only SUCCESS and FAILED should be accepted."""

    mock_engine = MagicMock()

    with patch.object(pipeline_tracker, "engine", mock_engine):
        with pytest.raises(
            ValueError,
            match="Invalid pipeline status"
        ):
            pipeline_tracker.finish_pipeline_run(
                run_id="test-run-id",
                start_time=datetime(2026, 12, 31, 10, 0, 0),
                pipeline_status=status
            )

    # Validation should happen before database interaction.
    mock_engine.begin.assert_not_called()


def test_finish_pipeline_run_accepts_failed_status():
    """FAILED is a valid final pipeline status."""

    mock_engine = MagicMock()
    mock_connection = mock_engine.begin.return_value.__enter__.return_value
    mock_connection.execute.return_value.rowcount = 1

    start_time = datetime(2026, 12, 31, 10, 0, 0)

    with patch.object(pipeline_tracker, "engine", mock_engine):
        with patch.object(
            pipeline_tracker,
            "get_current_time",
            return_value=start_time + timedelta(seconds=5)
        ):
            duration = pipeline_tracker.finish_pipeline_run(
                run_id="test-run-id",
                start_time=start_time,
                pipeline_status="FAILED"
            )

    assert duration == 5.0

    params = mock_connection.execute.call_args.args[1]

    assert params["pipeline_status"] == "FAILED"
    assert params["python_qc_status"] is None
    assert params["sql_qc_status"] is None
    assert params["error_count"] == 0
    assert params["warning_count"] == 0


def test_finish_pipeline_run_raises_when_record_not_found():
    """An update affecting no records should raise RuntimeError."""

    mock_engine = MagicMock()
    mock_connection = mock_engine.begin.return_value.__enter__.return_value

    mock_connection.execute.return_value.rowcount = 0

    start_time = datetime(2026, 12, 31, 10, 0, 0)

    with patch.object(pipeline_tracker, "engine", mock_engine):
        with patch.object(
            pipeline_tracker,
            "get_current_time",
            return_value=start_time + timedelta(seconds=5)
        ):
            with pytest.raises(
                RuntimeError,
                match="Pipeline run not found"
            ):
                pipeline_tracker.finish_pipeline_run(
                    run_id="missing-run",
                    start_time=start_time,
                    pipeline_status="SUCCESS"
                )


# Database errors should propagate from the tracker.
def test_start_pipeline_run_propagates_database_error():
    """A failed INSERT should not be silently ignored."""

    mock_engine = MagicMock()
    mock_connection = mock_engine.begin.return_value.__enter__.return_value

    mock_connection.execute.side_effect = RuntimeError(
        "Database unavailable"
    )

    with patch.object(pipeline_tracker, "engine", mock_engine):
        with pytest.raises(
            RuntimeError,
            match="Database unavailable"
        ):
            pipeline_tracker.start_pipeline_run()
