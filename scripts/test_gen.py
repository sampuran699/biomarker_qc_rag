
from pathlib import Path
import uuid

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent

ASSAY_TYPES = ["ADA", "TAB", "NAB", "PK"]

VISITS = [
    "Screening",
    "Baseline",
    "Week_4",
    "Week_8",
    "Week_12"
]


def generate_study_metadata(
    study_id="STUDY_001",
    study_name="Phase II Immunogenicity Study 001"
):
    """Generate study-level metadata."""

    return pd.DataFrame({
        "study_id": [study_id],
        "study_name": [study_name]
    })


def generate_subject_metadata(
    n_subjects,
    study_id,
    rng
):
    """Generate subject-level metadata."""

    subject_ids = [
        f"SUB_{i:04d}"
        for i in range(1, n_subjects + 1)
    ]

    subject_df = pd.DataFrame({
        "subject_id": subject_ids,
        "study_id": study_id,
        "age": rng.integers(18, 75, n_subjects),
        "sex": rng.choice(["M", "F"], n_subjects)
    })

    return subject_df


def generate_sample_metadata(
    subject_ids,
    n_records,
    rng
):
    """Generate sample-level metadata."""

    n_subjects = len(subject_ids)

    if n_records < n_subjects:
        raise ValueError(
            "n_records must be greater than or equal to "
            "the number of subjects"
        )

    selected_subjects = list(subject_ids)

    if n_records > n_subjects:
        selected_subjects.extend(
            rng.choice(
                subject_ids,
                n_records - n_subjects
            ).tolist()
        )

    rng.shuffle(selected_subjects)

    sample_ids = [
        f"SMP_{uuid.uuid4().hex[:8]}"
        for _ in range(n_records)
    ]

    sample_dates = rng.choice(
        pd.date_range(
            "2026-01-01",
            periods=180
        ),
        n_records
    )

    sample_df = pd.DataFrame({
        "sample_id": sample_ids,
        "subject_id": selected_subjects,
        "visit": rng.choice(VISITS, n_records),
        "date_drawn": pd.to_datetime(sample_dates).date,
        "time_drawn": [
            f"{h:02d}:{m:02d}:{s:02d}"
            for h, m, s in zip(
                rng.integers(7, 18, n_records),
                rng.integers(0, 60, n_records),
                rng.integers(0, 60, n_records)
            )
        ]
    })

    return sample_df


def generate_assay_results(
    assay_type,
    sample_df,
    rng
):
    """Generate assay-specific result data."""

    sample_ids = sample_df["sample_id"].tolist()
    subject_ids = sample_df["subject_id"].tolist()

    n_records = len(sample_ids)

    results = {
        "sample_id": sample_ids,
        "subject_id": subject_ids,
        "comments": [""] * n_records
    }

    if assay_type in ["ADA", "TAB", "NAB"]:

        screening = rng.choice(
            ["Positive", "Negative"],
            n_records,
            p=[0.30, 0.70]
        )

        confirmatory = []
        titers = []

        for result in screening:

            if result == "Positive":

                confirm_result = rng.choice(
                    ["Positive", "Negative"],
                    p=[0.65, 0.35]
                )

                confirmatory.append(confirm_result)

                if confirm_result == "Positive":
                    titers.append(
                        int(rng.choice(
                            [10, 20, 40, 80, 160, 320]
                        ))
                    )
                else:
                    titers.append(np.nan)

            else:
                confirmatory.append(None)
                titers.append(np.nan)

        results.update({
            "screening": screening,
            "confirmatory": confirmatory,
            "titer": titers
        })

        if assay_type == "NAB":

            results["inhibition_percent"] = rng.uniform(
                0,
                100,
                n_records
            ).round(2)

    elif assay_type == "PK":

        results.update({
            "timepoint_hr": rng.choice(
                [0, 1, 2, 4, 8, 12, 24, 48, 72],
                n_records
            ),

            "concentration_ng_ml": rng.lognormal(
                mean=3,
                sigma=1,
                size=n_records
            ).round(3),

            "blq_flag": rng.choice(
                ["Y", "N"],
                n_records,
                p=[0.10, 0.90]
            )
        })

    return pd.DataFrame(results)


def test_gen(
    assay_type,
    n_subjects=50,
    n_records=100,
    study_id="STUDY_001",
    study_name="Phase II Immunogenicity Study 001",
    output_dir=None,
    seed=None,
    subject_df=None,
    study_df=None
):
    """Generate synthetic biomarker data for an assay."""

    # -------------------------------
    # 1. Input validation
    # -------------------------------

    if not isinstance(assay_type, str):
        raise ValueError("assay_type must be a string")

    assay_type = assay_type.upper().strip()

    if assay_type not in ASSAY_TYPES:
        raise ValueError(
            f"Invalid assay type. Choose from {ASSAY_TYPES}"
        )

    if (
        not isinstance(n_subjects, int)
        or isinstance(n_subjects, bool)
        or n_subjects <= 0
    ):
        raise ValueError(
            "n_subjects must be a positive integer"
        )

    if (
        not isinstance(n_records, int)
        or isinstance(n_records, bool)
        or n_records < n_subjects
    ):
        raise ValueError(
            "n_records must be an integer >= n_subjects"
        )

    rng = np.random.default_rng(seed)

    # -------------------------------
    # 2. Output directories
    # -------------------------------

    if output_dir is None:
        output_dir = PROJECT_ROOT / "input"

    output_dir = Path(output_dir)

    assay_dir = output_dir / assay_type
    metadata_dir = assay_dir / "metadata"
    results_dir = assay_dir / "results"

    metadata_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------
    # 3. Study metadata
    # -------------------------------

    if study_df is None:

        study_df = generate_study_metadata(
            study_id=study_id,
            study_name=study_name
        )

    # -------------------------------
    # 4. Subject metadata
    # -------------------------------

    if subject_df is None:

        subject_df = generate_subject_metadata(
            n_subjects=n_subjects,
            study_id=study_id,
            rng=rng
        )

    else:

        if "subject_id" not in subject_df.columns:
            raise ValueError(
                "subject_df must contain subject_id"
            )

        if "study_id" not in subject_df.columns:
            raise ValueError(
                "subject_df must contain study_id"
            )

        if not subject_df["study_id"].eq(study_id).all():
            raise ValueError(
                "All subjects must belong to the specified study_id"
            )

    subject_ids = subject_df["subject_id"].tolist()

    # -------------------------------
    # 5. Sample metadata
    # -------------------------------

    sample_df = generate_sample_metadata(
        subject_ids=subject_ids,
        n_records=n_records,
        rng=rng
    )

    sample_df["assay_type"] = assay_type

    # -------------------------------
    # 6. Assay-specific results
    # -------------------------------

    results_df = generate_assay_results(
        assay_type=assay_type,
        sample_df=sample_df,
        rng=rng
    )

    # -------------------------------
    # 7. Save files
    # -------------------------------

    study_file = output_dir / "study_metadata.csv"
    subject_file = output_dir / "subject_metadata.csv"

    sample_file = metadata_dir / "sample_metadata.csv"

    results_file = (
        results_dir /
        f"{assay_type.lower()}_results.csv"
    )

    # Save shared metadata
    study_df.drop_duplicates(
        subset=["study_id"]
    ).to_csv(study_file, index=False)

    subject_df.drop_duplicates(
        subset=["subject_id"]
    ).to_csv(subject_file, index=False)

    # Save assay-specific data
    sample_df.to_csv(sample_file, index=False)
    results_df.to_csv(results_file, index=False)

    print(f"\nGenerated {assay_type} dataset")
    print(f"Study: {study_id}")
    print(f"Subjects: {len(subject_df)}")
    print(f"Samples: {len(sample_df)}")
    print(f"Metadata: {sample_file}")
    print(f"Results: {results_file}")

    return {
        "study": study_df,
        "subjects": subject_df,
        "samples": sample_df,
        "results": results_df
    }
test_gen.__test__ = False


if __name__ == "__main__":

    # Use one shared random generator for subject metadata.
    master_rng = np.random.default_rng(42)

    study_id = "STUDY_001"

    study_df = generate_study_metadata(
        study_id=study_id,
        study_name="Phase II Immunogenicity Study 001"
    )

    subject_df = generate_subject_metadata(
        n_subjects=50,
        study_id=study_id,
        rng=master_rng
    )

    # Generate all assays using the same study and subjects.
    for assay in ASSAY_TYPES:

        test_gen(
            assay_type=assay,
            n_subjects=50,
            n_records=100,
            study_id=study_id,
            study_name="Phase II Immunogenicity Study 001",
            study_df=study_df,
            subject_df=subject_df,
            seed=master_rng.integers(0, 1_000_000)
        )
        
