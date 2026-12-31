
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
    """Validate input structure and required columns before DB loading."""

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

    studies = data["studies"]
    subjects = data["subjects"]
    assays = data["assays"]

    # ----------------------------------------------
    # Study metadata validation
    # ----------------------------------------------

    required_study_columns = {
        "study_id",
        "study_name"
    }

    missing = required_study_columns - set(studies.columns)

    if missing:
        raise DatabaseLoadError(
            f"Missing study columns: {sorted(missing)}"
        )

    if studies["study_id"].isna().any():
        raise DatabaseLoadError(
            "Study metadata contains missing study IDs."
        )

    if studies["study_id"].duplicated().any():
        raise DatabaseLoadError(
            "Duplicate study IDs found."
        )

    # ----------------------------------------------
    # Subject metadata validation
    # ----------------------------------------------

    required_subject_columns = {
        "subject_id",
        "study_id",
        "age",
        "sex"
    }

    missing = required_subject_columns - set(subjects.columns)

    if missing:
        raise DatabaseLoadError(
            f"Missing subject columns: {sorted(missing)}"
        )

    if subjects["subject_id"].isna().any():
        raise DatabaseLoadError(
            "Subject metadata contains missing subject IDs."
        )

    if subjects["subject_id"].duplicated().any():
        raise DatabaseLoadError(
            "Duplicate subject IDs found."
        )

    valid_study_ids = set(studies["study_id"])

    subject_study_ids = set(subjects["study_id"])

    unknown_studies = subject_study_ids - valid_study_ids

    if unknown_studies:
        raise DatabaseLoadError(
            f"Subjects reference unknown studies: "
            f"{sorted(unknown_studies)}"
        )

    # ----------------------------------------------
    # Assay validation
    # ----------------------------------------------

    supported_assays = {"ADA", "TAB", "NAB", "PK"}

    for assay_type, assay_data in assays.items():

        assay_type = str(assay_type).upper()

        if assay_type not in supported_assays:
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

        samples = assay_data["samples"]
        results = assay_data["results"]

        if not isinstance(samples, pd.DataFrame):
            raise DatabaseLoadError(
                f"Samples for {assay_type} must be a DataFrame."
            )

        if not isinstance(results, pd.DataFrame):
            raise DatabaseLoadError(
                f"Results for {assay_type} must be a DataFrame."
            )

        # Required result columns

        if assay_type in {"ADA", "TAB", "NAB"}:

            required_columns = {
                "sample_id",
                "screening",
                "confirmatory",
                "titer"
            }

            if assay_type == "NAB":
                required_columns.add("inhibition_percent")

        else:

            required_columns = {
                "sample_id",
                "timepoint_hr",
                "concentration",
                "blq_flag"
            }

            # Support the alternative concentration column name
            if (
                "concentration_ng_ml" in results.columns
                and "concentration" not in results.columns
            ):
                required_columns.remove("concentration")
                required_columns.add("concentration_ng_ml")

        missing_columns = required_columns - set(results.columns)

        if missing_columns:

            error_type = (
                "Missing PK columns"
                if assay_type == "PK"
                else "Missing immunogenicity columns"
            )

            raise DatabaseLoadError(
                f"{error_type} for {assay_type}: "
                f"{sorted(missing_columns)}"
            )


def upsert_records(
    connection,
    table,
    records,
    conflict_columns,
    update_columns=None
):
    """Insert records or update existing records on conflict."""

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
    """Load validated biomarker data into PostgreSQL."""

    # Validate everything before database operations
    validate_input(data)

    studies = data["studies"]
    subjects = data["subjects"]
    assays = data["assays"]

    # ----------------------------------------------
    # Reflect database tables
    # ----------------------------------------------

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

    # ----------------------------------------------
    # Prepare metadata records
    # ----------------------------------------------

    study_records = dataframe_to_records(studies)

    subject_records = dataframe_to_records(subjects)

    # ----------------------------------------------
    # Load everything in one transaction
    # ----------------------------------------------

    with engine.begin() as connection:

        # ------------------------------------------
        # Study metadata
        # ------------------------------------------

        upsert_records(
            connection,
            studies_table,
            study_records,
            conflict_columns=["study_id"],
            update_columns=["study_name"]
        )

        # ------------------------------------------
        # Subject metadata
        # ------------------------------------------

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

        # ------------------------------------------
        # Assay data
        # ------------------------------------------

        for assay_type, assay_data in assays.items():

            assay_type = str(assay_type).upper()

            # Work on copies to preserve original input
            samples = assay_data["samples"].copy(deep=True)
            results = assay_data["results"].copy(deep=True)

            # --------------------------------------
            # Sample metadata
            # --------------------------------------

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

            # --------------------------------------
            # Immunogenicity results: ADA, TAB, NAB
            # --------------------------------------

            if assay_type in {"ADA", "TAB", "NAB"}:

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

            # --------------------------------------
            # PK results
            # --------------------------------------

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
