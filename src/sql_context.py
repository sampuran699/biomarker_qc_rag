
from sqlalchemy import text

from src.database import engine
from src.sql_qc import run_sql_qc


def get_qc_summary():
    """
    Retrieve the latest consolidated SQL QC report.
    """

    qc_results = run_sql_qc()

    return qc_results["summary"].to_dict(
        orient="records"
    )


def get_repeated_pk_details():
    """
    Retrieve actual repeated PK subject, visit
    and timepoint combinations from PostgreSQL.
    """

    query = text("""
        SELECT
            s.subject_id,
            s.visit,
            p.timepoint_hr,
            COUNT(*) AS record_count,
            ARRAY_AGG(
                p.sample_id ORDER BY p.sample_id
            ) AS sample_ids

        FROM pk_results p

        JOIN samples s
            ON p.sample_id = s.sample_id

        GROUP BY
            s.subject_id,
            s.visit,
            p.timepoint_hr

        HAVING COUNT(*) > 1

        ORDER BY
            s.subject_id,
            s.visit,
            p.timepoint_hr;
    """)

    with engine.connect() as connection:

        results = connection.execute(query).mappings().all()

    return [
        dict(row)
        for row in results
    ]


def get_live_sql_context():
    """
    Collect live QC summary and repeated PK details.
    """

    return {
        "qc_summary": get_qc_summary(),
        "repeated_pk_details": get_repeated_pk_details()
    }


if __name__ == "__main__":

    print("Retrieving live SQL QC information...")

    context = get_live_sql_context()

    print("\n" + "=" * 70)
    print("CONSOLIDATED QC SUMMARY")
    print("=" * 70)

    for item in context["qc_summary"]:

        print(
            f"{item['check_name']} | "
            f"{item['severity']} | "
            f"Findings: {item['finding_count']} | "
            f"Status: {item['status']}"
        )

    print("\n" + "=" * 70)
    print("REPEATED PK DETAILS")
    print("=" * 70)

    for item in context["repeated_pk_details"]:

        print(
            f"\nSubject: {item['subject_id']}"
            f"\nVisit: {item['visit']}"
            f"\nTimepoint: {item['timepoint_hr']} hr"
            f"\nRecords: {item['record_count']}"
            f"\nSample IDs: {item['sample_ids']}"
        )

    print("\nSQL context retrieval completed.")
