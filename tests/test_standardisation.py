
import pandas as pd
import pytest

from src.standardisation import (
    StandardisationError,
    standardise_subjects,
    standardise_samples,
    standardise_immunogenicity_results,
    standardise_pk_results,
    standardise_data
)


def test_subject_standardisation():

    subjects = pd.DataFrame({
        "subject_id": [" SUB_001 "],
        "study_id": [" STUDY_001 "],
        "age": ["30"],
        "sex": ["m"]
    })

    result = standardise_subjects(subjects)

    assert result.loc[0, "subject_id"] == "SUB_001"
    assert result.loc[0, "study_id"] == "STUDY_001"
    assert result.loc[0, "age"] == 30
    assert result.loc[0, "sex"] == "M"


def test_invalid_age_raises_error():

    subjects = pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": ["thirty"],
        "sex": ["M"]
    })

    with pytest.raises(StandardisationError):
        standardise_subjects(subjects)


def test_sample_date_standardisation():

    samples = pd.DataFrame({
        "sample_id": ["S1"],
        "subject_id": ["SUB_001"],
        "visit": [" Baseline "],
        "date_drawn": ["2026-01-15"],
        "time_drawn": ["09:30"]
    })

    result = standardise_samples(samples)

    assert result.loc[0, "visit"] == "Baseline"
    assert result.loc[0, "date_drawn"] == pd.Timestamp("2026-01-15")
    assert result.loc[0, "time_drawn"] == "09:30:00"


def test_invalid_date_raises_error():

    samples = pd.DataFrame({
        "sample_id": ["S1"],
        "subject_id": ["SUB_001"],
        "visit": ["Baseline"],
        "date_drawn": ["not-a-date"],
        "time_drawn": ["09:30"]
    })

    with pytest.raises(StandardisationError):
        standardise_samples(samples)


def test_invalid_time_raises_error():

    samples = pd.DataFrame({
        "sample_id": ["S1"],
        "subject_id": ["SUB_001"],
        "visit": ["Baseline"],
        "date_drawn": ["2026-01-15"],
        "time_drawn": ["25:90"]
    })

    with pytest.raises(StandardisationError):
        standardise_samples(samples)


def test_ada_result_standardisation():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": [" positive "],
        "confirmatory": [" negative "],
        "titer": ["40"]
    })

    result = standardise_immunogenicity_results(results, "ADA")

    assert result.loc[0, "screening"] == "Positive"
    assert result.loc[0, "confirmatory"] == "Negative"
    assert result.loc[0, "titer"] == 40


def test_invalid_numeric_titer_raises_error():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Positive"],
        "confirmatory": ["Positive"],
        "titer": ["invalid"]
    })

    with pytest.raises(StandardisationError):
        standardise_immunogenicity_results(results, "ADA")


def test_nab_inhibition_conversion():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Negative"],
        "confirmatory": [None],
        "titer": [None],
        "inhibition_percent": ["45.5"]
    })

    result = standardise_immunogenicity_results(results, "NAB")

    assert result.loc[0, "inhibition_percent"] == 45.5


def test_pk_standardisation():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "timepoint_hr": ["4"],
        "concentration_ng_ml": ["125.5"],
        "blq_flag": [" n "]
    })

    result = standardise_pk_results(results)

    assert result.loc[0, "timepoint_hr"] == 4
    assert result.loc[0, "concentration_ng_ml"] == 125.5
    assert result.loc[0, "blq_flag"] == "N"


def test_raw_data_is_not_modified():

    raw_data = {
        "studies": pd.DataFrame({
            "study_id": ["STUDY_001"],
            "study_name": ["Test Study"]
        }),
        "subjects": pd.DataFrame({
            "subject_id": [" SUB_001 "],
            "study_id": ["STUDY_001"],
            "age": ["30"],
            "sex": ["m"]
        }),
        "assays": {}
    }

    original = raw_data["subjects"].copy(deep=True)

    standardise_data(raw_data)

    pd.testing.assert_frame_equal(
        raw_data["subjects"],
        original
    )


def test_missing_data_structure_raises_error():

    with pytest.raises(StandardisationError):
        standardise_data({"subjects": pd.DataFrame()})
