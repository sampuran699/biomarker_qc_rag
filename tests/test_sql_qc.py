
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.sql_qc import (
    SQLQCError,
    load_sql_query,
    run_sql_qc,
)


# --------------------------------------------------
# Fixtures
# --------------------------------------------------

@pytest.fixture
def valid_qc_rows():
    return [
        {
            "check_name": "Duplicate sample IDs",
            "severity": "ERROR",
            "finding_count": 0,
            "status": "PASSED",
        },
        {
            "check_name": "Invalid PK values",
            "severity": "ERROR",
            "finding_count": 2,
            "status": "FAILED",
        },
        {
            "check_name": "Missing metadata",
            "severity": "WARNING",
            "finding_count": 3,
            "status": "WARNING",
        },
        {
            "check_name": "Repeated PK combinations",
            "severity": "WARNING",
            "finding_count": 0,
            "status": "PASSED",
        },
    ]


@pytest.fixture
def mock_connection():
    connection = MagicMock()
    return connection


# --------------------------------------------------
# load_sql_query tests
# --------------------------------------------------

def test_load_sql_query_reads_file(tmp_path, monkeypatch):

    sql_directory = tmp_path / "sql"
    sql_directory.mkdir()

    sql_file = sql_directory / "05_consolidated_qc_report.sql"

    expected_query = "SELECT * FROM qc_report;"

    sql_file.write_text(
        expected_query,
        encoding="utf-8",
    )

    fake_file = (
        tmp_path
        / "src"
        / "sql_qc.py"
    )

    fake_file.parent.mkdir()

    monkeypatch.setattr(
        "src.sql_qc.__file__",
        str(fake_file),
    )

    query = load_sql_query()

    assert query == expected_query


def test_load_sql_query_raises_when_file_missing(
    tmp_path,
    monkeypatch,
):

    fake_file = tmp_path / "src" / "sql_qc.py"

    fake_file.parent.mkdir()

    monkeypatch.setattr(
        "src.sql_qc.__file__",
        str(fake_file),
    )

    with pytest.raises(
        FileNotFoundError,
        match="SQL QC file not found",
    ):
        load_sql_query()


# --------------------------------------------------
# run_sql_qc tests
# --------------------------------------------------

@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_success(
    mock_engine,
    mock_load_query,
    valid_qc_rows,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = valid_qc_rows

    mock_connection = MagicMock()
    mock_connection.execute.return_value = mock_result

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    result = run_sql_qc()

    assert result["passed"] is False

    assert len(result["summary"]) == 4
    assert len(result["errors"]) == 1
    assert len(result["warnings"]) == 1

    assert result["errors"].iloc[0]["check_name"] == (
        "Invalid PK values"
    )

    assert result["warnings"].iloc[0]["check_name"] == (
        "Missing metadata"
    )

    mock_load_query.assert_called_once()
    mock_engine.connect.assert_called_once()


@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_passes_without_error_findings(
    mock_engine,
    mock_load_query,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    rows = [
        {
            "check_name": "Duplicate sample IDs",
            "severity": "ERROR",
            "finding_count": 0,
            "status": "PASSED",
        },
        {
            "check_name": "Missing metadata",
            "severity": "WARNING",
            "finding_count": 2,
            "status": "WARNING",
        },
    ]

    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = rows

    mock_connection = MagicMock()
    mock_connection.execute.return_value = mock_result

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    result = run_sql_qc()

    assert result["passed"] is True
    assert result["errors"].empty
    assert len(result["warnings"]) == 1


@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_returns_empty_warning_dataframe(
    mock_engine,
    mock_load_query,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    rows = [
        {
            "check_name": "Duplicate sample IDs",
            "severity": "ERROR",
            "finding_count": 0,
            "status": "PASSED",
        },
        {
            "check_name": "Missing metadata",
            "severity": "WARNING",
            "finding_count": 0,
            "status": "PASSED",
        },
    ]

    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = rows

    mock_connection = MagicMock()
    mock_connection.execute.return_value = mock_result

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    result = run_sql_qc()

    assert result["passed"] is True
    assert result["errors"].empty
    assert result["warnings"].empty


@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_raises_when_no_results(
    mock_engine,
    mock_load_query,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = []

    mock_connection = MagicMock()
    mock_connection.execute.return_value = mock_result

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    with pytest.raises(
        SQLQCError,
        match="SQL QC report returned no results",
    ):
        run_sql_qc()


@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_wraps_database_errors(
    mock_engine,
    mock_load_query,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    mock_connection = MagicMock()

    mock_connection.execute.side_effect = RuntimeError(
        "Database connection failed"
    )

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    with pytest.raises(
        SQLQCError,
        match="Failed to execute SQL QC checks",
    ) as error:
        run_sql_qc()

    assert isinstance(error.value.__cause__, RuntimeError)
    assert str(error.value.__cause__) == "Database connection failed"


@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_raises_when_required_columns_missing(
    mock_engine,
    mock_load_query,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    rows = [
        {
            "check_name": "Duplicate sample IDs",
            "severity": "ERROR",
            "finding_count": 0,
        }
    ]

    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = rows

    mock_connection = MagicMock()
    mock_connection.execute.return_value = mock_result

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    with pytest.raises(
        SQLQCError,
        match="Missing columns in SQL QC report",
    ):
        run_sql_qc()


@patch("src.sql_qc.load_sql_query")
@patch("src.sql_qc.engine")
def test_run_sql_qc_counts_only_positive_findings(
    mock_engine,
    mock_load_query,
):

    mock_load_query.return_value = "SELECT * FROM qc_report;"

    rows = [
        {
            "check_name": "Invalid PK values",
            "severity": "ERROR",
            "finding_count": 0,
            "status": "PASSED",
        },
        {
            "check_name": "Missing metadata",
            "severity": "WARNING",
            "finding_count": 0,
            "status": "PASSED",
        },
    ]

    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = rows

    mock_connection = MagicMock()
    mock_connection.execute.return_value = mock_result

    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    result = run_sql_qc()

    assert result["passed"] is True
    assert result["errors"].empty
    assert result["warnings"].empty
