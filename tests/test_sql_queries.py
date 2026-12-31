
import pandas as pd
import pytest

from unittest.mock import MagicMock, patch

from src import sql_queries


def test_execute_query_returns_dictionaries():
    """Query results should be returned as a list of dictionaries."""

    mock_engine = MagicMock()
    connection = mock_engine.connect.return_value.__enter__.return_value

    connection.execute.return_value.mappings.return_value.all.return_value = [
        {"sample_id": "SMP_001", "assay_type": "ADA"},
        {"sample_id": "SMP_002", "assay_type": "NAB"}
    ]

    with patch("src.sql_queries.engine", mock_engine):
        results = sql_queries.execute_query(
            "SELECT * FROM samples",
            {"assay_type": "ADA"}
        )

    assert isinstance(results, list)
    assert len(results) == 2
    assert results[0]["sample_id"] == "SMP_001"

    params = connection.execute.call_args.args[1]
    assert params == {"assay_type": "ADA"}


def test_execute_query_empty_results():
    """An empty query result should return an empty list."""

    mock_engine = MagicMock()
    connection = mock_engine.connect.return_value.__enter__.return_value

    connection.execute.return_value.mappings.return_value.all.return_value = []

    with patch("src.sql_queries.engine", mock_engine):
        results = sql_queries.execute_query("SELECT * FROM samples")

    assert results == []


def test_get_qc_summary():
    """QC summary should use the existing SQL QC implementation."""

    expected = [
        {
            "check_name": "Invalid PK Values",
            "severity": "ERROR",
            "finding_count": 0,
            "status": "PASSED"
        }
    ]

    mock_qc = {
        "summary": pd.DataFrame(expected)
    }

    with patch(
        "src.sql_qc.run_sql_qc",
        return_value=mock_qc
    ) as mock_run:

        results = sql_queries.get_qc_summary()

    assert results == expected
    mock_run.assert_called_once()


@pytest.mark.parametrize(
    "function_name, expected_sql_parts",
    [
        (
            "get_repeated_pk_details",
            ["GROUP BY", "HAVING COUNT(*) > 1"]
        ),
        (
            "get_invalid_pk_records",
            ["timepoint_hr < 0", "concentration < 0"]
        ),
        (
            "get_missing_assay_results",
            ["LEFT JOIN", "immunogenicity_results", "pk_results"]
        ),
        (
            "get_immunogenicity_summary",
            ["screening_positive", "confirmatory_positive", "GROUP BY"]
        )
    ]
)
def test_investigation_queries_execute_expected_sql(
    function_name,
    expected_sql_parts
):
    """Investigation functions should execute their intended SQL."""

    with patch(
        "src.sql_queries.execute_query",
        return_value=[]
    ) as mock_execute:

        result = getattr(sql_queries, function_name)()

    assert result == []
    mock_execute.assert_called_once()

    query = mock_execute.call_args.args[0]

    for expected_part in expected_sql_parts:
        assert expected_part in query


@pytest.mark.parametrize("limit", [1, 10, 50, 100])
def test_pipeline_history_accepts_valid_limits(limit):
    """Valid pipeline history limits should be accepted."""

    with patch(
        "src.sql_queries.execute_query",
        return_value=[]
    ) as mock_execute:

        result = sql_queries.get_pipeline_history(limit=limit)

    assert result == []

    params = mock_execute.call_args.args[1]
    assert params["limit"] == limit


@pytest.mark.parametrize(
    "limit",
    [0, -1, 101, 1.5, "10", None, True, False]
)
def test_pipeline_history_rejects_invalid_limits(limit):
    """Invalid limits, including booleans, should be rejected."""

    with pytest.raises(ValueError, match="Limit must be an integer"):

        sql_queries.get_pipeline_history(limit=limit)


def test_query_registry_contains_expected_queries():
    """Only the six intended investigation queries should be registered."""

    expected_queries = {
        "qc_summary",
        "repeated_pk",
        "invalid_pk",
        "missing_assay_results",
        "immunogenicity_summary",
        "pipeline_history"
    }

    assert set(sql_queries.QUERY_REGISTRY) == expected_queries


def test_query_registry_functions_are_callable():
    """Every registered query should point to a callable function."""

    for function in sql_queries.QUERY_REGISTRY.values():
        assert callable(function)


def test_run_investigation_query_dispatches_correctly():
    """The registry should dispatch to the selected function."""

    mock_function = MagicMock(
        return_value=[{"result_id": 101}]
    )

    with patch.dict(
        sql_queries.QUERY_REGISTRY,
        {"invalid_pk": mock_function}
    ):
        results = sql_queries.run_investigation_query("invalid_pk")

    assert results == [{"result_id": 101}]
    mock_function.assert_called_once()


def test_run_investigation_query_passes_arguments():
    """Arguments should be forwarded to the registered function."""

    mock_function = MagicMock(return_value=[])

    with patch.dict(
        sql_queries.QUERY_REGISTRY,
        {"pipeline_history": mock_function}
    ):
        sql_queries.run_investigation_query(
            "pipeline_history",
            limit=5
        )

    mock_function.assert_called_once_with(limit=5)


def test_run_investigation_query_rejects_unknown_query():
    """Unknown query names should be rejected."""

    with pytest.raises(ValueError, match="Unknown investigation query"):

        sql_queries.run_investigation_query("arbitrary_sql")


def test_run_investigation_query_does_not_accept_arbitrary_sql():
    """Raw SQL should not be accepted as a registered query."""

    with pytest.raises(ValueError, match="Unknown investigation query"):

        sql_queries.run_investigation_query(
            "SELECT * FROM subjects"
        )
