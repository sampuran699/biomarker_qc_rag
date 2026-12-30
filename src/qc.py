
import pandas as pd


class QCError(Exception):
    """Raised when QC cannot be performed on the supplied data."""
    pass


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


def check_duplicate_results(results, assay_type, issues):
    """Check for duplicate result records."""

    if assay_type == "PK":
        # PK can have multiple timepoints per sample.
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
        # ADA, TAB and NAB should have one result per sample.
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



def qc_ada_tab_nab(results, assay_type, issues):
    """Run QC checks for ADA, TAB and NAB results."""

    for _, row in results.iterrows():

        sample_id = row["sample_id"]

        # Normalise screening and confirmatory values.
        screening = normalise_text(
            pd.Series([row["screening"]])
        ).iloc[0]

        confirmatory = normalise_text(
            pd.Series([row["confirmatory"]])
        ).iloc[0]

        # Explicitly handle missing values.
        screening_missing = pd.isna(screening)
        confirmatory_missing = pd.isna(confirmatory)

        titer_missing = (
            pd.isna(row["titer"])
            or (
                isinstance(row["titer"], str)
                and row["titer"].strip() == ""
            )
        )

        # 1. Validate screening result.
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

        # 2. Validate confirmatory result.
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

        # 3. Validate titer.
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

        # 4. NAB-specific inhibition percentage.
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


def qc_pk(results, issues):
    """Run QC checks for PK results."""

    for _, row in results.iterrows():

        sample_id = row["sample_id"]

        # 1. Timepoint validation.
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

        # 2. Concentration validation.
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

        # 3. BLQ flag validation.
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


def run_qc(data):
    """
    Execute QC checks across all ingested assays.

    Parameters
    ----------
    data : dict
        Output returned by ingestion.ingest_all()

    Returns
    -------
    dict
        {
            "passed": bool,
            "summary": DataFrame,
            "issues": DataFrame
        }
    """

    if not isinstance(data, dict):
        raise QCError("Input must be a dictionary.")

    if "assays" not in data or "subjects" not in data:
        raise QCError(
            "Input must contain 'subjects' and 'assays'."
        )

    issues = []

    for assay_type, assay_data in data["assays"].items():

        if "samples" not in assay_data or "results" not in assay_data:
            raise QCError(
                f"Missing samples or results for {assay_type}."
            )

        samples = assay_data["samples"]
        results = assay_data["results"]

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

        else:
            raise QCError(
                f"No QC rules defined for assay: {assay_type}"
            )

    # Convert findings into a DataFrame.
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

    # Generate summary for every assay, including clean assays.
    summary_records = []

    for assay_type, assay_data in data["assays"].items():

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
        "passed": passed,
        "summary": summary_df,
        "issues": issues_df
    }


if __name__ == "__main__":

    from ingestion import ingest_all

    try:
        data = ingest_all()

        qc_results = run_qc(data)

        print("\nQC PASSED:", qc_results["passed"])

        print("\nQC SUMMARY:")
        print(qc_results["summary"])

        print("\nQC ISSUES:")
        print(qc_results["issues"])

    except Exception as error:
        print(f"Pipeline failed: {error}")
