
from pathlib import Path

import pandas as pd
import pytest

from src.ingestion import (
    IngestionError,
    read_input_file,
    validate_columns,
    validate_identifiers,
    find_results_file,
    load_study_metadata,
    load_subject_metadata,
    load_assay_data,
    ingest_all,
)


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def create_study_metadata(input_dir):
    pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": ["Test Study"],
    }).to_csv(input_dir / "study_metadata.csv", index=False)


def create_subject_metadata(input_dir):
    pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": [30],
        "sex": ["M"],
    }).to_csv(input_dir / "subject_metadata.csv", index=False)


def create_assay_files(input_dir, assay_type="ADA"):
    assay_dir = input_dir / assay_type

    metadata_dir = assay_dir / "metadata"
    results_dir = assay_dir / "results"

    metadata_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame({
        "sample_id": ["SAMPLE_001"],
        "subject_id": ["SUB_001"],
        "visit": ["Week 4"],
        "date_drawn": ["2026-01-01"],
        "time_drawn": ["09:00"],
    }).to_csv(
        metadata_dir / "sample_metadata.csv",
        index=False,
    )

    if assay_type == "PK":
        results = pd.DataFrame({
            "sample_id": ["SAMPLE_001"],
            "timepoint_hr": [24],
            "concentration_ng_ml": [10.5],
            "blq_flag": ["N"],
        })
    elif assay_type == "NAB":
        results = pd.DataFrame({
            "sample_id": ["SAMPLE_001"],
            "screening": ["Positive"],
            "confirmatory": ["Positive"],
            "titer": [100],
            "inhibition_percent": [80],
        })
    else:
        results = pd.DataFrame({
            "sample_id": ["SAMPLE_001"],
            "screening": ["Positive"],
            "confirmatory": ["Positive"],
            "titer": [100],
        })

    results.to_csv(
        results_dir / f"{assay_type}_results.csv",
        index=False,
    )


@pytest.fixture
def valid_input_dir(tmp_path):
    create_study_metadata(tmp_path)
    create_subject_metadata(tmp_path)
    create_assay_files(tmp_path, "ADA")

    return tmp_path


@pytest.fixture
def valid_subjects():
    return pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": [30],
        "sex": ["M"],
    })


# --------------------------------------------------
# read_input_file tests
# --------------------------------------------------

def test_read_valid_csv(tmp_path):
    file = tmp_path / "test.csv"

    pd.DataFrame({
        "subject_id": ["SUB_001"],
        "age": [30],
    }).to_csv(file, index=False)

    df = read_input_file(file)

    assert len(df) == 1
    assert "subject_id" in df.columns


def test_read_input_file_strips_column_whitespace(tmp_path):
    file = tmp_path / "test.csv"

    file.write_text(" subject_id , age \nSUB_001,30\n")

    df = read_input_file(file)

    assert list(df.columns) == ["subject_id", "age"]


def test_missing_file_raises_error(tmp_path):
    file = tmp_path / "missing.csv"

    with pytest.raises(IngestionError, match="File not found"):
        read_input_file(file)


def test_empty_file_raises_error(tmp_path):
    file = tmp_path / "empty.csv"
    file.write_text("")

    with pytest.raises(IngestionError, match="File is empty"):
        read_input_file(file)


def test_file_without_data_rows_raises_error(tmp_path):
    file = tmp_path / "no_rows.csv"
    file.write_text("subject_id,age\n")

    with pytest.raises(IngestionError, match="no data rows"):
        read_input_file(file)


def test_parser_error_is_wrapped_as_ingestion_error(
    tmp_path,
    monkeypatch,
):
    file = tmp_path / "invalid.csv"

    def raise_parser_error(*args, **kwargs):
        raise pd.errors.ParserError("Malformed CSV")

    monkeypatch.setattr(pd, "read_csv", raise_parser_error)

    with pytest.raises(IngestionError, match="Could not parse CSV"):
        read_input_file(file)


# --------------------------------------------------
# validate_columns tests
# --------------------------------------------------

def test_validate_columns_success():
    df = pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
    })

    validate_columns(
        df,
        {"subject_id", "study_id"},
        "test.csv",
    )


def test_missing_columns_raises_error():
    df = pd.DataFrame({
        "subject_id": ["SUB_001"],
    })

    with pytest.raises(IngestionError, match="missing columns"):
        validate_columns(
            df,
            {"subject_id", "study_id"},
            "test.csv",
        )


# --------------------------------------------------
# validate_identifiers tests
# --------------------------------------------------

def test_missing_identifier_raises_error():
    df = pd.DataFrame({
        "subject_id": ["SUB_001", None],
    })

    with pytest.raises(IngestionError, match="Missing values"):
        validate_identifiers(
            df,
            "subject_id",
            "test.csv",
        )


def test_blank_identifier_raises_error():
    df = pd.DataFrame({
        "subject_id": ["SUB_001", "   "],
    })

    with pytest.raises(IngestionError, match="Blank identifiers"):
        validate_identifiers(
            df,
            "subject_id",
            "test.csv",
        )


def test_duplicate_identifier_raises_error():
    df = pd.DataFrame({
        "subject_id": ["SUB_001", "SUB_001"],
    })

    with pytest.raises(IngestionError, match="Duplicate values"):
        validate_identifiers(
            df,
            "subject_id",
            "test.csv",
            unique=True,
        )


def test_identifier_whitespace_is_removed():
    df = pd.DataFrame({
        "subject_id": [" SUB_001 "],
    })

    validate_identifiers(
        df,
        "subject_id",
        "test.csv",
        unique=True,
    )

    assert df.loc[0, "subject_id"] == "SUB_001"


# --------------------------------------------------
# find_results_file tests
# --------------------------------------------------

def test_find_results_file_success(tmp_path):
    results_dir = tmp_path / "results"
    results_dir.mkdir()

    expected_file = results_dir / "ADA_results.csv"
    expected_file.write_text("sample_id,titer\nSAMPLE_001,100\n")

    result = find_results_file(results_dir, "ADA")

    assert result == expected_file


def test_find_results_file_is_case_insensitive(tmp_path):
    results_dir = tmp_path / "results"
    results_dir.mkdir()

    expected_file = results_dir / "ada_RESULTS.CSV"
    expected_file.write_text("sample_id,titer\nSAMPLE_001,100\n")

    result = find_results_file(results_dir, "ADA")

    assert result == expected_file


def test_find_results_file_missing_raises_error(tmp_path):
    results_dir = tmp_path / "results"
    results_dir.mkdir()

    with pytest.raises(IngestionError, match="not found"):
        find_results_file(results_dir, "ADA")


def test_find_results_file_multiple_matches_raises_error(tmp_path):
    results_dir = tmp_path / "results"
    results_dir.mkdir()

    (results_dir / "ADA_results.csv").write_text("sample_id\nS1\n")
    (results_dir / "ada_RESULTS.CSV").write_text("sample_id\nS2\n")

    with pytest.raises(IngestionError, match="Multiple matching"):
        find_results_file(results_dir, "ADA")


# --------------------------------------------------
# load_study_metadata tests
# --------------------------------------------------

def test_load_study_metadata_success(tmp_path):
    create_study_metadata(tmp_path)

    studies = load_study_metadata(tmp_path)

    assert len(studies) == 1
    assert studies.iloc[0]["study_id"] == "STUDY_001"


def test_load_study_metadata_missing_columns(tmp_path):
    pd.DataFrame({
        "study_id": ["STUDY_001"],
    }).to_csv(tmp_path / "study_metadata.csv", index=False)

    with pytest.raises(IngestionError, match="missing columns"):
        load_study_metadata(tmp_path)


def test_load_study_metadata_duplicate_ids(tmp_path):
    pd.DataFrame({
        "study_id": ["STUDY_001", "STUDY_001"],
        "study_name": ["Study A", "Study B"],
    }).to_csv(tmp_path / "study_metadata.csv", index=False)

    with pytest.raises(IngestionError, match="Duplicate values"):
        load_study_metadata(tmp_path)


def test_load_study_metadata_missing_name(tmp_path):
    pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": [None],
    }).to_csv(tmp_path / "study_metadata.csv", index=False)

    with pytest.raises(IngestionError, match="Missing study names"):
        load_study_metadata(tmp_path)


def test_load_study_metadata_blank_name(tmp_path):
    pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": ["   "],
    }).to_csv(tmp_path / "study_metadata.csv", index=False)

    with pytest.raises(IngestionError, match="Blank study names"):
        load_study_metadata(tmp_path)


# --------------------------------------------------
# load_subject_metadata tests
# --------------------------------------------------

def test_load_subject_metadata_success(tmp_path):
    create_subject_metadata(tmp_path)

    studies = pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": ["Test Study"],
    })

    subjects = load_subject_metadata(tmp_path, studies)

    assert len(subjects) == 1
    assert subjects.iloc[0]["subject_id"] == "SUB_001"


def test_load_subject_metadata_unknown_study(tmp_path):
    pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["UNKNOWN_STUDY"],
        "age": [30],
        "sex": ["M"],
    }).to_csv(tmp_path / "subject_metadata.csv", index=False)

    studies = pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": ["Test Study"],
    })

    with pytest.raises(IngestionError, match="unknown study IDs"):
        load_subject_metadata(tmp_path, studies)


# --------------------------------------------------
# load_assay_data tests
# --------------------------------------------------

def test_load_assay_data_success(tmp_path, valid_subjects):
    create_assay_files(tmp_path, "ADA")

    result = load_assay_data("ADA", tmp_path, valid_subjects)

    assert "samples" in result
    assert "results" in result
    assert len(result["samples"]) == 1
    assert len(result["results"]) == 1


def test_load_assay_data_is_case_insensitive(tmp_path, valid_subjects):
    create_assay_files(tmp_path, "ADA")

    result = load_assay_data("ada", tmp_path, valid_subjects)

    assert len(result["samples"]) == 1


def test_load_assay_data_unsupported_assay(tmp_path, valid_subjects):
    with pytest.raises(IngestionError, match="Unsupported assay"):
        load_assay_data("XYZ", tmp_path, valid_subjects)


def test_load_assay_data_missing_metadata_directory(
    tmp_path,
    valid_subjects,
):
    assay_dir = tmp_path / "ADA"
    (assay_dir / "results").mkdir(parents=True)

    with pytest.raises(IngestionError, match="Metadata directory"):
        load_assay_data("ADA", tmp_path, valid_subjects)


def test_load_assay_data_missing_results_directory(
    tmp_path,
    valid_subjects,
):
    metadata_dir = tmp_path / "ADA" / "metadata"
    metadata_dir.mkdir(parents=True)

    with pytest.raises(IngestionError, match="Results directory"):
        load_assay_data("ADA", tmp_path, valid_subjects)


def test_load_assay_data_unknown_subject(tmp_path, valid_subjects):
    create_assay_files(tmp_path, "ADA")

    metadata_file = (
        tmp_path / "ADA" / "metadata" / "sample_metadata.csv"
    )

    df = pd.read_csv(metadata_file)
    df.loc[0, "subject_id"] = "UNKNOWN_SUBJECT"
    df.to_csv(metadata_file, index=False)

    with pytest.raises(IngestionError, match="unknown subject IDs"):
        load_assay_data("ADA", tmp_path, valid_subjects)


def test_load_assay_data_unknown_sample_in_results(
    tmp_path,
    valid_subjects,
):
    create_assay_files(tmp_path, "ADA")

    results_file = tmp_path / "ADA" / "results" / "ADA_results.csv"

    df = pd.read_csv(results_file)
    df.loc[0, "sample_id"] = "UNKNOWN_SAMPLE"
    df.to_csv(results_file, index=False)

    with pytest.raises(IngestionError, match="not present in sample metadata"):
        load_assay_data("ADA", tmp_path, valid_subjects)


def test_load_assay_data_missing_result_columns(
    tmp_path,
    valid_subjects,
):
    create_assay_files(tmp_path, "ADA")

    results_file = tmp_path / "ADA" / "results" / "ADA_results.csv"

    pd.DataFrame({
        "sample_id": ["SAMPLE_001"],
        "titer": [100],
    }).to_csv(results_file, index=False)

    with pytest.raises(IngestionError, match="missing columns"):
        load_assay_data("ADA", tmp_path, valid_subjects)


def test_load_assay_data_pk_success(tmp_path, valid_subjects):
    create_assay_files(tmp_path, "PK")

    result = load_assay_data("PK", tmp_path, valid_subjects)

    assert len(result["samples"]) == 1
    assert "timepoint_hr" in result["results"].columns
    assert "concentration_ng_ml" in result["results"].columns


def test_load_assay_data_nab_success(tmp_path, valid_subjects):
    create_assay_files(tmp_path, "NAB")

    result = load_assay_data("NAB", tmp_path, valid_subjects)

    assert len(result["results"]) == 1
    assert "inhibition_percent" in result["results"].columns


# --------------------------------------------------
# ingest_all tests
# --------------------------------------------------

def test_ingest_all_missing_input_directory(tmp_path):
    missing_dir = tmp_path / "does_not_exist"

    with pytest.raises(IngestionError, match="Input directory"):
        ingest_all(input_dir=missing_dir)


def test_ingest_all_success(valid_input_dir):
    result = ingest_all(
        input_dir=valid_input_dir,
        assay_types=["ADA"],
    )

    assert len(result["studies"]) == 1
    assert len(result["subjects"]) == 1

    assert "ADA" in result["assays"]
    assert len(result["assays"]["ADA"]["samples"]) == 1
    assert len(result["assays"]["ADA"]["results"]) == 1


def test_ingest_all_defaults_to_all_supported_assays(tmp_path):
    create_study_metadata(tmp_path)
    create_subject_metadata(tmp_path)

    for assay in ["ADA", "TAB", "NAB", "PK"]:
        create_assay_files(tmp_path, assay)

    result = ingest_all(input_dir=tmp_path)

    assert set(result["assays"]) == {"ADA", "TAB", "NAB", "PK"}


def test_ingest_all_normalises_assay_names(valid_input_dir):
    result = ingest_all(
        input_dir=valid_input_dir,
        assay_types=[" ada "],
    )

    assert "ADA" in result["assays"]


def test_ingest_all_duplicate_assays_raises_error(valid_input_dir):
    with pytest.raises(IngestionError, match="Duplicate assay types"):
        ingest_all(
            input_dir=valid_input_dir,
            assay_types=["ADA", "ada"],
        )


def test_ingest_all_unsupported_assay_raises_error(valid_input_dir):
    with pytest.raises(IngestionError, match="Unsupported assay types"):
        ingest_all(
            input_dir=valid_input_dir,
            assay_types=["XYZ"],
        )
