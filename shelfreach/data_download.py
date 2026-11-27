"""Download the REAL sales source: UCI "Online Retail II" (CC BY 4.0).

Why this dataset?  The brief preferred Kaggle's Favorita competition data, but
competition files return HTTP 403 until the account owner accepts the rules
on kaggle.com.  Online Retail II is real B2B wholesale data (a UK distributor
selling consumer goods to retailers), with outlet (Customer ID) x item
(StockCode) x date detail and an open CC BY 4.0 licence, so a sample can be
redistributed with attribution.

Usage:  python -m shelfreach.data_download
"""

import urllib.request
import zipfile

from shelfreach.paths import RAW_DIR, RAW_XLSX

UCI_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"


def download(force: bool = False) -> None:
    """Fetch the zip (~45 MB) into data/raw/uci and unzip it."""
    target_dir = RAW_DIR / "uci"
    target_dir.mkdir(parents=True, exist_ok=True)
    if RAW_XLSX.exists() and not force:
        print(f"Already downloaded: {RAW_XLSX}")
        return
    zip_path = target_dir / "online_retail_ii.zip"
    print(f"Downloading {UCI_URL} ...")
    urllib.request.urlretrieve(UCI_URL, zip_path)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target_dir)
    print(f"Saved {RAW_XLSX}")


if __name__ == "__main__":
    download()
