"""Database connection: PostgreSQL if DATABASE_URL is set, otherwise SQLite.

The SQL in sql/kpis/ is written to run unchanged on both engines (no
engine-specific date functions: dates are stored as ISO 'YYYY-MM-DD' text and
month/week keys are pre-computed at load time).
"""

import os
from decimal import Decimal

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from shelfreach.paths import DATA_DIR

load_dotenv()  # reads .env if present (see .env.example)


def get_engine(url: str | None = None) -> Engine:
    """Return a SQLAlchemy engine. Priority: argument > DATABASE_URL env > local SQLite file."""
    url = url or os.getenv("DATABASE_URL") or f"sqlite:///{(DATA_DIR / 'shelfreach.db').as_posix()}"
    return create_engine(url)


def read_sql(sql: str, engine: Engine) -> pd.DataFrame:
    """Run a query and return a DataFrame with Postgres Decimals turned into floats."""
    df = pd.read_sql(sql, engine)
    for col in df.columns:
        if df[col].dtype == object and df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df
