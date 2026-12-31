
from pathlib import Path
import pandas as pd


# Project configuration
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_DIR = PROJECT_ROOT / "input"

SUPPORTED_ASSAYS = {"ADA", "TAB", "NAB", "PK"}


# Expected columns in each input file
STUDY_COLUMNS = {
    "study_id",
    "study_name",
}

SUBJECT_COLUMNS = {
    "subject_id",
    "study_id",
    "age",
    "sex",
}

SAMPLE_COLUMNS = {
    "sample_id",
    "subject_id",
    "visit",
    "date_drawn",
    "time_drawn",
}

ASSAY_COLUMNS = {
    "ADA": {
        "sample_id",
        "screening",
        "confirmatory",
        "titer",
    },
    "TAB": {
        "sample_id",
        "screening",
        "confirmatory",
        "titer",
    },
    "NAB": {
        "sample_id",
        "screening",
        "confirmatory",
        "titer",
        "inhibition_percent",
    },
    "PK": {
        "sample_id",
        "timepoint_hr",
        "concentration_ng_ml",
        "blq_flag",
    },
}


class IngestionError(Exception):
    """Raised when input files cannot be ingested correctly."""
    pass


def read_input_file(file_path):
    """Read a CSV file and normalise column-name whitespace."""

    try:
        df = pd.read_csv(file_path)

    except FileNotFoundError:
        raise IngestionError(f"File not found: {file_path}")

    except pd.errors.EmptyDataError:
        raise IngestionError(f"File is empty: {file_path}")

    except pd.errors.ParserError as error:
        raise IngestionError(
            f"Could not parse CSV file {file_path}: {error}"
        )

    df.columns = df.columns.str.strip()

    if df.empty:
        raise IngestionError(
            f"File contains no data rows: {file_path}"
        )

    return df


def validate_columns(df, required_columns, file_path):
    """Check that all required columns are present."""

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise IngestionError(
            f"{file_path} is missing columns: "
            f"{sorted(missing_columns)}"
        )


def validate_identifiers(df, column, file_path, unique=False):
    """Check identifier columns for missing or duplicate values."""

    if df[column].isna().any():
        raise IngestionError(
            f"Missing values found in '{column}' in {file_path}"
        )

    df[column] = df[column].astype("string").str.strip()

    if (df[column] == "").any():
        raise IngestionError(
            f"Blank identifiers found in '{column}' in {file_path}"
        )

    if unique and df[column].duplicated().any():
        raise IngestionError(
            f"Duplicate values found in '{column}' in {file_path}"
        )



def find_results_file(results_dir, assay_type):
    """Locate the assay results CSV, case-insensitively."""

    expected_name = f"{assay_type}_results.csv".lower()

    matching_files = [
        file
        for file in results_dir.iterdir()
        if file.is_file() and file.name.lower() == expected_name
    ]

    if len(matching_files) == 0:
        raise IngestionError(
            f"Results file '{assay_type}_results.csv' "
            f"not found in {results_dir}"
        )

    if len(matching_files) > 1:
        raise IngestionError(
            f"Multiple matching results files found in {results_dir}"
        )

    return matching_files[0]



def load_study_metadata(input_dir):
    """Load and validate common study metadata."""

    file_path = input_dir / "study_metadata.csv"

    studies = read_input_file(file_path)

    validate_columns(studies, STUDY_COLUMNS, file_path)

    validate_identifiers(
        studies,
        "study_id",
        file_path,
        unique=True
    )

    if studies["study_name"].isna().any():
        raise IngestionError(
            f"Missing study names found in {file_path}"
        )

    studies["study_name"] = (
        studies["study_name"]
        .astype("string")
        .str.strip()
    )

    if (studies["study_name"] == "").any():
        raise IngestionError(
            f"Blank study names found in {file_path}"
        )

    return studies


def load_subject_metadata(input_dir, studies):
    """Load subjects and validate their study relationships."""

    file_path = input_dir / "subject_metadata.csv"

    subjects = read_input_file(file_path)

    validate_columns(subjects, SUBJECT_COLUMNS, file_path)

    validate_identifiers(
        subjects,
        "subject_id",
        file_path,
        unique=True
    )

    validate_identifiers(
        subjects,
        "study_id",
        file_path
    )

    known_studies = set(studies["study_id"])
    subject_studies = set(subjects["study_id"])

    unknown_studies = subject_studies - known_studies

    if unknown_studies:
        raise IngestionError(
            "Subject metadata contains unknown study IDs: "
            f"{list(unknown_studies)[:5]}"
        )

    return subjects


def load_assay_data(assay_type, input_dir, subjects):
    """Load and validate metadata and results for one assay."""

    assay_type = assay_type.upper()

    if assay_type not in SUPPORTED_ASSAYS:
        raise IngestionError(
            f"Unsupported assay type: {assay_type}. "
            f"Supported assays: {sorted(SUPPORTED_ASSAYS)}"
        )

    assay_dir = input_dir / assay_type

    metadata_file = assay_dir / "metadata" / "sample_metadata.csv"
    results_dir = assay_dir / "results"

    if not metadata_file.parent.is_dir():
        raise IngestionError(
            f"Metadata directory not found: {metadata_file.parent}"
        )

    if not results_dir.is_dir():
        raise IngestionError(
            f"Results directory not found: {results_dir}"
        )

    samples = read_input_file(metadata_file)

    results_file = find_results_file(results_dir, assay_type)
    results = read_input_file(results_file)

    validate_columns(samples, SAMPLE_COLUMNS, metadata_file)

    validate_columns(
        results,
        ASSAY_COLUMNS[assay_type],
        results_file
    )

    validate_identifiers(
        samples, "sample_id", metadata_file, unique=True
    )

    validate_identifiers(
        samples, "subject_id", metadata_file
    )

    validate_identifiers(
        results, "sample_id", results_file
    )

    # Check subject relationships
    known_subjects = set(subjects["subject_id"])
    sample_subjects = set(samples["subject_id"])

    unknown_subjects = sample_subjects - known_subjects

    if unknown_subjects:
        raise IngestionError(
            f"{assay_type}: sample metadata contains "
            f"unknown subject IDs: {list(unknown_subjects)[:5]}"
        )

    # Check sample relationships
    known_samples = set(samples["sample_id"])
    result_samples = set(results["sample_id"])

    unknown_samples = result_samples - known_samples

    if unknown_samples:
        raise IngestionError(
            f"{assay_type}: results contain sample IDs "
            f"not present in sample metadata: "
            f"{list(unknown_samples)[:5]}"
        )

    return {
        "samples": samples,
        "results": results,
    }


def ingest_all(input_dir=DEFAULT_INPUT_DIR, assay_types=None):
    """
    Ingest study metadata, subject metadata and assay datasets.

    Returns:
        {
            "studies": DataFrame,
            "subjects": DataFrame,
            "assays": {...}
        }
    """

    input_dir = Path(input_dir)

    if not input_dir.is_dir():
        raise IngestionError(
            f"Input directory not found: {input_dir}"
        )

    if assay_types is None:
        assay_types = sorted(SUPPORTED_ASSAYS)
    else:
        assay_types = [
            assay.upper().strip()
            for assay in assay_types
        ]

    if len(assay_types) != len(set(assay_types)):
        raise IngestionError(
            "Duplicate assay types were requested."
        )

    unsupported = set(assay_types) - SUPPORTED_ASSAYS

    if unsupported:
        raise IngestionError(
            f"Unsupported assay types: {sorted(unsupported)}"
        )

    # Load studies first
    studies = load_study_metadata(input_dir)

    # Then subjects
    subjects = load_subject_metadata(
        input_dir,
        studies
    )

    # Finally assay datasets
    assay_data = {}

    for assay in assay_types:

        assay_data[assay] = load_assay_data(
            assay_type=assay,
            input_dir=input_dir,
            subjects=subjects
        )

    print("Ingestion completed successfully.")
    print(f"Studies loaded: {len(studies)}")
    print(f"Subjects loaded: {len(subjects)}")

    for assay, data in assay_data.items():

        print(
            f"{assay}: "
            f"{len(data['samples'])} samples, "
            f"{len(data['results'])} result rows"
        )

    return {
        "studies": studies,
        "subjects": subjects,
        "assays": assay_data,
    }


if __name__ == "__main__":

    try:
        data = ingest_all()

        studies_df = data["studies"]
        subjects_df = data["subjects"]

        ada_samples_df = data["assays"]["ADA"]["samples"]
        ada_results_df = data["assays"]["ADA"]["results"]

    except IngestionError as error:
        print(f"Ingestion failed: {error}")
