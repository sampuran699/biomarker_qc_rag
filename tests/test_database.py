from unittest.mock import MagicMock, patch

import pytest
import importlib

from src import database


@patch("src.database.engine")
def test_connection_success(mock_engine, capsys):
    mock_connection = MagicMock()
    mock_result = MagicMock()

    mock_result.fetchone.return_value = (
        "biomarker_db",
        "biomarker_user"
    )

    mock_connection.execute.return_value = mock_result
    mock_engine.connect.return_value.__enter__.return_value = (
        mock_connection
    )

    database.test_connection()

    output = capsys.readouterr().out

    assert "Database connection successful." in output
    assert "Database: biomarker_db" in output
    assert "User: biomarker_user" in output


@patch("src.database.engine")
def test_connection_raises_runtime_error_on_failure(mock_engine):
    mock_engine.connect.side_effect = Exception("Connection failed")

    with pytest.raises(
        RuntimeError,
        match="Could not connect to PostgreSQL."
    ) as error:
        database.test_connection()

    assert isinstance(error.value.__cause__, Exception)

def test_database_raises_error_when_required_settings_are_missing():
    with patch.dict(
        "os.environ",
        {
            "DB_NAME": "",
            "DB_USER": "",
            "DB_PASSWORD": ""
        },
        clear=False
    ):
        with patch("dotenv.load_dotenv"):
            with pytest.raises(
                ValueError,
                match="Missing database settings: DB_NAME, DB_USER, DB_PASSWORD"
            ):
                importlib.reload(database)

    # Restore the module using the actual environment configuration.
    importlib.reload(database)