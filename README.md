# hdb-resale-predictor

Predict HDB resale flat prices in Singapore from flat details and location.

## Data sources

All data is public and comes from [data.gov.sg](https://data.gov.sg).

| Data | data.gov.sg dataset | Saved as |
|---|---|---|
| Resale flat prices, 1990–1999 | [d_ebc5ab87086db484f88045b47411ebc5](https://data.gov.sg/datasets/d_ebc5ab87086db484f88045b47411ebc5/view) | `d_ebc5ab87086db484f88045b47411ebc5.csv` |
| Resale flat prices, 2000–Feb 2012 | [d_43f493c6c50d54243cc1eab0df142d6a](https://data.gov.sg/datasets/d_43f493c6c50d54243cc1eab0df142d6a/view) | `d_43f493c6c50d54243cc1eab0df142d6a.csv` |
| Resale flat prices, Mar 2012–Dec 2014 | [d_2d5ff9ea31397b66239f245f57751537](https://data.gov.sg/datasets/d_2d5ff9ea31397b66239f245f57751537/view) | `d_2d5ff9ea31397b66239f245f57751537.csv` |
| Resale flat prices, Jan 2015–Dec 2016 | [d_ea9ed51da2787afaf8e51f827c304208](https://data.gov.sg/datasets/d_ea9ed51da2787afaf8e51f827c304208/view) | `d_ea9ed51da2787afaf8e51f827c304208.csv` |
| Resale flat prices, Jan 2017 onwards | [d_8b84c4ee58e3cfc0ece0d773c8ca6abc](https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view) | `d_8b84c4ee58e3cfc0ece0d773c8ca6abc.csv` |
| LTA MRT station exits | [d_b39d3a0871985372d7e1637193335da5](https://data.gov.sg/datasets/d_b39d3a0871985372d7e1637193335da5/view) | `mrt_exits.geojson` |
| General information of schools (MOE) | [d_688b934f82c1059ed0a6993d2a829089](https://data.gov.sg/datasets/d_688b934f82c1059ed0a6993d2a829089/view) | `schools.csv` |

The resale files hold one row per sale: month, town, flat type, block, street, storey range, floor area, flat model, lease start year and resale price. The MRT file holds the coordinates of every station exit. The schools file holds each school's name, address, postal code and level, but no coordinates.

## What was done with the data

`src/fetch_data.py` downloads every dataset above through the data.gov.sg API into `data/raw/`. The MRT and school files are saved unchanged.

The five resale files are combined into one table, `data/raw/resale.parquet` (992,292 sales, Jan 1990 to Dec 2026). Only the 2015+ files have a `remaining_lease` column, and they use different formats. The script drops that column so it can be recomputed the same way for every year from `lease_commence_date`.

`src/geocode.py` looks up the latitude and longitude of every unique block (10,039) and school (337) with the [OneMap](https://www.onemap.gov.sg) search API. Results go to `data/raw/blocks_geocoded.csv` and `data/raw/schools_geocoded.csv`. All schools were found. 136 blocks were not found, most likely because they have since been demolished. They cover 11,804 sales (1.2%), all before 2015, and are dropped.

`src/features.py` builds `data/processed/features.parquet` (980,488 sales). It adds:

| Feature | Meaning |
|---|---|
| `remaining_lease` | Years left on the 99-year lease at the time of sale |
| `storey_mid` | Middle of the storey range, e.g. `07 TO 09` is 8 |
| `month_idx` | Months since Jan 1990, for the market trend |
| `mrt_dist_m`, `nearest_mrt` | Straight-line distance in metres to the nearest MRT exit, and that station |
| `primary_schools_1km` | Primary schools within 1 km, the radius used for primary school admission priority |

It also merges spelling variants (`MULTI-GENERATION` and `MULTI GENERATION`) and makes `flat_model` upper case, since casing differs between the yearly files.

`data/raw/` and `data/processed/` are not committed to git. Run the scripts to recreate them.

## Setup

```bash
python -m venv .venv
.venv/Scripts/activate      # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python src/fetch_data.py
python src/geocode.py       # needs a free OneMap account, see below
python src/features.py
```

`geocode.py` needs OneMap credentials in a `.env` file at the repo root (never commit it):

```
ONEMAP_EMAIL=you@example.com
ONEMAP_PASSWORD=yourpassword
```

The first run takes about 45 minutes. Reruns skip addresses already looked up.
