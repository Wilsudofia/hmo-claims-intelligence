import io
import zipfile
from pathlib import Path
from urllib.request import urlopen

import load_to_sqlite
import train
from review_queue import build_review_queue

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "nov2021"
URL = ("https://synthetichealth.github.io/synthea-sample-data/downloads/"
       "synthea_sample_data_csv_nov2021.zip")


def download():
    if (RAW / "csv" / "patients.csv").exists():
        return
    print("downloading Synthea sample data...")
    with urlopen(URL) as resp:
        zipfile.ZipFile(io.BytesIO(resp.read())).extractall(RAW)


def main():
    download()
    load_to_sqlite.main()
    train.main()
    build_review_queue().to_csv(ROOT / "data" / "review_queue.csv", index=False)
    print("review queue saved")


if __name__ == "__main__":
    main()
