"""One place for every file path, so no module hard-codes folders."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # repo root
CONFIG_DIR = ROOT / "config"
SQL_DIR = ROOT / "sql"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"  # gitignored: full downloads live here
SAMPLE_DIR = DATA_DIR / "sample"  # committed: small sample + synthetic logs
OUTPUT_DIR = ROOT / "outputs"  # KPI CSVs and charts written by the run
METRICS_FILE = ROOT / "metrics.json"

RAW_XLSX = RAW_DIR / "uci" / "online_retail_II.xlsx"
SALES_SAMPLE = SAMPLE_DIR / "sales_sample.csv.gz"  # REAL (UCI, CC BY 4.0)
VISIT_LOG = SAMPLE_DIR / "visit_log.csv"  # SYNTHETIC
PRIMARY_SHIPMENTS = SAMPLE_DIR / "primary_shipments.csv"  # SYNTHETIC
