
import pytest

from unittest.mock import MagicMock, patch

from src import llm_generator


# --------------------------------------------------
# Gemini client tests
# --------------------------------------------------

def test_create_gemini_client_uses_environment_variable():
    """The Gemini client should use the configured API key."""

    with patch.dict(
        "os.environ",
        {"GEMINI_API_KEY": "test-api-key"}
    ):
        with patch.object(
            llm_generator.genai,
            "Client"
        ) as mock_client:

            llm_generator.create_gemini_client()

    mock_client.assert_called_once_with(
        api_key="test-api-key"
    )


def test_create_gemini_client_fails_without_api_key():
    """Client creation should fail when the API key is missing."""

    with patch.dict("os.environ", {}, clear=True):

        with pytest.raises(
            ValueError,
            match="GEMINI_API_KEY not found"
        ):
            llm_generator.create_gemini_client()


# --------------------------------------------------
# Answer generation tests
# --------------------------------------------------

def test_generate_answer_returns_response_text():
    """Gemini response text should be returned."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "Test answer"

    result = llm_generator.generate_answer(
        "Test prompt",
        client=client
    )

    assert result == "Test answer"

    client.models.generate_content.assert_called_once_with(
        model=llm_generator.MODEL_NAME,
        contents="Test prompt"
    )


def test_generate_answer_uses_custom_model():
    """A supplied model name should be passed to Gemini."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "Answer"

    llm_generator.generate_answer(
        "Test prompt",
        client=client,
        model_name="custom-model"
    )

    client.models.generate_content.assert_called_once_with(
        model="custom-model",
        contents="Test prompt"
    )


def test_generate_answer_retries_server_errors():
    """Server errors should trigger retries before succeeding."""

    class FakeServerError(Exception):
        pass

    client = MagicMock()

    client.models.generate_content.side_effect = [
        FakeServerError("Temporary failure"),
        FakeServerError("Temporary failure"),
        MagicMock(text="Recovered answer")
    ]

    with patch.object(
        llm_generator.errors,
        "ServerError",
        FakeServerError
    ):
        with patch.object(llm_generator.time, "sleep") as mock_sleep:

            result = llm_generator.generate_answer(
                "Test prompt",
                client=client
            )

    assert result == "Recovered answer"
    assert client.models.generate_content.call_count == 3

    assert [
        call.args[0] for call in mock_sleep.call_args_list
    ] == [5, 10]


def test_generate_answer_returns_error_after_max_retries():
    """Three failed attempts should return an error message."""

    class FakeServerError(Exception):
        pass

    client = MagicMock()

    client.models.generate_content.side_effect = (
        FakeServerError("Server unavailable")
    )

    with patch.object(
        llm_generator.errors,
        "ServerError",
        FakeServerError
    ):
        with patch.object(llm_generator.time, "sleep"):

            result = llm_generator.generate_answer(
                "Test prompt",
                client=client
            )

    assert "temporarily unavailable" in result
    assert "3 attempts" in result
    assert client.models.generate_content.call_count == 3


def test_generate_answer_handles_client_error():
    """Client/API errors should return a readable message."""

    class FakeClientError(Exception):
        pass

    client = MagicMock()

    client.models.generate_content.side_effect = (
        FakeClientError("Invalid API request")
    )

    with patch.object(
        llm_generator.errors,
        "ClientError",
        FakeClientError
    ):
        result = llm_generator.generate_answer(
            "Test prompt",
            client=client
        )

    assert "Gemini client/API error" in result
    assert "Invalid API request" in result


# --------------------------------------------------
# Investigation query selection tests
# --------------------------------------------------

def test_select_investigation_query_accepts_valid_query():
    """A valid predefined query should be accepted."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "invalid_pk"

    result = llm_generator.select_investigation_query(
        "Are there invalid PK records?",
        client=client
    )

    assert result == "invalid_pk"


def test_select_investigation_query_normalises_response():
    """Whitespace and case differences should be normalised."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "  QC_SUMMARY\n"

    result = llm_generator.select_investigation_query(
        "Show QC status",
        client=client
    )

    assert result == "qc_summary"


def test_select_investigation_query_rejects_unknown_query():
    """Gemini must not select queries outside the allowlist."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "DROP TABLE samples"

    result = llm_generator.select_investigation_query(
        "Show database records",
        client=client
    )

    assert result is None


def test_select_investigation_query_accepts_none():
    """The string none should indicate no database query."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "none"

    result = llm_generator.select_investigation_query(
        "Explain what an ADA assay is",
        client=client
    )

    assert result is None


def test_select_investigation_query_uses_custom_model():
    """A custom model name should be passed to Gemini."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "qc_summary"

    llm_generator.select_investigation_query(
        "Show QC status",
        client=client,
        model_name="custom-model"
    )

    assert (
        client.models.generate_content.call_args.kwargs["model"]
        == "custom-model"
    )


# --------------------------------------------------
# RAG prompt construction tests
# --------------------------------------------------

def test_build_rag_prompt_includes_question():
    """The original user question should be included."""

    prompt = llm_generator.build_rag_prompt(
        question="Are there invalid PK records?",
        retrieved_chunks=[],
        sql_context={}
    )

    assert "Are there invalid PK records?" in prompt


def test_build_rag_prompt_includes_documentation():
    """Retrieved documentation should appear in the prompt."""

    chunks = [
        {
            "source": "qc_rules.md",
            "section": "Invalid PK Values",
            "content": "Concentration must not be negative."
        }
    ]

    prompt = llm_generator.build_rag_prompt(
        question="Explain invalid PK values",
        retrieved_chunks=chunks,
        sql_context={}
    )

    assert "qc_rules.md" in prompt
    assert "Invalid PK Values" in prompt
    assert "Concentration must not be negative." in prompt


def test_build_rag_prompt_includes_sql_results():
    """Live SQL results should be included in the prompt."""

    sql_context = {
        "query_name": "invalid_pk",
        "records_returned": 1,
        "records": [{"result_id": 101}]
    }

    prompt = llm_generator.build_rag_prompt(
        question="Show invalid PK records",
        retrieved_chunks=[],
        sql_context=sql_context,
        selected_query="invalid_pk"
    )

    assert "invalid_pk" in prompt
    assert "result_id" in prompt
    assert "101" in prompt


def test_build_rag_prompt_uses_query_specific_instructions():
    """The selected query should determine focused instructions."""

    prompt = llm_generator.build_rag_prompt(
        question="Show invalid PK records",
        retrieved_chunks=[],
        sql_context={},
        selected_query="invalid_pk"
    )

    assert "timepoint_hr < 0" in prompt
    assert "concentration < 0" in prompt
    assert "ERROR severity" in prompt


def test_build_rag_prompt_handles_missing_chunk_fields():
    """Missing optional chunk fields should use defaults."""

    chunks = [{"text": "This field is not used directly."}]

    prompt = llm_generator.build_rag_prompt(
        question="Test question",
        retrieved_chunks=chunks,
        sql_context={}
    )

    assert "Source: Unknown" in prompt
    assert "Section: Unknown" in prompt


# --------------------------------------------------
# Full RAG workflow tests
# --------------------------------------------------

def test_answer_with_rag_executes_selected_query():
    """The workflow should retrieve, query and generate an answer."""

    client = MagicMock()

    retrieved_chunks = [
        {
            "source": "qc_rules.md",
            "section": "Invalid PK Values",
            "content": "Negative concentrations are invalid."
        }
    ]

    query_results = [
        {"result_id": 101}
    ]

    with patch.object(
        llm_generator,
        "retrieve_relevant_chunks",
        return_value=retrieved_chunks
    ) as mock_retriever:

        with patch.object(
            llm_generator,
            "select_investigation_query",
            return_value="invalid_pk"
        ):

            with patch.object(
                llm_generator,
                "run_investigation_query",
                return_value=query_results
            ) as mock_query:

                with patch.object(
                    llm_generator,
                    "generate_answer",
                    return_value="One invalid PK record found."
                ):

                    result = llm_generator.answer_with_rag(
                        "Are there invalid PK records?",
                        embedding_model=MagicMock(),
                        client=client,
                        top_k=5
                    )

    assert result["selected_query"] == "invalid_pk"
    assert result["retrieved_chunks"] == retrieved_chunks

    assert result["sql_context"]["records_returned"] == 1
    assert result["sql_context"]["records"] == query_results

    assert result["answer"] == "One invalid PK record found."

    mock_retriever.assert_called_once_with(
        "Are there invalid PK records?",
        mock_retriever.call_args.args[1],
        top_k=5
    )

    mock_query.assert_called_once_with("invalid_pk")


def test_answer_with_rag_skips_database_query_when_none_selected():
    """No SQL query should run when Gemini selects none."""

    with patch.object(
        llm_generator,
        "retrieve_relevant_chunks",
        return_value=[]
    ):

        with patch.object(
            llm_generator,
            "select_investigation_query",
            return_value=None
        ):

            with patch.object(
                llm_generator,
                "run_investigation_query"
            ) as mock_query:

                with patch.object(
                    llm_generator,
                    "generate_answer",
                    return_value="This is a general explanation."
                ):

                    result = llm_generator.answer_with_rag(
                        "Explain an ADA assay",
                        embedding_model=MagicMock(),
                        client=MagicMock()
                    )

    assert result["selected_query"] is None
    assert result["sql_context"] == {}
    assert result["answer"] == "This is a general explanation."

    mock_query.assert_not_called()


def test_answer_with_rag_captures_database_query_failure():
    """A SQL failure should be captured rather than crashing the workflow."""

    with patch.object(
        llm_generator,
        "retrieve_relevant_chunks",
        return_value=[]
    ):

        with patch.object(
            llm_generator,
            "select_investigation_query",
            return_value="invalid_pk"
        ):

            with patch.object(
                llm_generator,
                "run_investigation_query",
                side_effect=RuntimeError("Database unavailable")
            ):

                with patch.object(
                    llm_generator,
                    "generate_answer",
                    return_value="Unable to retrieve live records."
                ):

                    result = llm_generator.answer_with_rag(
                        "Show invalid PK records",
                        embedding_model=MagicMock(),
                        client=MagicMock()
                    )

    assert result["sql_context"]["query_name"] == "invalid_pk"
    assert result["sql_context"]["error"] == "Database unavailable"
    assert result["answer"] == "Unable to retrieve live records."


def test_answer_with_rag_loads_embedding_model_when_missing():
    """The embedding model should be loaded if not supplied."""

    with patch.object(
        llm_generator,
        "create_gemini_client",
        return_value=MagicMock()
    ):

        with patch.object(
            llm_generator,
            "load_embedding_model",
            return_value=MagicMock()
        ) as mock_model:

            with patch.object(
                llm_generator,
                "retrieve_relevant_chunks",
                return_value=[]
            ):

                with patch.object(
                    llm_generator,
                    "select_investigation_query",
                    return_value=None
                ):

                    with patch.object(
                        llm_generator,
                        "generate_answer",
                        return_value="Test answer"
                    ):

                        result = llm_generator.answer_with_rag(
                            "Explain ADA assays"
                        )

    mock_model.assert_called_once()
    assert result["answer"] == "Test answer"

# --------------------------------------------------
# Additional edge-case and workflow tests
# --------------------------------------------------

def test_generate_answer_creates_client_when_missing():
    """A Gemini client should be created when none is supplied."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "Generated answer"

    with patch.object(
        llm_generator,
        "create_gemini_client",
        return_value=client
    ) as mock_create:

        result = llm_generator.generate_answer("Test prompt")

    mock_create.assert_called_once()
    assert result == "Generated answer"


def test_select_investigation_query_creates_client_when_missing():
    """Query selection should create a client when none is supplied."""

    client = MagicMock()
    client.models.generate_content.return_value.text = "qc_summary"

    with patch.object(
        llm_generator,
        "create_gemini_client",
        return_value=client
    ) as mock_create:

        result = llm_generator.select_investigation_query(
            "Which QC checks failed?"
        )

    mock_create.assert_called_once()
    assert result == "qc_summary"


def test_build_rag_prompt_handles_non_serializable_sql_values():
    """Non-JSON SQL values should be converted using default=str."""

    from datetime import datetime

    sql_context = {
        "records": [
            {"run_time": datetime(2026, 12, 31, 10, 30)}
        ]
    }

    prompt = llm_generator.build_rag_prompt(
        question="Show pipeline history",
        retrieved_chunks=[],
        sql_context=sql_context
    )

    assert "2026-12-31" in prompt


def test_answer_with_rag_records_empty_query_results():
    """An investigation returning no records should report zero."""

    with patch.object(
        llm_generator,
        "retrieve_relevant_chunks",
        return_value=[]
    ):

        with patch.object(
            llm_generator,
            "select_investigation_query",
            return_value="invalid_pk"
        ):

            with patch.object(
                llm_generator,
                "run_investigation_query",
                return_value=[]
            ):

                with patch.object(
                    llm_generator,
                    "generate_answer",
                    return_value="No invalid PK records detected."
                ):

                    result = llm_generator.answer_with_rag(
                        "Are there invalid PK records?",
                        embedding_model=MagicMock(),
                        client=MagicMock()
                    )

    assert result["sql_context"]["records_returned"] == 0
    assert result["sql_context"]["records"] == []


def test_answer_with_rag_passes_question_to_retriever():
    """The original question should be passed to document retrieval."""

    embedding_model = MagicMock()

    with patch.object(
        llm_generator,
        "retrieve_relevant_chunks",
        return_value=[]
    ) as mock_retriever:

        with patch.object(
            llm_generator,
            "select_investigation_query",
            return_value=None
        ):

            with patch.object(
                llm_generator,
                "generate_answer",
                return_value="Test answer"
            ):

                llm_generator.answer_with_rag(
                    "Explain ADA assay QC",
                    embedding_model=embedding_model,
                    client=MagicMock(),
                    top_k=7
                )

    mock_retriever.assert_called_once_with(
        "Explain ADA assay QC",
        embedding_model,
        top_k=7
    )


def test_answer_with_rag_propagates_retrieval_failure():
    """A document retrieval failure should not be silently ignored."""

    with patch.object(
        llm_generator,
        "retrieve_relevant_chunks",
        side_effect=RuntimeError("Vector database unavailable")
    ):

        with pytest.raises(
            RuntimeError,
            match="Vector database unavailable"
        ):
            llm_generator.answer_with_rag(
                "Explain ADA assay QC",
                embedding_model=MagicMock(),
                client=MagicMock()
            )

def test_select_investigation_query_retries_server_errors():
    """Temporary server errors should be retried before succeeding."""

    class FakeServerError(Exception):
        pass

    client = MagicMock()

    client.models.generate_content.side_effect = [
        FakeServerError("Temporary failure"),
        FakeServerError("Temporary failure"),
        MagicMock(text="invalid_pk")
    ]

    with patch.object(
        llm_generator.errors,
        "ServerError",
        FakeServerError
    ):
        with patch.object(
            llm_generator.time,
            "sleep"
        ) as mock_sleep:

            result = llm_generator.select_investigation_query(
                "Are there invalid PK records?",
                client=client
            )

    assert result == "invalid_pk"
    assert client.models.generate_content.call_count == 3

    assert [
        call.args[0] for call in mock_sleep.call_args_list
    ] == [5, 10]


def test_select_investigation_query_returns_none_after_max_retries():
    """Three failed server attempts should return None."""

    class FakeServerError(Exception):
        pass

    client = MagicMock()

    client.models.generate_content.side_effect = (
        FakeServerError("Server unavailable")
    )

    with patch.object(
        llm_generator.errors,
        "ServerError",
        FakeServerError
    ):
        with patch.object(llm_generator.time, "sleep"):
            result = llm_generator.select_investigation_query(
                "Show QC status",
                client=client
            )

    assert result is None
    assert client.models.generate_content.call_count == 3


def test_select_investigation_query_handles_client_error():
    """Permanent client/API errors should return None."""

    class FakeClientError(Exception):
        pass

    client = MagicMock()

    client.models.generate_content.side_effect = (
        FakeClientError("Invalid API request")
    )

    with patch.object(
        llm_generator.errors,
        "ClientError",
        FakeClientError
    ):
        result = llm_generator.select_investigation_query(
            "Show QC status",
            client=client
        )

    assert result is None
    assert client.models.generate_content.call_count == 1


def test_select_investigation_query_handles_empty_response():
    """An empty Gemini response should not cause an AttributeError."""

    client = MagicMock()
    client.models.generate_content.return_value.text = None

    result = llm_generator.select_investigation_query(
        "Show QC status",
        client=client
    )

    assert result is None
