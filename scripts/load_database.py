
from src.ingestion import ingest_all
from src.standardisation import standardise_data
from src.database_loader import load_data


# Load input files
raw_data = ingest_all()

# Standardise input data
clean_data = standardise_data(raw_data)

# Load into PostgreSQL
load_data(clean_data)
