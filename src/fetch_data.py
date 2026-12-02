"""Download HDB resale transactions (1990-now), MRT station exits and school list from data.gov.sg."""
import time
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
API = "https://api-open.data.gov.sg/v1/public/api/datasets/{}/{}"

RESALE_IDS = [
    "d_ebc5ab87086db484f88045b47411ebc5",  # 1990-1999
    "d_43f493c6c50d54243cc1eab0df142d6a",  # 2000-Feb 2012
    "d_2d5ff9ea31397b66239f245f57751537",  # Mar 2012-Dec 2014
    "d_ea9ed51da2787afaf8e51f827c304208",  # Jan 2015-Dec 2016
    "d_8b84c4ee58e3cfc0ece0d773c8ca6abc",  # Jan 2017 onwards
]
MRT_EXITS_ID = "d_b39d3a0871985372d7e1637193335da5"
SCHOOLS_ID = "d_688b934f82c1059ed0a6993d2a829089"


def download(dataset_id: str, dest: Path) -> Path:
    """Initiate + poll a data.gov.sg download, save file to dest."""
    if dest.exists():
        return dest
    for attempt in range(10):
        r = requests.get(API.format(dataset_id, "poll-download"), timeout=30)
        url = r.json().get("data", {}).get("url") if r.ok else None
        if url:
            break
        requests.get(API.format(dataset_id, "initiate-download"), timeout=30)
        time.sleep(3 + attempt * 2)  # also backs off on 429 rate limit
    else:
        raise RuntimeError(f"Could not get download URL for {dataset_id}")
    content = requests.get(url, timeout=300).content
    dest.write_bytes(content)
    print(f"saved {dest.name} ({len(content) / 1e6:.1f} MB)")
    return dest


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    frames = [pd.read_csv(download(i, RAW / f"{i}.csv")) for i in RESALE_IDS]
    df = pd.concat(frames, ignore_index=True)
    df = df.drop(columns=["remaining_lease"], errors="ignore")  # only in 2015+; recomputed from lease_commence_date
    df.to_parquet(RAW / "resale.parquet", index=False)
    print(f"resale rows: {len(df):,}  months {df['month'].min()}..{df['month'].max()}")
    download(MRT_EXITS_ID, RAW / "mrt_exits.geojson")
    download(SCHOOLS_ID, RAW / "schools.csv")


if __name__ == "__main__":
    main()
