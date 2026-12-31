
import pandas as pd
import pytest

from src.standardisation import (
    StandardisationError,
    standardise_studies,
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

def test_study_standardisation():

    studies = pd.DataFrame({
        "study_id": [" STUDY_001 "],
        "study_name": [" Test Study "]
    })

    result = standardise_studies(studies)

    assert result.loc[0, "study_id"] == "STUDY_001"
    assert result.loc[0, "study_name"] == "Test Study"


def test_duplicate_study_ids_raise_error():

    studies = pd.DataFrame({
        "study_id": ["STUDY_001", "STUDY_001"],
        "study_name": ["Study A", "Study B"]
    })

    with pytest.raises(StandardisationError, match="Duplicate study IDs"):
        standardise_studies(studies)


def test_blank_subject_id_raises_error():

    subjects = pd.DataFrame({
        "subject_id": ["   "],
        "study_id": ["STUDY_001"],
        "age": ["30"],
        "sex": ["M"]
    })

    with pytest.raises(StandardisationError, match="Missing or blank"):
        standardise_subjects(subjects)


def test_duplicate_subject_ids_raise_error():

    subjects = pd.DataFrame({
        "subject_id": ["SUB_001", "SUB_001"],
        "study_id": ["STUDY_001", "STUDY_001"],
        "age": ["30", "35"],
        "sex": ["M", "F"]
    })

    with pytest.raises(StandardisationError, match="Duplicate subject IDs"):
        standardise_subjects(subjects)


def test_invalid_sex_raises_error():

    subjects = pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": ["30"],
        "sex": ["Unknown"]
    })

    with pytest.raises(StandardisationError, match="Unexpected values"):
        standardise_subjects(subjects)


def test_fractional_age_raises_error():

    subjects = pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": ["30.5"],
        "sex": ["M"]
    })

    with pytest.raises(StandardisationError, match="non-integer"):
        standardise_subjects(subjects)

def make_valid_standardisation_data():

    return {
        "studies": pd.DataFrame({
            "study_id": ["STUDY_001"],
            "study_name": ["Test Study"]
        }),

        "subjects": pd.DataFrame({
            "subject_id": ["SUB_001"],
            "study_id": ["STUDY_001"],
            "age": ["30"],
            "sex": ["M"]
        }),

        "assays": {
            "ADA": {
                "samples": pd.DataFrame({
                    "sample_id": ["S1"],
                    "subject_id": ["SUB_001"],
                    "visit": ["Baseline"],
                    "date_drawn": ["2026-01-15"],
                    "time_drawn": ["09:30"]
                }),

                "results": pd.DataFrame({
                    "sample_id": ["S1"],
                    "screening": ["Positive"],
                    "confirmatory": ["Negative"],
                    "titer": ["40"]
                })
            }
        }
    }


def test_complete_data_standardisation():

    data = make_valid_standardisation_data()

    result = standardise_data(data)

    assert "studies" in result
    assert "subjects" in result
    assert "assays" in result

    assert "ADA" in result["assays"]

    assert result["assays"]["ADA"]["samples"].loc[0, "sample_id"] == "S1"
    assert result["assays"]["ADA"]["results"].loc[0, "screening"] == "Positive"


def test_non_dictionary_input_raises_error():

    with pytest.raises(StandardisationError, match="dictionary"):
        standardise_data([])


def test_unknown_subject_study_relationship_raises_error():

    data = make_valid_standardisation_data()
    data["subjects"].loc[0, "study_id"] = "UNKNOWN_STUDY"

    with pytest.raises(StandardisationError, match="unknown study IDs"):
        standardise_data(data)


def test_unsupported_assay_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["UNKNOWN"] = data["assays"].pop("ADA")

    with pytest.raises(StandardisationError, match="Unsupported assay"):
        standardise_data(data)


def test_invalid_assay_structure_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["ADA"] = []

    with pytest.raises(StandardisationError, match="Invalid data structure"):
        standardise_data(data)


def test_missing_assay_samples_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["ADA"] = {
        "results": data["assays"]["ADA"]["results"]
    }

    with pytest.raises(StandardisationError, match="Missing samples or results"):
        standardise_data(data)


def test_invalid_samples_dataframe_type_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["ADA"]["samples"] = []

    with pytest.raises(StandardisationError, match="must be a DataFrame"):
        standardise_data(data)


def test_invalid_results_dataframe_type_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["ADA"]["results"] = []

    with pytest.raises(StandardisationError, match="must be a DataFrame"):
        standardise_data(data)


def test_unknown_sample_subject_relationship_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["ADA"]["samples"].loc[0, "subject_id"] = "UNKNOWN_SUBJECT"

    with pytest.raises(StandardisationError, match="reference unknown subjects"):
        standardise_data(data)


def test_unknown_result_sample_relationship_raises_error():

    data = make_valid_standardisation_data()
    data["assays"]["ADA"]["results"].loc[0, "sample_id"] = "UNKNOWN_SAMPLE"

    with pytest.raises(StandardisationError, match="reference unknown samples"):
        standardise_data(data)

def test_missing_time_is_preserved():

    samples = pd.DataFrame({
        "sample_id": ["S1"],
        "subject_id": ["SUB_001"],
        "visit": ["Baseline"],
        "date_drawn": ["2026-01-15"],
        "time_drawn": [None]
    })

    result = standardise_samples(samples)

    assert pd.isna(result.loc[0, "time_drawn"])


def test_missing_study_columns_raise_error():

    studies = pd.DataFrame({
        "study_id": ["STUDY_001"]
    })

    with pytest.raises(StandardisationError, match="Missing columns"):
        standardise_studies(studies)


def test_duplicate_sample_ids_raise_error():

    samples = pd.DataFrame({
        "sample_id": ["S1", "S1"],
        "subject_id": ["SUB_001", "SUB_001"],
        "visit": ["Baseline", "Week 4"],
        "date_drawn": ["2026-01-15", "2026-02-15"],
        "time_drawn": ["09:30", "10:30"]
    })

    with pytest.raises(StandardisationError, match="Duplicate sample IDs"):
        standardise_samples(samples)


def test_invalid_visit_raises_error():

    samples = pd.DataFrame({
        "sample_id": ["S1"],
        "subject_id": ["SUB_001"],
        "visit": ["Unscheduled"],
        "date_drawn": ["2026-01-15"],
        "time_drawn": ["09:30"]
    })

    with pytest.raises(StandardisationError, match="Unexpected visit values"):
        standardise_samples(samples)


def test_invalid_studies_dataframe_type_raises_error():

    data = make_valid_standardisation_data()
    data["studies"] = []

    with pytest.raises(StandardisationError, match="Studies data must be a DataFrame"):
        standardise_data(data)


def test_invalid_subjects_dataframe_type_raises_error():

    data = make_valid_standardisation_data()
    data["subjects"] = []

    with pytest.raises(StandardisationError, match="Subjects data must be a DataFrame"):
        standardise_data(data)


def test_invalid_assays_container_type_raises_error():

    data = make_valid_standardisation_data()
    data["assays"] = []

    with pytest.raises(StandardisationError, match="Assays data must be a dictionary"):
        standardise_data(data)


def test_missing_study_columns_in_main_function():

    data = make_valid_standardisation_data()
    data["studies"] = pd.DataFrame({
        "study_id": ["STUDY_001"]
    })

    with pytest.raises(StandardisationError, match="Missing study columns"):
        standardise_data(data)


def test_missing_subject_columns_in_main_function():

    data = make_valid_standardisation_data()
    data["subjects"] = pd.DataFrame({
        "subject_id": ["SUB_001"]
    })

    with pytest.raises(StandardisationError, match="Missing subject columns"):
        standardise_data(data)


def test_pk_assay_integration():

    data = make_valid_standardisation_data()

    data["assays"] = {
        "PK": {
            "samples": data["assays"]["ADA"]["samples"],

            "results": pd.DataFrame({
                "sample_id": ["S1"],
                "timepoint_hr": ["4"],
                "concentration_ng_ml": ["125.5"],
                "blq_flag": ["n"]
            })
        }
    }

    result = standardise_data(data)

    pk_results = result["assays"]["PK"]["results"]

    assert pk_results.loc[0, "timepoint_hr"] == 4
    assert pk_results.loc[0, "concentration_ng_ml"] == 125.5
    assert pk_results.loc[0, "blq_flag"] == "N"


def test_missing_subject_column_raises_standardisation_error():

    subjects = pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": ["30"]
    })

    with pytest.raises(StandardisationError, match="Missing columns"):
        standardise_subjects(subjects)


def test_missing_sample_column_raises_standardisation_error():

    samples = pd.DataFrame({
        "sample_id": ["S1"],
        "subject_id": ["SUB_001"],
        "visit": ["Baseline"],
        "date_drawn": ["2026-01-15"]
    })

    with pytest.raises(StandardisationError, match="Missing columns"):
        standardise_samples(samples)


def test_missing_immunogenicity_column_raises_standardisation_error():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Positive"],
        "confirmatory": ["Negative"]
    })

    with pytest.raises(StandardisationError, match="Missing columns"):
        standardise_immunogenicity_results(results, "ADA")


def test_missing_nab_inhibition_column_raises_standardisation_error():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Negative"],
        "confirmatory": [None],
        "titer": [None]
    })

    with pytest.raises(StandardisationError, match="Missing columns"):
        standardise_immunogenicity_results(results, "NAB")


def test_missing_pk_column_raises_standardisation_error():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "timepoint_hr": ["4"],
        "blq_flag": ["N"]
    })

    with pytest.raises(StandardisationError, match="Missing columns"):
        standardise_pk_results(results)
