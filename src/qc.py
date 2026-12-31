
import pandas as pd


class QCError(Exception):
    """Raised when QC cannot be performed on the supplied data."""
    pass


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def is_missing(series):
    """Identify null and blank string values."""
    return series.isna() | (
        series.astype("string").str.strip() == ""
    )


def normalise_text(series):
    """Standardise text for case-insensitive comparisons."""
    return series.astype("string").str.strip().str.casefold()


def add_issue(
    issues,
    assay,
    sample_id,
    check,
    severity,
    observed_value,
    message
):
    """Add an individual QC finding."""

    issues.append({
        "assay": assay,
        "sample_id": sample_id,
        "check": check,
        "severity": severity,
        "observed_value": observed_value,
        "message": message
    })


# --------------------------------------------------
# Structural validation
# --------------------------------------------------

def validate_qc_input(data):

    if not isinstance(data, dict):
        raise QCError("Input must be a dictionary.")

    required_keys = {"studies", "subjects", "assays"}

    missing_keys = required_keys - set(data.keys())

    if missing_keys:
        raise QCError(
            f"Missing input sections: {sorted(missing_keys)}"
        )

    if not isinstance(data["studies"], pd.DataFrame):
        raise QCError("Studies must be a DataFrame.")

    if not isinstance(data["subjects"], pd.DataFrame):
        raise QCError("Subjects must be a DataFrame.")

    if not isinstance(data["assays"], dict):
        raise QCError("Assays must be a dictionary.")

    required_study_columns = {"study_id", "study_name"}
    required_subject_columns = {
        "subject_id", "study_id", "age", "sex"
    }

    missing = required_study_columns - set(data["studies"].columns)

    if missing:
        raise QCError(
            f"Missing study columns: {sorted(missing)}"
        )

    missing = required_subject_columns - set(data["subjects"].columns)

    if missing:
        raise QCError(
            f"Missing subject columns: {sorted(missing)}"
        )

    if data["studies"]["study_id"].isna().any():
        raise QCError("Study metadata contains missing study IDs.")

    if data["subjects"]["subject_id"].isna().any():
        raise QCError("Subject metadata contains missing subject IDs.")

    valid_studies = set(data["studies"]["study_id"])

    unknown_studies = (
        set(data["subjects"]["study_id"]) - valid_studies
    )

    if unknown_studies:
        raise QCError(
            f"Subjects reference unknown studies: "
            f"{sorted(unknown_studies)}"
        )


# --------------------------------------------------
# Duplicate and missing result checks
# --------------------------------------------------

def check_duplicate_results(results, assay_type, issues):

    """Check for duplicate result records."""

    if assay_type == "PK":

        timepoints = pd.to_numeric(
            results["timepoint_hr"],
            errors="coerce"
        )

        duplicate_mask = results.assign(
            _timepoint=timepoints
        ).duplicated(
            subset=["sample_id", "_timepoint"],
            keep=False
        )

    else:

        duplicate_mask = results["sample_id"].duplicated(
            keep=False
        )

    for index in results.index[duplicate_mask]:

        row = results.loc[index]

        add_issue(
            issues,
            assay_type,
            row["sample_id"],
            "duplicate_result",
            "ERROR",
            "Duplicate",
            "Duplicate result record found."
        )


def check_missing_results(samples, results, assay_type, issues):

    """Identify samples without corresponding result records."""

    samples_without_results = (
        set(samples["sample_id"]) - set(results["sample_id"])
    )

    severity = "WARNING" if assay_type == "PK" else "ERROR"

    for sample_id in samples_without_results:

        add_issue(
            issues,
            assay_type,
            sample_id,
            "missing_result",
            severity,
            None,
            "Sample has no corresponding assay result."
        )


# --------------------------------------------------
# ADA, TAB and NAB QC
# --------------------------------------------------

def qc_ada_tab_nab(results, assay_type, issues):

    """Run QC checks for ADA, TAB and NAB results."""

    for _, row in results.iterrows():

        sample_id = row["sample_id"]

        screening = normalise_text(
            pd.Series([row["screening"]])
        ).iloc[0]

        confirmatory = normalise_text(
            pd.Series([row["confirmatory"]])
        ).iloc[0]

        screening_missing = pd.isna(screening)
        confirmatory_missing = pd.isna(confirmatory)

        titer_missing = (
            pd.isna(row["titer"])
            or (
                isinstance(row["titer"], str)
                and row["titer"].strip() == ""
            )
        )

        # 1. Screening validation

        valid_screening = {"positive", "negative"}

        if screening_missing or screening not in valid_screening:

            add_issue(
                issues,
                assay_type,
                sample_id,
                "invalid_screening",
                "ERROR",
                row["screening"],
                "Screening must be Positive or Negative."
            )

            continue

        # 2. Confirmatory validation

        valid_confirmatory = {"positive", "negative"}

        if screening == "negative":

            if not confirmatory_missing:

                add_issue(
                    issues,
                    assay_type,
                    sample_id,
                    "unexpected_confirmatory",
                    "ERROR",
                    row["confirmatory"],
                    "Confirmatory result must be NULL "
                    "when screening is Negative."
                )

        elif screening == "positive":

            if confirmatory_missing:

                add_issue(
                    issues,
                    assay_type,
                    sample_id,
                    "missing_confirmatory",
                    "ERROR",
                    None,
                    "Confirmatory result is required "
                    "when screening is Positive."
                )

            elif confirmatory not in valid_confirmatory:

                add_issue(
                    issues,
                    assay_type,
                    sample_id,
                    "invalid_confirmatory",
                    "ERROR",
                    row["confirmatory"],
                    "Confirmatory must be Positive or Negative."
                )

        # 3. Titer validation

        confirmatory_positive = (
            screening == "positive"
            and not confirmatory_missing
            and confirmatory == "positive"
        )

        if confirmatory_positive:

            if titer_missing:

                add_issue(
                    issues,
                    assay_type,
                    sample_id,
                    "missing_titer",
                    "ERROR",
                    None,
                    "Titer is required when both screening "
                    "and confirmatory results are Positive."
                )

            else:

                titer_value = pd.to_numeric(
                    pd.Series([row["titer"]]),
                    errors="coerce"
                ).iloc[0]

                if pd.isna(titer_value) or titer_value <= 0:

                    add_issue(
                        issues,
                        assay_type,
                        sample_id,
                        "invalid_titer",
                        "ERROR",
                        row["titer"],
                        "Titer must be a valid positive number."
                    )

        elif not titer_missing:

            add_issue(
                issues,
                assay_type,
                sample_id,
                "unexpected_titer",
                "ERROR",
                row["titer"],
                "Titer must be NULL unless both screening "
                "and confirmatory results are Positive."
            )

        # 4. NAB inhibition percentage

        if assay_type == "NAB":

            inhibition = pd.to_numeric(
                pd.Series([row["inhibition_percent"]]),
                errors="coerce"
            ).iloc[0]

            if pd.isna(inhibition):

                add_issue(
                    issues,
                    assay_type,
                    sample_id,
                    "missing_inhibition",
                    "ERROR",
                    row["inhibition_percent"],
                    "Inhibition percentage must be numeric "
                    "and non-missing."
                )

            elif not 0 <= inhibition <= 100:

                add_issue(
                    issues,
                    assay_type,
                    sample_id,
                    "invalid_inhibition",
                    "ERROR",
                    row["inhibition_percent"],
                    "Inhibition percentage must be between "
                    "0 and 100."
                )


# --------------------------------------------------
# PK QC
# --------------------------------------------------

def qc_pk(results, issues):

    """Run QC checks for PK results."""

    for _, row in results.iterrows():

        sample_id = row["sample_id"]

        # 1. Timepoint validation

        timepoint = pd.to_numeric(
            pd.Series([row["timepoint_hr"]]),
            errors="coerce"
        ).iloc[0]

        if pd.isna(timepoint) or timepoint < 0:

            add_issue(
                issues,
                "PK",
                sample_id,
                "invalid_timepoint",
                "ERROR",
                row["timepoint_hr"],
                "Timepoint must be a non-negative number."
            )

        # 2. Concentration validation

        concentration = pd.to_numeric(
            pd.Series([row["concentration_ng_ml"]]),
            errors="coerce"
        ).iloc[0]

        if pd.isna(concentration) or concentration < 0:

            add_issue(
                issues,
                "PK",
                sample_id,
                "invalid_concentration",
                "ERROR",
                row["concentration_ng_ml"],
                "Concentration must be a non-negative number."
            )

        # 3. BLQ flag validation

        blq_flag = normalise_text(
            pd.Series([row["blq_flag"]])
        ).iloc[0]

        if pd.isna(blq_flag) or blq_flag not in {"y", "n"}:

            add_issue(
                issues,
                "PK",
                sample_id,
                "invalid_blq_flag",
                "ERROR",
                row["blq_flag"],
                "BLQ flag must be Y or N."
            )


# --------------------------------------------------
# Main QC function
# --------------------------------------------------

def run_qc(data):
    """
    Execute QC checks across all standardised assays.

    Returns:
        passed: Boolean
        summary: DataFrame
        issues: DataFrame
    """

    validate_qc_input(data)

    issues = []

    for assay_type, assay_data in data["assays"].items():

        assay_type = str(assay_type).upper()

        if assay_type not in {"ADA", "TAB", "NAB", "PK"}:
            raise QCError(
                f"No QC rules defined for assay: {assay_type}"
            )

        if not isinstance(assay_data, dict):
            raise QCError(
                f"Invalid assay structure for {assay_type}."
            )

        if "samples" not in assay_data or "results" not in assay_data:
            raise QCError(
                f"Missing samples or results for {assay_type}."
            )

        samples = assay_data["samples"]
        results = assay_data["results"]

        if not isinstance(samples, pd.DataFrame):
            raise QCError(
                f"Samples for {assay_type} must be a DataFrame."
            )

        if not isinstance(results, pd.DataFrame):
            raise QCError(
                f"Results for {assay_type} must be a DataFrame."
            )

        required_sample_columns = {"sample_id", "subject_id"}

        required_result_columns = {"sample_id"}

        if assay_type == "PK":
            required_result_columns.update({
                "timepoint_hr",
                "concentration_ng_ml",
                "blq_flag"
            })
        else:
            required_result_columns.update({
                "screening",
                "confirmatory",
                "titer"
            })

            if assay_type == "NAB":
                required_result_columns.add("inhibition_percent")

        missing = required_sample_columns - set(samples.columns)

        if missing:
            raise QCError(
                f"Missing sample columns for {assay_type}: "
                f"{sorted(missing)}"
            )

        missing = required_result_columns - set(results.columns)

        if missing:
            raise QCError(
                f"Missing result columns for {assay_type}: "
                f"{sorted(missing)}"
            )

        # Check sample-subject relationships

        valid_subject_ids = set(data["subjects"]["subject_id"])

        unknown_subjects = (
            set(samples["subject_id"].dropna()) - valid_subject_ids
        )

        if unknown_subjects:
            raise QCError(
                f"{assay_type} samples reference unknown subjects: "
                f"{sorted(unknown_subjects)}"
            )

        # Check result-sample relationships

        valid_sample_ids = set(samples["sample_id"].dropna())

        unknown_samples = (
            set(results["sample_id"].dropna()) - valid_sample_ids
        )

        if unknown_samples:
            raise QCError(
                f"{assay_type} results reference unknown samples: "
                f"{sorted(unknown_samples)}"
            )

        check_duplicate_results(
            results,
            assay_type,
            issues
        )

        check_missing_results(
            samples,
            results,
            assay_type,
            issues
        )

        if assay_type in {"ADA", "TAB", "NAB"}:

            qc_ada_tab_nab(
                results,
                assay_type,
                issues
            )

        elif assay_type == "PK":

            qc_pk(results, issues)

    # Convert findings into a DataFrame

    issue_columns = [
        "assay",
        "sample_id",
        "check",
        "severity",
        "observed_value",
        "message"
    ]

    issues_df = pd.DataFrame(
        issues,
        columns=issue_columns
    )

    # Generate summary

    summary_records = []

    for assay_type, assay_data in data["assays"].items():

        assay_type = str(assay_type).upper()

        assay_issues = issues_df[
            issues_df["assay"] == assay_type
        ]

        error_count = (
            assay_issues["severity"] == "ERROR"
        ).sum()

        warning_count = (
            assay_issues["severity"] == "WARNING"
        ).sum()

        summary_records.append({
            "assay": assay_type,
            "samples_checked": len(assay_data["samples"]),
            "result_records_checked": len(assay_data["results"]),
            "total_findings": len(assay_issues),
            "errors": error_count,
            "warnings": warning_count,
            "status": "FAILED" if error_count > 0 else "PASSED"
        })

    summary_df = pd.DataFrame(summary_records)

    passed = not (
        issues_df["severity"] == "ERROR"
    ).any()

    return {
        "passed": bool(passed),
        "summary": summary_df,
        "issues": issues_df
    }


# --------------------------------------------------
# Standalone execution
# --------------------------------------------------

if __name__ == "__main__":

    from src.ingestion import ingest_all
    from src.standardisation import standardise_data

    try:

        raw_data = ingest_all()
        clean_data = standardise_data(raw_data)

        qc_results = run_qc(clean_data)

        print("\nQC PASSED:", qc_results["passed"])

        print("\nQC SUMMARY:")
        print(qc_results["summary"].to_string(index=False))

        print("\nQC ISSUES:")

        if qc_results["issues"].empty:
            print("No issues found.")
        else:
            print(qc_results["issues"].to_string(index=False))

    except Exception as error:
        print(f"Pipeline failed: {error}")
        raise
