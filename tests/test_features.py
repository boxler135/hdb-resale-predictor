import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from features import count_within_m, month_idx, nearest_dist_m, remaining_lease, storey_mid, to_radians


def test_storey_mid():
    assert storey_mid(pd.Series(["07 TO 09", "01 TO 05", "49 TO 51"])).tolist() == [8.0, 3.0, 50.0]


def test_remaining_lease():
    # Lease from 1990, sold Jan 2020: 30 years used, 69 left.
    assert remaining_lease(pd.Series(["2020-01"]), pd.Series([1990])).tolist() == [69.0]


def test_month_idx():
    assert month_idx(pd.Series(["1990-01", "1991-03"])).tolist() == [0, 14]


def test_distances():
    # Raffles Place and City Hall MRT are ~1.1 km apart.
    raffles = to_radians([1.2840], [103.8515])
    city_hall = to_radians([1.2931], [103.8520])
    dist, idx = nearest_dist_m(raffles, city_hall)
    assert 950 < dist[0] < 1100 and idx[0] == 0
    assert count_within_m(raffles, city_hall, 1_200)[0] == 1
    assert count_within_m(raffles, city_hall, 500)[0] == 0


if __name__ == "__main__":
    test_storey_mid()
    test_remaining_lease()
    test_month_idx()
    test_distances()
    print("ok")
