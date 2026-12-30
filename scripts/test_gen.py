from pathlib import Path
from datetime import datetime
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


def test_gen(
    assay_type,
    n_subjects=50,
    n_records=100,
    study_id="STUDY_001",
    output_dir=None,
    seed=None
):

    # -------------------------------
    # 1. Input validation
    # -------------------------------

    assay_type = assay_type.upper().strip()

    if assay_type not in ASSAY_TYPES:
        raise ValueError(
            f"Invalid assay type. Choose from {ASSAY_TYPES}"
        )

    if not isinstance(n_subjects, int) or isinstance(n_subjects, bool) or n_subjects <= 0:
        raise ValueError("n_subjects must be a positive integer")

    if not isinstance(n_records, int) or isinstance(n_records, bool) or n_records < n_subjects:
        raise ValueError("n_records must be an integer >= n_subjects")

    rng = np.random.default_rng(seed)

    # -------------------------------
    # 2. Output directory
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
    # 3. Subject metadata
    # -------------------------------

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

    # -------------------------------
    # 4. Sample metadata
    # -------------------------------

    # Ensure every subject has at least one sample
    selected_subjects = list(subject_ids)

    # Additional samples can belong to existing subjects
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

    # -------------------------------
    # 5. Assay-specific results
    # -------------------------------

    results = {
        "sample_id": sample_ids,
        "subject_id": selected_subjects,
        "comments": [""] * n_records
    }

    if assay_type in ["ADA", "TAB", "NAB"]:

        # Screening result for every sample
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
                0, 100, n_records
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

    results_df = pd.DataFrame(results)

    # -------------------------------
    # 6. Save files
    # -------------------------------

    subject_file = output_dir / "subject_metadata.csv"

    sample_file = metadata_dir / "sample_metadata.csv"

    results_file = (
        results_dir /
        f"{assay_type.lower()}_results.csv"
    )

    # Subject metadata is shared between assays.
    # Do not overwrite an existing subject file.
    if not subject_file.exists():
        subject_df.to_csv(subject_file, index=False)

    sample_df.to_csv(sample_file, index=False)
    results_df.to_csv(results_file, index=False)

    print(f"\nGenerated {assay_type} dataset")
    print(f"Subjects: {n_subjects}")
    print(f"Samples: {n_records}")
    print(f"Metadata: {sample_file}")
    print(f"Results: {results_file}")

    return {
        "subjects": subject_df,
        "samples": sample_df,
        "results": results_df
    }


if __name__ == "__main__":

    for assay in ASSAY_TYPES:

        test_gen(
            assay_type=assay,
            n_subjects=50,
            n_records=100
        )
