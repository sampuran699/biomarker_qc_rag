
import json
import os

from dotenv import load_dotenv
from google import genai
import time
from google.genai import errors

from src.embedding_generator import load_embedding_model
from src.retriever import retrieve_relevant_chunks
from src.sql_queries import run_investigation_query


load_dotenv()

MODEL_NAME = "gemini-3.5-flash-lite"

# Only these predefined queries can be selected.
AVAILABLE_QUERIES = [
    "qc_summary",
    "repeated_pk",
    "invalid_pk",
    "missing_assay_results",
    "immunogenicity_summary",
    "pipeline_history",
]


def create_gemini_client():
    """Create a Gemini API client."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY not found in .env")

    return genai.Client(api_key=api_key)


def generate_answer(prompt, client=None, model_name=MODEL_NAME):
    """Send a prompt to Gemini with retry handling."""

    if client is None:
        client = create_gemini_client()

    max_attempts = 3

    for attempt in range(1, max_attempts + 1):

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt
            )

            return response.text

        except errors.ServerError as error:

            if attempt == max_attempts:
                return (
                    "Gemini is temporarily unavailable after "
                    f"{max_attempts} attempts. "
                    f"API error: {error}"
                )

            wait_time = attempt * 5

            print(
                f"Gemini server error. Retrying in "
                f"{wait_time} seconds..."
            )

            time.sleep(wait_time)

        except errors.ClientError as error:
            return f"Gemini client/API error: {error}"



def select_investigation_query(
    question,
    client=None,
    model_name=MODEL_NAME
):
    """
    Select a predefined SQL investigation query.

    Retries temporary server errors up to three times.
    Returns None for invalid responses or client/API errors.
    """

    if client is None:
        client = create_gemini_client()

    query_list = ", ".join(AVAILABLE_QUERIES)

    prompt = f"""
You are selecting a predefined database investigation query.

User question:
{question}

Available queries:
{query_list}

Instructions:
- Select the single most relevant query.
- Return only its exact name from the available list.
- If no database investigation is necessary, return none.
- Do not generate SQL.
- Do not return explanations or additional text.

Examples:

Question: Which QC checks failed?
Answer: qc_summary

Question: Show repeated PK subject and timepoint combinations.
Answer: repeated_pk

Question: Are there invalid PK records?
Answer: invalid_pk

Question: Are any assay results missing?
Answer: missing_assay_results

Question: Show screening and confirmatory results by assay.
Answer: immunogenicity_summary

Question: How many times has the pipeline run?
Answer: pipeline_history

Question: Explain what a screening assay is.
Answer: none

Return only one query name or none.
"""

    max_attempts = 3

    for attempt in range(1, max_attempts + 1):

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt
            )

            if not response.text:
                return None

            selected_query = response.text.strip().lower()

            if selected_query not in AVAILABLE_QUERIES:
                return None

            return selected_query

        except errors.ServerError as error:

            if attempt == max_attempts:
                print(
                    "Gemini query selection unavailable after "
                    f"{max_attempts} attempts: {error}"
                )
                return None

            wait_time = attempt * 5

            print(
                f"Gemini server error. Retrying in "
                f"{wait_time} seconds..."
            )

            time.sleep(wait_time)

        except errors.ClientError:
            return None

    return None



def build_rag_prompt(
    question,
    retrieved_chunks,
    sql_context,
    selected_query=None
):
    """Build a focused prompt using documentation and live SQL results."""

    documentation = "\n\n".join(
        [
            f"Source: {chunk.get('source', 'Unknown')}\n"
            f"Section: {chunk.get('section', 'Unknown')}\n"
            f"Content: {chunk.get('content', '')}"
            for chunk in retrieved_chunks
        ]
    )

    database_results = json.dumps(
        sql_context,
        indent=2,
        default=str
    )

    query_instructions = {
        "qc_summary": """
Focus on the overall QC status.
Report the number of checks, passed checks, errors and warnings.
Identify which checks generated findings.
Do not discuss unrelated assay statistics.
""",

        "repeated_pk": """
Focus exclusively on repeated PK subject, visit and timepoint
combinations returned by the database.
List the subject IDs, visits, timepoints, record counts and sample IDs.
Explain why these combinations are warnings.
Do not describe them as confirmed duplicate records.
""",

        "invalid_pk": """
Explain the Invalid PK Values QC rule using these exact
conditions from the implemented SQL QC logic:

1. timepoint_hr < 0
2. concentration < 0, when populated
3. blq_flag NOT IN ('Y', 'N')

These checks have ERROR severity.

The live database query returned the actual records violating
these conditions. Report the returned record count.

If zero records are returned, explicitly state that no records
violating these three conditions were detected.

Explain each validation condition briefly:
- Negative timepoints are invalid.
- Negative populated concentrations are invalid.
- BLQ flags must be either Y or N.

Do not confuse this check with:
- Missing assay results.
- Repeated PK subject/visit/timepoint combinations.
- Other QC rules.

Do not claim that these conditions establish clinical validity
or biological plausibility.
""",

        "missing_assay_results": """
Focus exclusively on samples missing their required assay results.
Report the number of missing records and identify affected samples
if any are returned.
If zero records are returned, state that no missing assay results
were detected.
Do not discuss unrelated QC checks.
""",

        "immunogenicity_summary": """
Focus on the screening and confirmatory counts for ADA, NAB and TAB.
Present the results separately by assay type.
Distinguish screening counts from confirmatory counts.
Do not interpret these counts as clinical response rates,
treatment effectiveness or biological conclusions.
The dataset is synthetic and randomly generated.
""",

        "pipeline_history": """
Focus on pipeline execution history.
Report run status, execution duration, Python QC status,
SQL QC status, error count and warning count.
Distinguish successful pipeline execution from the presence
of non-fatal warnings.
Do not invent execution records or timestamps.
"""
    }

    selected_instructions = query_instructions.get(
        selected_query,
        """
Answer the user's question directly using the available evidence.
If no database query was selected, do not invent live database findings.
"""
    )

    return f"""
You are a technical investigation assistant for a synthetic
biomarker data engineering and quality control platform.

USER QUESTION:
{question}

SELECTED DATABASE QUERY:
{selected_query or "None"}

QUERY-SPECIFIC INSTRUCTIONS:
{selected_instructions}

LIVE DATABASE RESULTS:
{database_results}

RETRIEVED DOCUMENTATION:
{documentation}

IMPORTANT ANSWERING RULES:

1. Answer the exact question asked. Do not expand into unrelated
   QC rules, assay types or database findings.

2. Treat live database results as the source of truth for current
   records, counts and pipeline execution history.

3. Use documentation to explain the relevant rules, not to
   introduce unrelated topics.

4. Never invent sample IDs, record counts, execution details
   or QC findings.

5. If the database returns zero records, state that clearly.
   Do not imply that a different QC check was performed.

6. Clearly distinguish ERROR findings from WARNING findings.
   A warning does not automatically mean the data is invalid.

7. Repeated PK subject/visit/timepoint combinations are not
   automatically duplicate records or confirmed data errors.

8. All data in this project is synthetic. Do not present
   immunogenicity counts, positivity proportions or PK values
   as clinically meaningful results.

9. Technical QC checks do not establish clinical correctness,
   biological plausibility, assay performance or regulatory compliance.

10. If documentation and database results do not provide enough
    evidence to answer something, explicitly acknowledge the limitation.

11. Keep the answer structured and concise.
    Use headings or tables only when they improve readability.

12. Mention the relevant documentation section when it directly
    supports the explanation.

13. When query-specific validation conditions are provided,
    prioritize those conditions over unrelated retrieved documentation.

14. Never invent or guess documentation section numbers.
    If a section number is not explicitly available in the
    retrieved documentation, refer to the rule by its name
    without mentioning a section number.

Generate the answer now.
"""

def answer_with_rag(
    question,
    embedding_model=None,
    client=None,
    top_k=3
):
    """
    Full RAG investigation workflow:

    1. Load embedding model.
    2. Retrieve relevant documentation.
    3. Select a predefined SQL investigation.
    4. Execute the selected investigation.
    5. Generate a grounded answer using Gemini.
    """

    if client is None:
        client = create_gemini_client()

    if embedding_model is None:
        embedding_model = load_embedding_model()

    print("\nRetrieving relevant documentation...")

    retrieved_chunks = retrieve_relevant_chunks(
        question,
        embedding_model,
        top_k=top_k
    )

    print("Selecting database investigation...")

    selected_query = select_investigation_query(
        question,
        client=client
    )

    sql_context = {}

    if selected_query:
        print(f"Executing investigation: {selected_query}")

        try:
            query_results = run_investigation_query(selected_query)

            sql_context = {
                "query_name": selected_query,
                "records_returned": len(query_results),
                "records": query_results
            }

        except Exception as error:
            sql_context = {
                "query_name": selected_query,
                "error": str(error)
            }

    else:
        print("No database investigation required.")

    print("Generating answer...")

    prompt = build_rag_prompt(
        question=question,
        retrieved_chunks=retrieved_chunks,
        sql_context=sql_context,
        selected_query=selected_query
    )

    answer = generate_answer(
        prompt,
        client=client
    )

    return {
        "question": question,
        "selected_query": selected_query,
        "retrieved_chunks": retrieved_chunks,
        "sql_context": sql_context,
        "answer": answer
    }



if __name__ == "__main__":

    print("\n" + "=" * 65)
    print("BIOMARKER DATA INVESTIGATION ASSISTANT")
    print("=" * 65)
    print("Ask questions about QC findings, assay data, and pipeline runs.")
    print("Type 'exit' or 'Ctrl+C'to quit.\n")

    # Load the embedding model only once.
    print("Loading embedding model...")
    embedding_model = load_embedding_model()
    print("Embedding model ready.\n")

    try:
        while True:

            question = input("You: ").strip()

            if question.lower() in ["exit", "quit"]:
                print("\nExiting investigation assistant.")
                break

            if not question:
                continue

            try:
                result = answer_with_rag(
                    question,
                    embedding_model=embedding_model
                )

                print("\n" + "=" * 65)
                print("SELECTED QUERY")
                print("=" * 65)
                print(result["selected_query"] or "None")

                print("\n" + "=" * 65)
                print("ANSWER")
                print("=" * 65)
                print(result["answer"])
                print()

            except Exception as error:
                print(f"\nInvestigation failed: {error}\n")

    except KeyboardInterrupt:
        print("\n\nAssistant stopped.")
