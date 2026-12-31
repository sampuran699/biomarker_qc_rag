
import logging
from pathlib import Path


def setup_logger(name="biomarker_pipeline"):

    # Project root directory
    project_root = Path(__file__).resolve().parent.parent

    # Create logs directory
    log_dir = project_root / "logs"
    log_dir.mkdir(exist_ok=True)

    # Log file
    log_file = log_dir / "pipeline.log"

    # Create logger
    logger = logging.getLogger(name)

    logger.setLevel(logging.INFO)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    # Log format
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # File handler
    file_handler = logging.FileHandler(
        log_file,
        encoding="utf-8"
    )

    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    # Console handler
    console_handler = logging.StreamHandler()

    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # Attach handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


if __name__ == "__main__":

    logger = setup_logger()

    logger.info("Pipeline logger initialized.")
    logger.info("Testing informational log.")
    logger.warning("Testing warning log.")
    logger.error("Testing error log.")

    print("\nLogging test completed.")
