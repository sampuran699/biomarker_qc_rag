from unittest.mock import MagicMock, patch

from sqlalchemy import MetaData, Table, Column, String
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.database_loader import upsert_records
import pandas as pd
import pytest

from src.database_loader import (
    DatabaseLoadError,
    dataframe_to_records,
    validate_input,
)


@pytest.fixture
def valid_data():
    return {
        "studies": pd.DataFrame({
            "study_id": ["STUDY_001"],
            "study_name": ["Phase II Study"],
        }),
        "subjects": pd.DataFrame({
            "subject_id": ["SUB_001"],
            "study_id": ["STUDY_001"],
            "age": [35],
            "sex": ["F"],
        }),
        "assays": {},
    }


# --------------------------------------------------
# dataframe_to_records
# --------------------------------------------------

def test_dataframe_to_records():
    df = pd.DataFrame({
        "sample_id": ["S001", "S002"],
        "value": [10, 20],
    })

    records = dataframe_to_records(df)

    assert records == [
        {"sample_id": "S001", "value": 10},
        {"sample_id": "S002", "value": 20},
    ]


def test_dataframe_to_records_replaces_nan_with_none():
    df = pd.DataFrame({
        "sample_id": ["S001", "S002"],
        "value": [10.0, float("nan")],
    })

    records = dataframe_to_records(df)

    assert records[1]["value"] is None


@pytest.mark.parametrize("df", [None, pd.DataFrame()])
def test_dataframe_to_records_empty_input(df):
    assert dataframe_to_records(df) == []


# --------------------------------------------------
# validate_input: structure
# --------------------------------------------------

def test_validate_input_accepts_valid_data(valid_data):
    assert validate_input(valid_data) is None


def test_validate_input_rejects_non_dictionary():
    with pytest.raises(DatabaseLoadError, match="dictionary"):
        validate_input([])


def test_validate_input_rejects_missing_sections():
    with pytest.raises(DatabaseLoadError, match="Missing input sections"):
        validate_input({"studies": pd.DataFrame()})


def test_validate_input_rejects_invalid_studies_type(valid_data):
    valid_data["studies"] = []

    with pytest.raises(DatabaseLoadError, match="Studies must be a DataFrame"):
        validate_input(valid_data)


def test_validate_input_rejects_invalid_subjects_type(valid_data):
    valid_data["subjects"] = []

    with pytest.raises(DatabaseLoadError, match="Subjects must be a DataFrame"):
        validate_input(valid_data)


def test_validate_input_rejects_invalid_assays_type(valid_data):
    valid_data["assays"] = []

    with pytest.raises(DatabaseLoadError, match="Assays must be a dictionary"):
        validate_input(valid_data)


# --------------------------------------------------
# validate_input: required columns
# --------------------------------------------------

def test_validate_input_rejects_missing_study_columns(valid_data):
    valid_data["studies"] = pd.DataFrame({
        "study_id": ["STUDY_001"],
    })

    with pytest.raises(DatabaseLoadError, match="Missing study columns"):
        validate_input(valid_data)


def test_validate_input_rejects_missing_subject_columns(valid_data):
    valid_data["subjects"] = pd.DataFrame({
        "subject_id": ["SUB_001"],
    })

    with pytest.raises(DatabaseLoadError, match="Missing subject columns"):
        validate_input(valid_data)


# --------------------------------------------------
# validate_input: data integrity
# --------------------------------------------------

def test_validate_input_rejects_missing_study_ids(valid_data):
    valid_data["studies"].loc[0, "study_id"] = None

    with pytest.raises(DatabaseLoadError, match="missing study IDs"):
        validate_input(valid_data)


def test_validate_input_rejects_duplicate_study_ids(valid_data):
    valid_data["studies"] = pd.concat(
        [valid_data["studies"], valid_data["studies"]],
        ignore_index=True,
    )

    with pytest.raises(DatabaseLoadError, match="Duplicate study IDs"):
        validate_input(valid_data)


def test_validate_input_rejects_missing_subject_ids(valid_data):
    valid_data["subjects"].loc[0, "subject_id"] = None

    with pytest.raises(DatabaseLoadError, match="missing subject IDs"):
        validate_input(valid_data)


def test_validate_input_rejects_duplicate_subject_ids(valid_data):
    valid_data["subjects"] = pd.concat(
        [valid_data["subjects"], valid_data["subjects"]],
        ignore_index=True,
    )

    with pytest.raises(DatabaseLoadError, match="Duplicate subject IDs"):
        validate_input(valid_data)


def test_validate_input_rejects_unknown_study_references(valid_data):
    valid_data["subjects"].loc[0, "study_id"] = "UNKNOWN_STUDY"

    with pytest.raises(DatabaseLoadError, match="unknown studies"):
        validate_input(valid_data)

@pytest.fixture
def mock_table():
    metadata = MetaData()

    return Table(
        "test_table",
        metadata,
        Column("sample_id", String, primary_key=True),
        Column("value", String),
    )


def test_upsert_records_does_nothing_for_empty_records(
    mock_table,
):
    connection = MagicMock()

    upsert_records(
        connection,
        mock_table,
        [],
        conflict_columns=["sample_id"],
    )

    connection.execute.assert_not_called()


@patch("src.database_loader.pg_insert")
def test_upsert_records_updates_on_conflict(
    mock_insert,
    mock_table,
):
    connection = MagicMock()
    statement = MagicMock()
    excluded = MagicMock()

    statement.excluded = excluded
    mock_insert.return_value.values.return_value = statement

    statement.on_conflict_do_update.return_value = statement

    records = [
        {"sample_id": "S001", "value": "updated"}
    ]

    upsert_records(
        connection,
        mock_table,
        records,
        conflict_columns=["sample_id"],
        update_columns=["value"],
    )

    mock_insert.assert_called_once_with(mock_table)

    mock_insert.return_value.values.assert_called_once_with(records)

    statement.on_conflict_do_update.assert_called_once()

    connection.execute.assert_called_once_with(statement)


@patch("src.database_loader.pg_insert")
def test_upsert_records_ignores_conflicts(
    mock_insert,
    mock_table,
):
    connection = MagicMock()
    statement = MagicMock()

    mock_insert.return_value.values.return_value = statement
    statement.on_conflict_do_nothing.return_value = statement

    records = [
        {"sample_id": "S001", "value": "original"}
    ]

    upsert_records(
        connection,
        mock_table,
        records,
        conflict_columns=["sample_id"],
    )

    statement.on_conflict_do_nothing.assert_called_once_with(
        index_elements=["sample_id"]
    )

    connection.execute.assert_called_once_with(statement)

@pytest.fixture
def valid_assay_data():
    return {
        "studies": pd.DataFrame({
            "study_id": ["STUDY_001"],
            "study_name": ["Phase II Study"],
        }),
        "subjects": pd.DataFrame({
            "subject_id": ["SUB_001"],
            "study_id": ["STUDY_001"],
            "age": [35],
            "sex": ["F"],
        }),
        "assays": {
            "ADA": {
                "samples": pd.DataFrame({
                    "sample_id": ["S001"],
                    "subject_id": ["SUB_001"],
                    "visit": ["V1"],
                    "date_drawn": ["2026-01-01"],
                    "time_drawn": ["09:00"],
                }),
                "results": pd.DataFrame({
                    "sample_id": ["S001"],
                    "screening": ["Positive"],
                    "confirmatory": ["Positive"],
                    "titer": [100],
                }),
            }
        },
    }


@pytest.fixture
def mocked_database(monkeypatch):
    import src.database_loader as loader

    metadata = MagicMock()
    metadata.tables = {
        name: MagicMock(name=name)
        for name in [
            "studies",
            "subjects",
            "samples",
            "immunogenicity_results",
            "pk_results",
        ]
    }

    monkeypatch.setattr(
        loader.MetaData,
        "reflect",
        lambda self, **kwargs: setattr(self, "tables", metadata.tables),
    )

    connection = MagicMock()

    class MockTransaction:
        def __enter__(self):
            return connection

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    monkeypatch.setattr(
        loader.engine,
        "begin",
        lambda: MockTransaction(),
    )

    upsert_mock = MagicMock()
    monkeypatch.setattr(loader, "upsert_records", upsert_mock)

    return {
        "loader": loader,
        "metadata": metadata,
        "connection": connection,
        "upsert": upsert_mock,
    }


def test_load_data_loads_studies_subjects_and_ada(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]
    upsert = mocked_database["upsert"]

    loader.load_data(valid_assay_data)

    assert upsert.call_count == 4

    calls = upsert.call_args_list

    assert calls[0].args[2] == [
        {"study_id": "STUDY_001", "study_name": "Phase II Study"}
    ]

    assert calls[1].args[2] == [
        {
            "subject_id": "SUB_001",
            "study_id": "STUDY_001",
            "age": 35,
            "sex": "F",
        }
    ]

    sample_records = calls[2].args[2]

    assert sample_records[0]["sample_id"] == "S001"
    assert sample_records[0]["assay_type"] == "ADA"

    immuno_records = calls[3].args[2]

    assert immuno_records == [
        {
            "sample_id": "S001",
            "screening": "Positive",
            "confirmatory": "Positive",
            "titer": 100,
        }
    ]


def test_load_data_rejects_missing_database_tables(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    mocked_database["metadata"].tables = {
        "studies": MagicMock(),
    }

    with pytest.raises(DatabaseLoadError, match="Missing database tables"):
        loader.load_data(valid_assay_data)


def test_load_data_rejects_unsupported_assay(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"]["INVALID"] = {
        "samples": pd.DataFrame(),
        "results": pd.DataFrame(),
    }

    with pytest.raises(DatabaseLoadError, match="Unsupported assay type"):
        loader.load_data(valid_assay_data)


def test_load_data_rejects_invalid_assay_structure(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"]["ADA"] = []

    with pytest.raises(DatabaseLoadError, match="Invalid assay structure"):
        loader.load_data(valid_assay_data)


def test_load_data_rejects_missing_assay_data(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"]["ADA"] = {
        "samples": pd.DataFrame(),
    }

    with pytest.raises(DatabaseLoadError, match="Missing samples or results"):
        loader.load_data(valid_assay_data)


def test_load_data_rejects_invalid_samples_type(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"]["ADA"]["samples"] = []

    with pytest.raises(DatabaseLoadError, match="Samples for ADA must be a DataFrame"):
        loader.load_data(valid_assay_data)


def test_load_data_rejects_missing_immunogenicity_columns(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"]["ADA"]["results"] = pd.DataFrame({
        "sample_id": ["S001"],
    })

    with pytest.raises(DatabaseLoadError, match="Missing immunogenicity columns"):
        loader.load_data(valid_assay_data)


def test_load_data_supports_tab_assay(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]
    upsert = mocked_database["upsert"]

    valid_assay_data["assays"] = {
        "TAB": {
            "samples": pd.DataFrame({
                "sample_id": ["S002"],
                "subject_id": ["SUB_001"],
                "visit": ["V1"],
                "date_drawn": ["2026-01-01"],
                "time_drawn": ["09:00"],
            }),
            "results": pd.DataFrame({
                "sample_id": ["S002"],
                "screening": ["Negative"],
                "confirmatory": ["Negative"],
                "titer": [0],
                "comments": ["No response"],
            }),
        }
    }

    loader.load_data(valid_assay_data)

    assert upsert.call_count == 4

    immuno_records = upsert.call_args_list[3].args[2]

    assert immuno_records == [{
        "sample_id": "S002",
        "screening": "Negative",
        "confirmatory": "Negative",
        "titer": 0,
        "comments": "No response",
    }]


def test_load_data_requires_nab_inhibition_percent(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"] = {
        "NAB": {
            "samples": pd.DataFrame({
                "sample_id": ["S003"],
            }),
            "results": pd.DataFrame({
                "sample_id": ["S003"],
                "screening": ["Positive"],
                "confirmatory": ["Positive"],
                "titer": [100],
            }),
        }
    }

    with pytest.raises(DatabaseLoadError, match="Missing immunogenicity columns"):
        loader.load_data(valid_assay_data)


def test_load_data_supports_nab_assay(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]
    upsert = mocked_database["upsert"]

    valid_assay_data["assays"] = {
        "NAB": {
            "samples": pd.DataFrame({
                "sample_id": ["S003"],
            }),
            "results": pd.DataFrame({
                "sample_id": ["S003"],
                "screening": ["Positive"],
                "confirmatory": ["Positive"],
                "titer": [100],
                "inhibition_percent": [85.5],
            }),
        }
    }

    loader.load_data(valid_assay_data)

    immuno_records = upsert.call_args_list[3].args[2]

    assert immuno_records == [{
        "sample_id": "S003",
        "screening": "Positive",
        "confirmatory": "Positive",
        "titer": 100,
        "inhibition_percent": 85.5,
    }]


def test_load_data_supports_pk_assay(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]
    upsert = mocked_database["upsert"]

    valid_assay_data["assays"] = {
        "PK": {
            "samples": pd.DataFrame({
                "sample_id": ["S004"],
            }),
            "results": pd.DataFrame({
                "sample_id": ["S004"],
                "timepoint_hr": [24],
                "concentration": [12.5],
                "blq_flag": ["N"],
            }),
        }
    }

    loader.load_data(valid_assay_data)

    assert upsert.call_count == 4

    pk_records = upsert.call_args_list[3].args[2]

    assert pk_records == [{
        "sample_id": "S004",
        "timepoint_hr": 24,
        "concentration": 12.5,
        "blq_flag": "N",
    }]

    assert upsert.call_args_list[3].kwargs["conflict_columns"] == [
        "sample_id",
        "timepoint_hr",
    ]


def test_load_data_renames_pk_concentration_column(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]
    upsert = mocked_database["upsert"]

    valid_assay_data["assays"] = {
        "PK": {
            "samples": pd.DataFrame({
                "sample_id": ["S004"],
            }),
            "results": pd.DataFrame({
                "sample_id": ["S004"],
                "timepoint_hr": [24],
                "concentration_ng_ml": [12.5],
                "blq_flag": ["N"],
            }),
        }
    }

    loader.load_data(valid_assay_data)

    pk_records = upsert.call_args_list[3].args[2]

    assert pk_records[0]["concentration"] == 12.5
    assert "concentration_ng_ml" not in pk_records[0]


def test_load_data_rejects_missing_pk_columns(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"] = {
        "PK": {
            "samples": pd.DataFrame({
                "sample_id": ["S004"],
            }),
            "results": pd.DataFrame({
                "sample_id": ["S004"],
                "timepoint_hr": [24],
            }),
        }
    }

    with pytest.raises(DatabaseLoadError, match="Missing PK columns"):
        loader.load_data(valid_assay_data)


def test_load_data_does_not_modify_original_sample_dataframe(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    original_samples = valid_assay_data["assays"]["ADA"]["samples"].copy()

    loader.load_data(valid_assay_data)

    pd.testing.assert_frame_equal(
        valid_assay_data["assays"]["ADA"]["samples"],
        original_samples,
    )



def test_load_data_rejects_invalid_assay_before_transaction(
    valid_assay_data,
    mocked_database,
    monkeypatch,
):
    loader = mocked_database["loader"]

    transaction_started = False

    def track_transaction():
        nonlocal transaction_started
        transaction_started = True
        raise AssertionError("Transaction should not start")

    monkeypatch.setattr(
        loader.engine,
        "begin",
        track_transaction,
    )

    valid_assay_data["assays"]["ADA"]["results"] = pd.DataFrame({
        "sample_id": ["S001"],
    })

    with pytest.raises(
        DatabaseLoadError,
        match="Missing immunogenicity columns",
    ):
        loader.load_data(valid_assay_data)

    assert transaction_started is False


def test_load_data_commits_successful_transaction(
    valid_assay_data,
    mocked_database,
    monkeypatch,
):
    loader = mocked_database["loader"]

    transaction_events = []

    class MockTransaction:
        def __enter__(self):
            return mocked_database["connection"]

        def __exit__(self, exc_type, exc_value, traceback):
            if exc_type is not None:
                transaction_events.append("rollback")
            else:
                transaction_events.append("commit")

            return False

    monkeypatch.setattr(
        loader.engine,
        "begin",
        lambda: MockTransaction(),
    )

    loader.load_data(valid_assay_data)

    assert transaction_events == ["commit"]


def test_load_data_propagates_database_errors(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    mocked_database["upsert"].side_effect = RuntimeError(
        "Database connection failed"
    )

    with pytest.raises(RuntimeError, match="Database connection failed"):
        loader.load_data(valid_assay_data)


def test_load_data_rejects_non_dataframe_results(
    valid_assay_data,
    mocked_database,
):
    loader = mocked_database["loader"]

    valid_assay_data["assays"]["ADA"]["results"] = []

    with pytest.raises(
        DatabaseLoadError,
        match="Results for ADA must be a DataFrame",
    ):
        loader.load_data(valid_assay_data)
