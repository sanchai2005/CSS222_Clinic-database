import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


def get_db_engine():
    """Create the MySQL SQLAlchemy engine from environment variables."""
    db_url = URL.create(
        drivername="mysql+pymysql",
        username=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME", "clinic_db"),
        query={"charset": "utf8mb4"},
    )
    return create_engine(db_url, pool_pre_ping=True, pool_recycle=3600)


# Create one engine for the application and reuse its connection pool.
engine = get_db_engine()


def query_all(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Execute a SELECT query and return all rows as dictionaries."""
    with engine.connect() as conn:
        result = conn.exec_driver_sql(sql, params)
        return [dict(row) for row in result.mappings().all()]


def query_one(sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    """Execute a SELECT query and return the first row as a dictionary."""
    with engine.connect() as conn:
        result = conn.exec_driver_sql(sql, params)
        row = result.mappings().first()
        return dict(row) if row is not None else None


def execute(sql: str, params: tuple = ()) -> int:
    """Execute INSERT and return the generated auto-increment ID."""
    with engine.begin() as conn:
        result = conn.exec_driver_sql(sql, params)
        return result.lastrowid


def execute_delete_or_update(sql: str, params: tuple = ()) -> int:
    """Execute UPDATE/DELETE and return the affected row count."""
    with engine.begin() as conn:
        result = conn.exec_driver_sql(sql, params)
        return result.rowcount
