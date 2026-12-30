
import pandas as pd


class StandardisationError(Exception):
    """Raised when data cannot be standardised safely."""
    pass


# --------------------------------------------------
# Helper functions
# --------------------------------------------------

def clean_text(df, columns):
    """Remove leading/trailing whitespace from text columns."""

    for column in columns:
        df[column] = df[column].astype("string").str.strip()

        # Convert empty strings to proper missing values
        df[column] = df[column].replace("", pd.NA)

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
    """
    Convert specified columns to numeric types.

    Missing values are preserved.
    Invalid non-empty values raise an error.
    """

    for column in columns:

        original = df[column]

        converted = pd.to_numeric(
            original,
            errors="coerce"
        )

        invalid_mask = original.notna() & converted.isna()

        if invalid_mask.any():
            invalid_values = (
                original[invalid_mask].unique().tolist()
            )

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
# Subject metadata
# --------------------------------------------------

def standardise_subjects(subjects):

    df = subjects.copy(deep=True)

    df = clean_text(
        df,
        ["subject_id", "study_id", "sex"]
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

    df = samples.copy(deep=True)

    df = clean_text(
        df,
        ["sample_id", "subject_id", "visit"]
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

    df = results.copy(deep=True)

    text_columns = [
        "sample_id",
        "screening",
        "confirmatory",
    ]

    df = clean_text(df, text_columns)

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

    df = results.copy(deep=True)

    df = clean_text(
        df,
        ["sample_id", "blq_flag"]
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

    if "subjects" not in data:
        raise StandardisationError(
            "Missing subjects data."
        )

    if "assays" not in data:
        raise StandardisationError(
            "Missing assays data."
        )

    if not isinstance(data["subjects"], pd.DataFrame):
        raise StandardisationError(
            "Subjects data must be a DataFrame."
        )

    if not isinstance(data["assays"], dict):
        raise StandardisationError(
            "Assays data must be a dictionary."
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

    # Standardise subject metadata
    standardised["subjects"] = standardise_subjects(
        data["subjects"]
    )

    standardised["assays"] = {}

    # Standardise each assay
    for assay_type, assay_data in data["assays"].items():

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

        # Standardise assay results
        results = assay_data["results"].copy(deep=True)

        if assay_type in {"ADA", "TAB", "NAB"}:

            results = standardise_immunogenicity_results(
                results,
                assay_type
            )

        elif assay_type == "PK":

            results = standardise_pk_results(results)

        else:
            raise StandardisationError(
                f"Unsupported assay: {assay_type}"
            )

        standardised["assays"][assay_type] = {
            "samples": samples,
            "results": results
        }

    print("Standardisation completed successfully.")

    return standardised
