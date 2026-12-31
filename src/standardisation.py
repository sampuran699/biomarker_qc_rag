
import pandas as pd


class StandardisationError(Exception):
    """Raised when data cannot be standardised safely."""
    pass


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def validate_required_columns(df, required_columns, dataframe_name):
    """Ensure a DataFrame contains all required columns."""

    missing_columns = set(required_columns) - set(df.columns)

    if missing_columns:
        raise StandardisationError(
            f"Missing columns in {dataframe_name}: "
            f"{sorted(missing_columns)}"
        )

    return df

def clean_text(df, columns):
    """Remove leading/trailing whitespace from text columns."""

    for column in columns:
        df[column] = df[column].astype("string").str.strip()
        df[column] = df[column].replace("", pd.NA)

    return df


def validate_nonblank(df, columns, dataframe_name):
    """Ensure required identifier/text columns contain no missing values."""

    for column in columns:
        if df[column].isna().any():
            raise StandardisationError(
                f"Missing or blank values found in "
                f"'{column}' in {dataframe_name}."
            )

    return df


def standardise_category(series, allowed_values, column_name):
    """
    Standardise categorical values without silently accepting
    unexpected categories.
    """

    lookup = {
        value.lower(): value
        for value in allowed_values
    }

    cleaned = series.astype("string").str.strip().str.lower()
    standardised = cleaned.map(lookup)

    invalid_mask = cleaned.notna() & standardised.isna()

    if invalid_mask.any():
        invalid_values = cleaned[invalid_mask].unique().tolist()

        raise StandardisationError(
            f"Unexpected values in '{column_name}': "
            f"{invalid_values}"
        )

    return standardised.astype("string")


def convert_numeric(df, columns):
    """Convert specified columns to numeric types."""

    for column in columns:

        original = df[column]

        converted = pd.to_numeric(
            original,
            errors="coerce"
        )

        invalid_mask = original.notna() & converted.isna()

        if invalid_mask.any():
            invalid_values = original[invalid_mask].unique().tolist()

            raise StandardisationError(
                f"Non-numeric values in '{column}': "
                f"{invalid_values}"
            )

        df[column] = converted.astype("Float64")

    return df


def convert_date(series, column_name):
    """Convert dates to pandas datetime format."""

    original = series.astype("string").str.strip()
    original = original.replace("", pd.NA)

    converted = pd.to_datetime(
        original,
        format="%Y-%m-%d",
        errors="coerce"
    )

    invalid_mask = original.notna() & converted.isna()

    if invalid_mask.any():
        invalid_values = original[invalid_mask].unique().tolist()

        raise StandardisationError(
            f"Invalid dates in '{column_name}': "
            f"{invalid_values}"
        )

    return converted


def convert_time(series, column_name):
    """Convert time values into a consistent HH:MM:SS format."""

    from datetime import datetime

    accepted_formats = [
        "%H:%M:%S",
        "%H:%M",
    ]

    converted_values = []

    for value in series:

        if pd.isna(value):
            converted_values.append(pd.NA)
            continue

        value = str(value).strip()
        parsed_time = None

        for fmt in accepted_formats:
            try:
                parsed_time = datetime.strptime(value, fmt).time()
                break
            except ValueError:
                continue

        if parsed_time is None:
            raise StandardisationError(
                f"Invalid time '{value}' in '{column_name}'"
            )

        converted_values.append(
            parsed_time.strftime("%H:%M:%S")
        )

    return pd.Series(
        converted_values,
        index=series.index,
        dtype="string"
    )


# --------------------------------------------------
# Study metadata
# --------------------------------------------------

def standardise_studies(studies):

    validate_required_columns(
        studies,
        ["study_id", "study_name"],
        "study metadata"
    )

    df = studies.copy(deep=True)

    

    df = clean_text(
        df,
        ["study_id", "study_name"]
    )

    df = validate_nonblank(
        df,
        ["study_id", "study_name"],
        "study metadata"
    )

    if df["study_id"].duplicated().any():
        raise StandardisationError(
            "Duplicate study IDs found."
        )

    return df


# --------------------------------------------------
# Subject metadata
# --------------------------------------------------

def standardise_subjects(subjects):

    validate_required_columns(
        subjects,
        ["subject_id", "study_id", "age", "sex"],
        "subject metadata"
)

    df = subjects.copy(deep=True)

    df = clean_text(
        df,
        ["subject_id", "study_id", "sex"]
    )

    df = validate_nonblank(
        df,
        ["subject_id", "study_id"],
        "subject metadata"
    )

    if df["subject_id"].duplicated().any():
        raise StandardisationError(
            "Duplicate subject IDs found."
        )

    df["sex"] = standardise_category(
        df["sex"],
        ["M", "F"],
        "sex"
    )

    age = pd.to_numeric(df["age"], errors="coerce")

    invalid_age = df["age"].notna() & age.isna()

    if invalid_age.any():
        raise StandardisationError(
            "Invalid non-numeric values found in age."
        )

    if age.dropna().mod(1).ne(0).any():
        raise StandardisationError(
            "Age contains non-integer values."
        )

    df["age"] = age.astype("Int64")

    return df


# --------------------------------------------------
# Sample metadata
# --------------------------------------------------

def standardise_samples(samples):

    validate_required_columns(
        samples,
        ["sample_id", "subject_id", "visit", "date_drawn", "time_drawn"],
        "sample metadata"
    )

    df = samples.copy(deep=True)

    df = clean_text(
        df,
        ["sample_id", "subject_id", "visit"]
    )

    df = validate_nonblank(
        df,
        ["sample_id", "subject_id"],
        "sample metadata"
    )

    if df["sample_id"].duplicated().any():
        raise StandardisationError(
            "Duplicate sample IDs found."
        )

    # Normalise visit formatting
    df["visit"] = (
        df["visit"]
        .str.replace(r"\s+", "_", regex=True)
        .str.lower()
    )

    visit_lookup = {
        "screening": "Screening",
        "baseline": "Baseline",
        "week_4": "Week_4",
        "week_8": "Week_8",
        "week_12": "Week_12",
    }

    invalid_visits = (
        df["visit"].notna()
        & ~df["visit"].isin(visit_lookup)
    )

    if invalid_visits.any():
        raise StandardisationError(
            f"Unexpected visit values: "
            f"{df.loc[invalid_visits, 'visit'].unique().tolist()}"
        )

    df["visit"] = df["visit"].map(visit_lookup).astype("string")

    df["date_drawn"] = convert_date(
        df["date_drawn"],
        "date_drawn"
    )

    df["time_drawn"] = convert_time(
        df["time_drawn"],
        "time_drawn"
    )

    return df


# --------------------------------------------------
# ADA, TAB and NAB results
# --------------------------------------------------

def standardise_immunogenicity_results(results, assay_type):

    required_columns = [
        "sample_id",
        "screening",
        "confirmatory",
        "titer"
    ]

    if assay_type == "NAB":
        required_columns.append("inhibition_percent")

    validate_required_columns(
        results,
        required_columns,
        f"{assay_type} results"
    )

    df = results.copy(deep=True)

    text_columns = [
        "sample_id",
        "screening",
        "confirmatory",
    ]

    df = clean_text(df, text_columns)

    df = validate_nonblank(
        df,
        ["sample_id"],
        f"{assay_type} results"
    )

    for column in ["screening", "confirmatory"]:

        df[column] = standardise_category(
            df[column],
            ["Positive", "Negative"],
            column
        )

    df = convert_numeric(df, ["titer"])

    if assay_type == "NAB":
        df = convert_numeric(
            df,
            ["inhibition_percent"]
        )

    return df


# --------------------------------------------------
# PK results
# --------------------------------------------------

def standardise_pk_results(results):

    validate_required_columns(
        results,
        [
            "sample_id",
            "blq_flag",
            "timepoint_hr",
            "concentration_ng_ml"
        ],
        "PK results"
    )

    df = results.copy(deep=True)

    df = clean_text(
        df,
        ["sample_id", "blq_flag"]
    )

    df = validate_nonblank(
        df,
        ["sample_id"],
        "PK results"
    )

    df = convert_numeric(
        df,
        ["timepoint_hr", "concentration_ng_ml"]
    )

    df["blq_flag"] = standardise_category(
        df["blq_flag"],
        ["Y", "N"],
        "blq_flag"
    )

    return df


# --------------------------------------------------
# Main standardisation function
# --------------------------------------------------

def standardise_data(data):
    """
    Standardise all DataFrames returned by ingest_all().

    Returns a new dictionary with the same structure.
    Original ingested DataFrames are not modified.
    """

    # Validate overall input structure
    if not isinstance(data, dict):
        raise StandardisationError(
            "Input data must be a dictionary."
        )

    required_keys = {
        "studies",
        "subjects",
        "assays"
    }

    missing_keys = required_keys - set(data.keys())

    if missing_keys:
        raise StandardisationError(
            f"Missing input data sections: {sorted(missing_keys)}"
        )

    if not isinstance(data["studies"], pd.DataFrame):
        raise StandardisationError(
            "Studies data must be a DataFrame."
        )

    if not isinstance(data["subjects"], pd.DataFrame):
        raise StandardisationError(
            "Subjects data must be a DataFrame."
        )

    if not isinstance(data["assays"], dict):
        raise StandardisationError(
            "Assays data must be a dictionary."
        )

    # Validate study columns
    required_study_columns = {
        "study_id",
        "study_name"
    }

    missing_columns = (
        required_study_columns - set(data["studies"].columns)
    )

    if missing_columns:
        raise StandardisationError(
            f"Missing study columns: {sorted(missing_columns)}"
        )

    # Validate subject columns
    required_subject_columns = {
        "subject_id",
        "study_id",
        "age",
        "sex"
    }

    missing_columns = (
        required_subject_columns - set(data["subjects"].columns)
    )

    if missing_columns:
        raise StandardisationError(
            f"Missing subject columns: {sorted(missing_columns)}"
        )

    standardised = {}

    # Standardise study metadata
    standardised["studies"] = standardise_studies(
        data["studies"]
    )

    # Standardise subject metadata
    standardised["subjects"] = standardise_subjects(
        data["subjects"]
    )

    # Validate subject-study relationships
    valid_study_ids = set(
        standardised["studies"]["study_id"].dropna()
    )

    subject_study_ids = set(
        standardised["subjects"]["study_id"].dropna()
    )

    unknown_study_ids = subject_study_ids - valid_study_ids

    if unknown_study_ids:
        raise StandardisationError(
            f"Subjects reference unknown study IDs: "
            f"{sorted(unknown_study_ids)}"
        )

    standardised["assays"] = {}

    # Standardise each assay
    for assay_type, assay_data in data["assays"].items():

        assay_type = str(assay_type).upper()

        if assay_type not in {"ADA", "TAB", "NAB", "PK"}:
            raise StandardisationError(
                f"Unsupported assay: {assay_type}"
            )

        if not isinstance(assay_data, dict):
            raise StandardisationError(
                f"Invalid data structure for assay: {assay_type}"
            )

        if "samples" not in assay_data or "results" not in assay_data:
            raise StandardisationError(
                f"Missing samples or results for assay: {assay_type}"
            )

        if not isinstance(assay_data["samples"], pd.DataFrame):
            raise StandardisationError(
                f"Samples for {assay_type} must be a DataFrame."
            )

        if not isinstance(assay_data["results"], pd.DataFrame):
            raise StandardisationError(
                f"Results for {assay_type} must be a DataFrame."
            )

        # Standardise sample metadata
        samples = standardise_samples(
            assay_data["samples"]
        )

        # Validate sample-subject relationships
        valid_subject_ids = set(
            standardised["subjects"]["subject_id"]
        )

        sample_subject_ids = set(
            samples["subject_id"]
        )

        unknown_subject_ids = sample_subject_ids - valid_subject_ids

        if unknown_subject_ids:
            raise StandardisationError(
                f"{assay_type} samples reference unknown subjects: "
                f"{sorted(unknown_subject_ids)}"
            )

        # Standardise assay results
        results = assay_data["results"].copy(deep=True)

        if assay_type in {"ADA", "TAB", "NAB"}:

            results = standardise_immunogenicity_results(
                results,
                assay_type
            )

        elif assay_type == "PK":

            results = standardise_pk_results(results)

        # Validate result-sample relationships
        valid_sample_ids = set(samples["sample_id"])
        result_sample_ids = set(results["sample_id"])

        unknown_sample_ids = result_sample_ids - valid_sample_ids

        if unknown_sample_ids:
            raise StandardisationError(
                f"{assay_type} results reference unknown samples: "
                f"{sorted(unknown_sample_ids)}"
            )

        standardised["assays"][assay_type] = {
            "samples": samples,
            "results": results
        }

    print("Standardisation completed successfully.")

    return standardised
