
import pandas as pd

from sqlalchemy import MetaData
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.database import engine


class DatabaseLoadError(Exception):
    """Raised when data cannot be loaded into PostgreSQL."""
    pass


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def dataframe_to_records(df):
    """Convert a DataFrame into database-ready records."""

    if df is None or df.empty:
        return []

    clean_df = df.astype(object).where(pd.notna(df), None)

    return clean_df.to_dict(orient="records")


def validate_input(data):
    """Validate the overall structure before database loading."""

    if not isinstance(data, dict):
        raise DatabaseLoadError(
            "Input data must be a dictionary."
        )

    required_keys = {"studies", "subjects", "assays"}

    missing_keys = required_keys - set(data.keys())

    if missing_keys:
        raise DatabaseLoadError(
            f"Missing input sections: {sorted(missing_keys)}"
        )

    if not isinstance(data["studies"], pd.DataFrame):
        raise DatabaseLoadError(
            "Studies must be a DataFrame."
        )

    if not isinstance(data["subjects"], pd.DataFrame):
        raise DatabaseLoadError(
            "Subjects must be a DataFrame."
        )

    if not isinstance(data["assays"], dict):
        raise DatabaseLoadError(
            "Assays must be a dictionary."
        )

    required_study_columns = {"study_id", "study_name"}
    required_subject_columns = {
        "subject_id", "study_id", "age", "sex"
    }

    missing = required_study_columns - set(data["studies"].columns)

    if missing:
        raise DatabaseLoadError(
            f"Missing study columns: {sorted(missing)}"
        )

    missing = required_subject_columns - set(data["subjects"].columns)

    if missing:
        raise DatabaseLoadError(
            f"Missing subject columns: {sorted(missing)}"
        )

    if data["studies"]["study_id"].isna().any():
        raise DatabaseLoadError(
            "Study metadata contains missing study IDs."
        )

    if data["studies"]["study_id"].duplicated().any():
        raise DatabaseLoadError(
            "Duplicate study IDs found."
        )

    if data["subjects"]["subject_id"].isna().any():
        raise DatabaseLoadError(
            "Subject metadata contains missing subject IDs."
        )

    if data["subjects"]["subject_id"].duplicated().any():
        raise DatabaseLoadError(
            "Duplicate subject IDs found."
        )

    valid_study_ids = set(data["studies"]["study_id"])

    subject_study_ids = set(data["subjects"]["study_id"])

    unknown_studies = subject_study_ids - valid_study_ids

    if unknown_studies:
        raise DatabaseLoadError(
            f"Subjects reference unknown studies: "
            f"{sorted(unknown_studies)}"
        )


def upsert_records(
    connection,
    table,
    records,
    conflict_columns,
    update_columns=None
):
    """
    Insert records or update existing records when a conflict occurs.
    """

    if not records:
        return

    statement = pg_insert(table).values(records)

    if update_columns:

        update_values = {
            column: getattr(statement.excluded, column)
            for column in update_columns
        }

        statement = statement.on_conflict_do_update(
            index_elements=conflict_columns,
            set_=update_values
        )

    else:

        statement = statement.on_conflict_do_nothing(
            index_elements=conflict_columns
        )

    connection.execute(statement)


# --------------------------------------------------
# Main database loading function
# --------------------------------------------------

def load_data(data):
    """
    Load standardised biomarker data into PostgreSQL.

    Expected structure:

        {
            "studies": DataFrame,
            "subjects": DataFrame,
            "assays": {
                "ADA": {
                    "samples": DataFrame,
                    "results": DataFrame
                },
                "TAB": {
                    "samples": DataFrame,
                    "results": DataFrame
                },
                "NAB": {
                    "samples": DataFrame,
                    "results": DataFrame
                },
                "PK": {
                    "samples": DataFrame,
                    "results": DataFrame
                }
            }
        }
    """

    validate_input(data)

    studies = data["studies"]
    subjects = data["subjects"]
    assays = data["assays"]

    metadata = MetaData()

    metadata.reflect(
        bind=engine,
        only=[
            "studies",
            "subjects",
            "samples",
            "immunogenicity_results",
            "pk_results"
        ]
    )

    required_tables = {
        "studies",
        "subjects",
        "samples",
        "immunogenicity_results",
        "pk_results"
    }

    missing_tables = required_tables - set(metadata.tables.keys())

    if missing_tables:
        raise DatabaseLoadError(
            f"Missing database tables: {sorted(missing_tables)}"
        )

    studies_table = metadata.tables["studies"]
    subjects_table = metadata.tables["subjects"]
    samples_table = metadata.tables["samples"]
    immuno_table = metadata.tables["immunogenicity_results"]
    pk_table = metadata.tables["pk_results"]

    # --------------------------------------------------
    # 1. Prepare study records
    # --------------------------------------------------

    study_records = dataframe_to_records(studies)

    # --------------------------------------------------
    # 2. Prepare subject records
    # --------------------------------------------------

    subject_records = dataframe_to_records(subjects)

    # --------------------------------------------------
    # 3. Load everything in one transaction
    # --------------------------------------------------

    with engine.begin() as connection:

        # ----------------------------------------------
        # Study metadata
        # ----------------------------------------------

        upsert_records(
            connection,
            studies_table,
            study_records,
            conflict_columns=["study_id"],
            update_columns=["study_name"]
        )

        # ----------------------------------------------
        # Subject metadata
        # ----------------------------------------------

        upsert_records(
            connection,
            subjects_table,
            subject_records,
            conflict_columns=["subject_id"],
            update_columns=[
                "study_id",
                "age",
                "sex"
            ]
        )

        # ----------------------------------------------
        # Assay data
        # ----------------------------------------------

        for assay_type, assay_data in assays.items():

            assay_type = str(assay_type).upper()

            if assay_type not in {"ADA", "TAB", "NAB", "PK"}:
                raise DatabaseLoadError(
                    f"Unsupported assay type: {assay_type}"
                )

            if not isinstance(assay_data, dict):
                raise DatabaseLoadError(
                    f"Invalid assay structure: {assay_type}"
                )

            if "samples" not in assay_data or "results" not in assay_data:
                raise DatabaseLoadError(
                    f"Missing samples or results for {assay_type}"
                )

            samples = assay_data["samples"].copy(deep=True)
            results = assay_data["results"].copy(deep=True)

            if not isinstance(samples, pd.DataFrame):
                raise DatabaseLoadError(
                    f"Samples for {assay_type} must be a DataFrame."
                )

            if not isinstance(results, pd.DataFrame):
                raise DatabaseLoadError(
                    f"Results for {assay_type} must be a DataFrame."
                )

            # ------------------------------------------
            # Sample metadata
            # ------------------------------------------

            samples["assay_type"] = assay_type

            sample_records = dataframe_to_records(samples)

            upsert_records(
                connection,
                samples_table,
                sample_records,
                conflict_columns=["sample_id"],
                update_columns=[
                    "subject_id",
                    "assay_type",
                    "visit",
                    "date_drawn",
                    "time_drawn"
                ]
            )

            # ------------------------------------------
            # Immunogenicity results: ADA, TAB, NAB
            # ------------------------------------------


            if assay_type in {"ADA", "TAB", "NAB"}:

                # Required columns common to immunogenicity assays
                required_columns = [
                    "sample_id",
                    "screening",
                    "confirmatory",
                    "titer"
                ]

                # NAB additionally requires inhibition percentage
                if assay_type == "NAB":
                    required_columns.append("inhibition_percent")

                missing_columns = (
                    set(required_columns) - set(results.columns)
                )

                if missing_columns:
                    raise DatabaseLoadError(
                        f"Missing immunogenicity columns for "
                        f"{assay_type}: {sorted(missing_columns)}"
                    )

                # Optional columns are included only when available
                immuno_columns = [
                    "sample_id",
                    "screening",
                    "confirmatory",
                    "titer",
                    "inhibition_percent",
                    "comments"
                ]

                available_columns = [
                    col for col in immuno_columns
                    if col in results.columns
                ]

                results = results[available_columns]

                immuno_records = dataframe_to_records(results)

                update_columns = [
                    col for col in available_columns
                    if col != "sample_id"
                ]

                upsert_records(
                    connection,
                    immuno_table,
                    immuno_records,
                    conflict_columns=["sample_id"],
                    update_columns=update_columns
                )


            # ------------------------------------------
            # PK results
            # ------------------------------------------

            elif assay_type == "PK":

                if (
                    "concentration_ng_ml" in results.columns
                    and "concentration" not in results.columns
                ):

                    results = results.rename(
                        columns={
                            "concentration_ng_ml": "concentration"
                        }
                    )

                pk_columns = [
                    "sample_id",
                    "timepoint_hr",
                    "concentration",
                    "blq_flag"
                ]

                missing_columns = (
                    set(pk_columns) - set(results.columns)
                )

                if missing_columns:
                    raise DatabaseLoadError(
                        f"Missing PK columns: {sorted(missing_columns)}"
                    )

                results = results[pk_columns]

                pk_records = dataframe_to_records(results)

                upsert_records(
                    connection,
                    pk_table,
                    pk_records,
                    conflict_columns=[
                        "sample_id",
                        "timepoint_hr"
                    ],
                    update_columns=[
                        "concentration",
                        "blq_flag"
                    ]
                )

    print("Database loading completed successfully.")


# --------------------------------------------------
# Standalone execution
# --------------------------------------------------

if __name__ == "__main__":

    from src.ingestion import ingest_all
    from src.standardisation import standardise_data
    from src.qc import run_qc

    raw_data = ingest_all()

    clean_data = standardise_data(raw_data)

    qc_results = run_qc(clean_data)

    if not qc_results["passed"]:
        raise DatabaseLoadError(
            "QC failed. Database loading cancelled."
        )

    load_data(clean_data)
