
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src.database import engine


class SQLQCError(Exception):
    """Raised when SQL-based QC execution fails."""


def load_sql_query():
    """Load the consolidated SQL QC query."""

    project_root = Path(__file__).resolve().parent.parent

    sql_file = (
        project_root
        / "sql"
        / "05_consolidated_qc_report.sql"
    )

    if not sql_file.exists():
        raise FileNotFoundError(
            f"SQL QC file not found: {sql_file}"
        )

    return sql_file.read_text(encoding="utf-8")


def run_sql_qc():
    """
    Execute consolidated SQL QC checks.

    Returns:
        dict containing:
            passed: Overall QC status
            summary: Complete QC report
            errors: Error-level findings
            warnings: Warning-level findings
    """

    query = load_sql_query()

    try:
        with engine.connect() as connection:

            result = connection.execute(text(query))

            rows = result.mappings().all()

    except Exception as exc:
        raise SQLQCError(
            f"Failed to execute SQL QC checks: {exc}"
        ) from exc

    if not rows:
        raise SQLQCError(
            "SQL QC report returned no results."
        )

    summary = pd.DataFrame(
        [dict(row) for row in rows]
    )

    required_columns = {
        "check_name",
        "severity",
        "finding_count",
        "status",
    }

    missing_columns = required_columns - set(summary.columns)

    if missing_columns:
        raise SQLQCError(
            f"Missing columns in SQL QC report: {missing_columns}"
        )

    errors = summary[
        (summary["severity"] == "ERROR")
        & (summary["finding_count"] > 0)
    ].copy()

    warnings = summary[
        (summary["severity"] == "WARNING")
        & (summary["finding_count"] > 0)
    ].copy()

    passed = errors.empty

    return {
        "passed": passed,
        "summary": summary,
        "errors": errors,
        "warnings": warnings,
    }


if __name__ == "__main__":

    qc_results = run_sql_qc()

    print("\nSQL QC SUMMARY")
    print("=" * 60)

    print(qc_results["summary"].to_string(index=False))

    print("\nOVERALL STATUS")

    if qc_results["passed"]:
        print("SQL QC PASSED")
    else:
        print("SQL QC FAILED")

    print("\nERROR FINDINGS")

    if qc_results["errors"].empty:
        print("No error-level findings.")
    else:
        print(qc_results["errors"].to_string(index=False))

    print("\nWARNING FINDINGS")

    if qc_results["warnings"].empty:
        print("No warning-level findings.")
    else:
        print(qc_results["warnings"].to_string(index=False))
