
import logging

from pathlib import Path
from unittest.mock import patch

from src import pipeline_logger


def remove_logger_handlers(logger):
    """Close and remove handlers created during a test."""

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()


def test_setup_logger_creates_file_and_console_handlers(tmp_path):
    """Logger setup should create both required handlers."""

    logger_name = "test_biomarker_pipeline"

    test_file = tmp_path / "src" / "pipeline_logger.py"

    with patch.object(
        Path,
        "resolve",
        return_value=test_file
    ):
        logger = pipeline_logger.setup_logger(logger_name)

    try:
        assert logger.name == logger_name
        assert logger.level == logging.INFO

        assert len(logger.handlers) == 2

        file_handlers = [
            handler
            for handler in logger.handlers
            if isinstance(handler, logging.FileHandler)
        ]

        console_handlers = [
            handler
            for handler in logger.handlers
            if isinstance(handler, logging.StreamHandler)
            and not isinstance(handler, logging.FileHandler)
        ]

        assert len(file_handlers) == 1
        assert len(console_handlers) == 1

        assert (
            Path(file_handlers[0].baseFilename)
            == tmp_path / "logs" / "pipeline.log"
        )

        assert file_handlers[0].level == logging.INFO
        assert console_handlers[0].level == logging.INFO

        assert file_handlers[0].formatter is not None
        assert console_handlers[0].formatter is not None

    finally:
        remove_logger_handlers(logger)


def test_setup_logger_does_not_add_duplicate_handlers(tmp_path):
    """Calling setup_logger twice should reuse existing handlers."""

    logger_name = "test_biomarker_no_duplicates"

    test_file = tmp_path / "src" / "pipeline_logger.py"

    with patch.object(
        Path,
        "resolve",
        return_value=test_file
    ):
        first_logger = pipeline_logger.setup_logger(logger_name)
        original_handlers = first_logger.handlers[:]

        second_logger = pipeline_logger.setup_logger(logger_name)

    try:
        assert first_logger is second_logger
        assert len(second_logger.handlers) == 2
        assert second_logger.handlers == original_handlers

    finally:
        remove_logger_handlers(first_logger)
