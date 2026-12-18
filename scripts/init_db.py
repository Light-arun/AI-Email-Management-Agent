"""Standalone script to initialize the SQLite database."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.database.connection import init_db


def main() -> None:
    db_path = init_db()
    print(f"Database initialized successfully at: {db_path}")


if __name__ == "__main__":
    main()
