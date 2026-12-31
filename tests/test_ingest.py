
import pandas as pd
import pytest

from src.ingestion import (
    IngestionError,
    read_input_file,
    validate_columns,
    validate_identifiers,
    load_subject_metadata,
    ingest_all
)


def test_read_valid_csv(tmp_path):

    file = tmp_path / "test.csv"

    pd.DataFrame({
        "subject_id": ["SUB_001"],
        "age": [30]
    }).to_csv(file, index=False)

    df = read_input_file(file)

    assert len(df) == 1
    assert "subject_id" in df.columns


def test_missing_file_raises_error(tmp_path):

    file = tmp_path / "missing.csv"

    with pytest.raises(IngestionError):
        read_input_file(file)


def test_empty_file_raises_error(tmp_path):

    file = tmp_path / "empty.csv"
    file.write_text("")

    with pytest.raises(IngestionError):
        read_input_file(file)


def test_missing_columns_raises_error():

    df = pd.DataFrame({
        "subject_id": ["SUB_001"]
    })

    with pytest.raises(IngestionError):
        validate_columns(
            df,
            {"subject_id", "study_id"},
            "test.csv"
        )


def test_missing_identifier_raises_error():

    df = pd.DataFrame({
        "subject_id": ["SUB_001", None]
    })

    with pytest.raises(IngestionError):
        validate_identifiers(
            df,
            "subject_id",
            "test.csv"
        )


def test_duplicate_identifier_raises_error():

    df = pd.DataFrame({
        "subject_id": ["SUB_001", "SUB_001"]
    })

    with pytest.raises(IngestionError):
        validate_identifiers(
            df,
            "subject_id",
            "test.csv",
            unique=True
        )


def test_identifier_whitespace_is_removed():

    df = pd.DataFrame({
        "subject_id": [" SUB_001 "]
    })

    validate_identifiers(
        df,
        "subject_id",
        "test.csv",
        unique=True
    )

    assert df.loc[0, "subject_id"] == "SUB_001"


def test_load_subject_metadata(tmp_path):

    pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": [30],
        "sex": ["M"]
    }).to_csv(
        tmp_path / "subject_metadata.csv",
        index=False
    )
    studies = pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": ["Test Study"]
    })
    subjects = load_subject_metadata(tmp_path, studies)

    assert len(subjects) == 1
    assert subjects.iloc[0]["subject_id"] == "SUB_001"


def test_ingest_all_missing_input_directory(tmp_path):

    missing_dir = tmp_path / "does_not_exist"

    with pytest.raises(IngestionError):
        ingest_all(input_dir=missing_dir)
