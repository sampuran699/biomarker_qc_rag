
from unittest.mock import MagicMock, patch

import pandas as pd

from src.sql_context import (
    get_qc_summary,
    get_repeated_pk_details,
    get_live_sql_context,
)


# --------------------------------------------------
# get_qc_summary tests
# --------------------------------------------------

@patch("src.sql_context.run_sql_qc")
def test_get_qc_summary_returns_records(mock_run_sql_qc):

    mock_run_sql_qc.return_value = {
        "summary": pd.DataFrame([
            {
                "check_name": "Missing Assay Results",
                "severity": "ERROR",
                "finding_count": 0,
                "status": "PASS",
            },
            {
                "check_name": "Repeated PK Combinations",
                "severity": "WARNING",
                "finding_count": 3,
                "status": "WARNING",
            },
        ])
    }

    result = get_qc_summary()

    assert len(result) == 2

    assert result[0] == {
        "check_name": "Missing Assay Results",
        "severity": "ERROR",
        "finding_count": 0,
        "status": "PASS",
    }

    assert result[1]["finding_count"] == 3

    mock_run_sql_qc.assert_called_once()


@patch("src.sql_context.run_sql_qc")
def test_get_qc_summary_returns_empty_list(mock_run_sql_qc):

    mock_run_sql_qc.return_value = {
        "summary": pd.DataFrame()
    }

    result = get_qc_summary()

    assert result == []


@patch("src.sql_context.run_sql_qc")
def test_get_qc_summary_propagates_errors(mock_run_sql_qc):

    mock_run_sql_qc.side_effect = RuntimeError(
        "SQL QC execution failed"
    )

    import pytest

    with pytest.raises(
        RuntimeError,
        match="SQL QC execution failed",
    ):
        get_qc_summary()


# --------------------------------------------------
# get_repeated_pk_details tests
# --------------------------------------------------

@patch("src.sql_context.engine")
def test_get_repeated_pk_details_returns_records(mock_engine):

    mock_connection = MagicMock()

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    mock_connection.execute.return_value.mappings.return_value.all.return_value = [
        {
            "subject_id": "SUBJ_001",
            "visit": "Week 4",
            "timepoint_hr": 24,
            "record_count": 2,
            "sample_ids": ["SAMPLE_001", "SAMPLE_002"],
        },
        {
            "subject_id": "SUBJ_002",
            "visit": "Week 8",
            "timepoint_hr": 48,
            "record_count": 3,
            "sample_ids": ["SAMPLE_003", "SAMPLE_004", "SAMPLE_005"],
        },
    ]

    result = get_repeated_pk_details()

    assert len(result) == 2

    assert result[0]["subject_id"] == "SUBJ_001"
    assert result[0]["record_count"] == 2

    assert result[1]["subject_id"] == "SUBJ_002"
    assert result[1]["record_count"] == 3

    mock_engine.connect.assert_called_once()
    mock_connection.execute.assert_called_once()


@patch("src.sql_context.engine")
def test_get_repeated_pk_details_returns_empty_list(mock_engine):

    mock_connection = MagicMock()

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    mock_connection.execute.return_value.mappings.return_value.all.return_value = []

    result = get_repeated_pk_details()

    assert result == []


@patch("src.sql_context.engine")
def test_get_repeated_pk_details_propagates_database_errors(
    mock_engine,
):

    mock_connection = MagicMock()

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    mock_connection.execute.side_effect = RuntimeError(
        "Database connection failed"
    )

    import pytest

    with pytest.raises(
        RuntimeError,
        match="Database connection failed",
    ):
        get_repeated_pk_details()


# --------------------------------------------------
# get_live_sql_context tests
# --------------------------------------------------

@patch("src.sql_context.get_repeated_pk_details")
@patch("src.sql_context.get_qc_summary")
def test_get_live_sql_context_combines_results(
    mock_get_qc_summary,
    mock_get_repeated_pk_details,
):

    mock_get_qc_summary.return_value = [
        {
            "check_name": "Missing Assay Results",
            "severity": "ERROR",
            "finding_count": 0,
            "status": "PASS",
        }
    ]

    mock_get_repeated_pk_details.return_value = [
        {
            "subject_id": "SUBJ_001",
            "visit": "Week 4",
            "timepoint_hr": 24,
            "record_count": 2,
            "sample_ids": ["SAMPLE_001", "SAMPLE_002"],
        }
    ]

    result = get_live_sql_context()

    assert "qc_summary" in result
    assert "repeated_pk_details" in result

    assert len(result["qc_summary"]) == 1
    assert len(result["repeated_pk_details"]) == 1

    mock_get_qc_summary.assert_called_once()
    mock_get_repeated_pk_details.assert_called_once()


@patch("src.sql_context.get_repeated_pk_details")
@patch("src.sql_context.get_qc_summary")
def test_get_live_sql_context_handles_empty_results(
    mock_get_qc_summary,
    mock_get_repeated_pk_details,
):

    mock_get_qc_summary.return_value = []
    mock_get_repeated_pk_details.return_value = []

    result = get_live_sql_context()

    assert result == {
        "qc_summary": [],
        "repeated_pk_details": [],
    }
