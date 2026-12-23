import shutil
import tempfile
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
    needed = {f"{t}.csv" for t in load_to_sqlite.TABLES}
    if all((RAW / "csv" / f).exists() for f in needed):
        return
    print("downloading Synthea sample data...")
    with tempfile.TemporaryFile() as tmp:
        with urlopen(URL) as resp:
            shutil.copyfileobj(resp, tmp)
        with zipfile.ZipFile(tmp) as zf:
            # the archive is ~540 MB unzipped; only the tables we load are extracted
            for name in zf.namelist():
                if Path(name).name in needed:
                    zf.extract(name, RAW)


def main():
    download()
    load_to_sqlite.main()
    train.main()
    build_review_queue().to_csv(ROOT / "data" / "review_queue.csv", index=False)
    print("review queue saved")


if __name__ == "__main__":
    main()
