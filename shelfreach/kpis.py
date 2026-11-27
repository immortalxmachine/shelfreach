"""Run every KPI query in sql/kpis/ and return the results as DataFrames.

Each .sql file is one "standard report" a CS team would set up for a brand
manager. The file name (minus the number prefix) becomes the report name.
"""

from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from shelfreach.db import read_sql
from shelfreach.paths import SQL_DIR


def kpi_files(sql_dir: Path = SQL_DIR / "kpis") -> list[Path]:
    return sorted(sql_dir.glob("*.sql"))


def report_name(path: Path) -> str:
    """'04_sku_performance.sql' -> 'sku_performance'."""
    return path.stem.split("_", 1)[1]


def run_kpis(engine: Engine, out_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Execute each KPI file; optionally save each result as CSV."""
    results = {}
    for path in kpi_files():
        df = read_sql(path.read_text(encoding="utf-8"), engine)
        results[report_name(path)] = df
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            df.to_csv(out_dir / f"{report_name(path)}.csv", index=False)
    return results
