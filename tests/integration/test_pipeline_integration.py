
import os

import pytest
from sqlalchemy import text

from src.database import engine
from src.ingestion import ingest_all
from src.standardisation import standardise_data
from src.qc import run_qc
from src.database_loader import load_data
from src.sql_qc import run_sql_qc


def test_end_to_end_biomarker_pipeline():

    # Safety check: never run this test against the development DB.
    assert os.getenv("DB_NAME") == "biomarker_test_db"
    assert engine.url.database == "biomarker_test_db"

    # Start with a clean, isolated test database.
    with engine.begin() as connection:
        connection.execute(text("""
            TRUNCATE TABLE
                pk_results,
                immunogenicity_results,
                samples,
                subjects,
                studies
            RESTART IDENTITY CASCADE
        """))

    # 1. Ingestion
    raw_data = ingest_all()

    assert not raw_data["studies"].empty
    assert not raw_data["subjects"].empty
    assert set(raw_data["assays"]) == {"ADA", "TAB", "NAB", "PK"}

    # Capture expected record counts before loading.
    expected_studies = len(raw_data["studies"])
    expected_subjects = len(raw_data["subjects"])

    expected_samples = sum(
        len(assay["samples"])
        for assay in raw_data["assays"].values()
    )

    expected_immuno_results = sum(
        len(assay["results"])
        for assay_type, assay in raw_data["assays"].items()
        if assay_type in {"ADA", "TAB", "NAB"}
    )

    expected_pk_results = len(
        raw_data["assays"]["PK"]["results"]
    )

    # 2. Standardisation
    clean_data = standardise_data(raw_data)

    assert clean_data is not raw_data
    assert set(clean_data["assays"]) == {"ADA", "TAB", "NAB", "PK"}

    # 3. Python QC
    python_qc = run_qc(clean_data)

    assert python_qc["passed"], (
        "Python QC failed:\n"
        f"{python_qc['issues'].to_string(index=False)}"
    )

    # 4. PostgreSQL loading
    load_data(clean_data)

    # 5. Verify persisted record counts.
    with engine.connect() as connection:

        actual_counts = {}

        for table in [
            "studies",
            "subjects",
            "samples",
            "immunogenicity_results",
            "pk_results",
        ]:
            actual_counts[table] = connection.execute(
                text(f"SELECT COUNT(*) FROM {table}")
            ).scalar_one()

    assert actual_counts == {
        "studies": expected_studies,
        "subjects": expected_subjects,
        "samples": expected_samples,
        "immunogenicity_results": expected_immuno_results,
        "pk_results": expected_pk_results,
    }

    # 6. SQL QC
    sql_qc = run_sql_qc()

    assert sql_qc["passed"], (
        "SQL QC failed:\n"
        f"{sql_qc['errors'].to_string(index=False)}"
    )

    assert len(sql_qc["summary"]) == 9
    assert sql_qc["errors"].empty
