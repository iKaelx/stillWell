import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.database import Base, engine

# Import models so SQLAlchemy knows about them
from database import models


def init_database():

    print("Creating database...")

    Base.metadata.create_all(
        bind=engine
    )

    print("Database ready!")


if __name__ == "__main__":

    init_database()