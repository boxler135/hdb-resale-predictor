"""Geocode HDB blocks and schools to lat/lon with the OneMap search API.

Needs a free OneMap account (https://www.onemap.gov.sg/apidocs/register).
Put ONEMAP_TOKEN (or ONEMAP_EMAIL and ONEMAP_PASSWORD) in .env at the repo root.
Results are cached in data/raw/, so a rerun only looks up addresses not yet done.
"""
import csv
import os
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SEARCH_URL = "https://www.onemap.gov.sg/api/common/elastic/search"
TOKEN_URL = "https://www.onemap.gov.sg/api/auth/post/getToken"
DELAY = 0.25  # OneMap allows ~250 requests/min


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def get_token() -> str:
    load_env()
    if os.environ.get("ONEMAP_TOKEN"):  # token copied from the OneMap site; expires after 3 days
        return os.environ["ONEMAP_TOKEN"]
    r = requests.post(
        TOKEN_URL,
        json={"email": os.environ["ONEMAP_EMAIL"], "password": os.environ["ONEMAP_PASSWORD"]},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def pick(results: list, block: str | None = None) -> tuple:
    """Return (lat, lon) of the result whose block number matches, else the first result."""
    if not results:
        return None, None
    # A non-matching first result is usually a nearby block on the same street: close enough for distances.
    best = next((r for r in results if block is None or r.get("BLK_NO") == block), results[0])
    return float(best["LATITUDE"]), float(best["LONGITUDE"])


def search(session: requests.Session, query: str) -> list:
    for attempt in range(5):
        try:
            r = session.get(
                SEARCH_URL,
                params={"searchVal": query, "returnGeom": "Y", "getAddrDetails": "Y", "pageNum": 1},
                timeout=30,
            )
        except (requests.ConnectionError, requests.Timeout):  # OneMap occasionally drops connections
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 401:  # token expired mid-run
            session.headers["Authorization"] = get_token()
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json().get("results", [])
    raise RuntimeError(f"OneMap search failed for {query!r}")


def geocode(queries: dict, dest: Path):
    """queries maps key -> (search text, block number or None). Appends key,lat,lon rows to dest."""
    done = set(pd.read_csv(dest, dtype=str)["key"]) if dest.exists() else set()
    todo = {k: v for k, v in queries.items() if k not in done}
    print(f"{dest.name}: {len(done):,} cached, {len(todo):,} to look up")
    if not todo:
        return
    session = requests.Session()
    session.headers["Authorization"] = get_token()
    new_file = not dest.exists()
    with dest.open("a", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["key", "lat", "lon"])
        for i, (key, (text, block)) in enumerate(todo.items(), 1):
            lat, lon = pick(search(session, text), block)
            writer.writerow([key, lat, lon])  # misses saved as blank so they are not retried
            if i % 100 == 0:
                f.flush()
                print(f"  {i:,}/{len(todo):,}")
            time.sleep(DELAY)


def main():
    resale = pd.read_parquet(RAW / "resale.parquet", columns=["block", "street_name"]).drop_duplicates()
    geocode(
        {f"{b} {s}": (f"{b} {s}", b) for b, s in zip(resale["block"], resale["street_name"])},
        RAW / "blocks_geocoded.csv",
    )

    schools = pd.read_csv(RAW / "schools.csv", dtype=str)
    geocode(
        {n.strip(): (p.strip().zfill(6), None) for n, p in zip(schools["school_name"], schools["postal_code"])},
        RAW / "schools_geocoded.csv",
    )


if __name__ == "__main__":
    main()
