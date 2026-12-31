
import pandas as pd
import pytest

from src.qc import run_qc


def make_test_data(assay, results):

    studies = pd.DataFrame({
        "study_id": ["STUDY_001"],
        "study_name": ["Test Study"]
    })

    subjects = pd.DataFrame({
        "subject_id": ["SUB_001"],
        "study_id": ["STUDY_001"],
        "age": [30],
        "sex": ["M"]
    })

    samples = pd.DataFrame({
        "sample_id": results["sample_id"].tolist(),
        "subject_id": ["SUB_001"] * len(results),
        "visit": ["Baseline"] * len(results),
        "date_drawn": ["2026-01-01"] * len(results),
        "time_drawn": ["09:00:00"] * len(results)
    })

    return {
        "studies": studies,
        "subjects": subjects,
        "assays": {
            assay: {
                "samples": samples,
                "results": results
            }
        }
    }


def test_valid_ada_results_pass():

    results = pd.DataFrame({
        "sample_id": ["S1", "S2", "S3"],
        "screening": ["Negative", "Positive", "Positive"],
        "confirmatory": [None, "Negative", "Positive"],
        "titer": [None, None, 40]
    })

    qc = run_qc(make_test_data("ADA", results))

    assert qc["passed"] is True
    assert qc["issues"].empty


def test_negative_screening_with_confirmatory_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Negative"],
        "confirmatory": ["Positive"],
        "titer": [None]
    })

    qc = run_qc(make_test_data("ADA", results))

    assert qc["passed"] is False
    assert "unexpected_confirmatory" in qc["issues"]["check"].values


def test_positive_screening_without_confirmatory_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Positive"],
        "confirmatory": [None],
        "titer": [None]
    })

    qc = run_qc(make_test_data("TAB", results))

    assert qc["passed"] is False
    assert "missing_confirmatory" in qc["issues"]["check"].values


def test_positive_confirmatory_without_titer_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Positive"],
        "confirmatory": ["Positive"],
        "titer": [None]
    })

    qc = run_qc(make_test_data("ADA", results))

    assert qc["passed"] is False
    assert "missing_titer" in qc["issues"]["check"].values


def test_negative_confirmatory_with_titer_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Positive"],
        "confirmatory": ["Negative"],
        "titer": [40]
    })

    qc = run_qc(make_test_data("ADA", results))

    assert qc["passed"] is False
    assert "unexpected_titer" in qc["issues"]["check"].values


def test_invalid_screening_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Unknown"],
        "confirmatory": [None],
        "titer": [None]
    })

    qc = run_qc(make_test_data("ADA", results))

    assert qc["passed"] is False
    assert "invalid_screening" in qc["issues"]["check"].values


def test_nab_inhibition_outside_range_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Negative"],
        "confirmatory": [None],
        "titer": [None],
        "inhibition_percent": [120]
    })

    qc = run_qc(make_test_data("NAB", results))

    assert qc["passed"] is False
    assert "invalid_inhibition" in qc["issues"]["check"].values


def test_valid_pk_results_pass():

    results = pd.DataFrame({
        "sample_id": ["S1", "S1"],
        "timepoint_hr": [0, 4],
        "concentration_ng_ml": [0, 125.5],
        "blq_flag": ["Y", "N"]
    })

    qc = run_qc(make_test_data("PK", results))

    assert qc["passed"] is True
    assert qc["issues"].empty


def test_negative_pk_concentration_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "timepoint_hr": [4],
        "concentration_ng_ml": [-10],
        "blq_flag": ["N"]
    })

    qc = run_qc(make_test_data("PK", results))

    assert qc["passed"] is False
    assert "invalid_concentration" in qc["issues"]["check"].values


def test_invalid_pk_blq_flag_fails():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "timepoint_hr": [4],
        "concentration_ng_ml": [100],
        "blq_flag": ["Maybe"]
    })

    qc = run_qc(make_test_data("PK", results))

    assert qc["passed"] is False
    assert "invalid_blq_flag" in qc["issues"]["check"].values


def test_duplicate_ada_results_fail():

    results = pd.DataFrame({
        "sample_id": ["S1", "S1"],
        "screening": ["Negative", "Negative"],
        "confirmatory": [None, None],
        "titer": [None, None]
    })

    qc = run_qc(make_test_data("ADA", results))

    assert qc["passed"] is False
    assert "duplicate_result" in qc["issues"]["check"].values


def test_missing_result_is_reported():

    results = pd.DataFrame({
        "sample_id": ["S1"],
        "screening": ["Negative"],
        "confirmatory": [None],
        "titer": [None]
    })

    data = make_test_data("ADA", results)

    # Add a sample that has no corresponding result.
    data["assays"]["ADA"]["samples"] = pd.concat(
        [
            data["assays"]["ADA"]["samples"],
            pd.DataFrame({
                "sample_id": ["S2"],
                "subject_id": ["SUB_001"],
                "visit": ["Week_4"],
                "date_drawn": ["2026-01-01"],
                "time_drawn": ["10:00:00"]
            })
        ],
        ignore_index=True
    )

    qc = run_qc(data)

    assert qc["passed"] is False
    assert "missing_result" in qc["issues"]["check"].values
