"""Build model features from the raw resale data and geocoded locations.

Reads data/raw/ (from fetch_data.py and geocode.py), writes data/processed/features.parquet.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "features.parquet"
EARTH_RADIUS_M = 6_371_000
SCHOOL_RADIUS_M = 1_000  # primary school priority admission uses a 1 km radius


def storey_mid(storey_range: pd.Series) -> pd.Series:
    """'07 TO 09' -> 8.0"""
    return (storey_range.str[:2].astype(int) + storey_range.str[-2:].astype(int)) / 2


def remaining_lease(month: pd.Series, lease_start: pd.Series) -> pd.Series:
    """Years left on the 99-year lease at the sale month ('YYYY-MM')."""
    sale_year = month.str[:4].astype(int) + (month.str[5:7].astype(int) - 1) / 12
    return 99 - (sale_year - lease_start)


def month_idx(month: pd.Series) -> pd.Series:
    """Months since Jan 1990."""
    return (month.str[:4].astype(int) - 1990) * 12 + month.str[5:7].astype(int) - 1


def to_radians(lat, lon) -> np.ndarray:
    return np.radians(np.column_stack([lat, lon]))


def nearest_dist_m(points: np.ndarray, targets: np.ndarray) -> tuple:
    """Distance in metres and index of the nearest target for each point. Inputs in radians."""
    dist, idx = BallTree(targets, metric="haversine").query(points, k=1)
    return dist[:, 0] * EARTH_RADIUS_M, idx[:, 0]


def count_within_m(points: np.ndarray, targets: np.ndarray, radius_m: float) -> np.ndarray:
    tree = BallTree(targets, metric="haversine")
    return tree.query_radius(points, r=radius_m / EARTH_RADIUS_M, count_only=True)


def main():
    df = pd.read_parquet(RAW / "resale.parquet")
    df["flat_type"] = df["flat_type"].str.replace("-", " ")  # MULTI-GENERATION vs MULTI GENERATION
    df["flat_model"] = df["flat_model"].str.upper()  # casing differs between yearly files

    blocks = pd.read_csv(RAW / "blocks_geocoded.csv").dropna()  # unmatched blocks: 1.2% of sales, all pre-2015
    df["key"] = df["block"] + " " + df["street_name"]
    df = df.merge(blocks, on="key", how="inner").drop(columns="key")

    df["storey_mid"] = storey_mid(df["storey_range"])
    df["remaining_lease"] = remaining_lease(df["month"], df["lease_commence_date"])
    df["month_idx"] = month_idx(df["month"])

    # Distances are computed per unique block, then joined back: 10k lookups instead of 980k.
    locs = df[["lat", "lon"]].drop_duplicates().reset_index(drop=True)
    pts = to_radians(locs["lat"], locs["lon"])

    exits = json.loads((RAW / "mrt_exits.geojson").read_text())["features"]
    exit_lonlat = np.array([f["geometry"]["coordinates"][:2] for f in exits])
    exit_names = np.array([f["properties"]["STATION_NA"] for f in exits])
    locs["mrt_dist_m"], nearest = nearest_dist_m(pts, to_radians(exit_lonlat[:, 1], exit_lonlat[:, 0]))
    locs["nearest_mrt"] = exit_names[nearest]

    schools = pd.read_csv(RAW / "schools.csv", dtype=str)
    schools["key"] = schools["school_name"].str.strip()
    schools = schools.merge(pd.read_csv(RAW / "schools_geocoded.csv"), on="key")
    primary = schools[schools["mainlevel_code"].str.contains("PRIMARY|P1", regex=True)]
    locs["primary_schools_1km"] = count_within_m(pts, to_radians(primary["lat"], primary["lon"]), SCHOOL_RADIUS_M)

    df = df.merge(locs, on=["lat", "lon"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(f"saved {OUT.name}: {len(df):,} rows, {df.shape[1]} columns")
    print(df[["remaining_lease", "storey_mid", "mrt_dist_m", "primary_schools_1km", "resale_price"]].describe().round(1))


if __name__ == "__main__":
    main()
