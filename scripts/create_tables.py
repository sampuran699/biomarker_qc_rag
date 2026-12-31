from src.database import engine, Base
from src import models  # Registers the models with Base

def main():
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully.")

if __name__ == "__main__":
    main()