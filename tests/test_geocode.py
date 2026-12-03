import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from geocode import pick

RESULTS = [
    {"BLK_NO": "603", "LATITUDE": "1.40", "LONGITUDE": "103.80"},
    {"BLK_NO": "605", "LATITUDE": "1.42", "LONGITUDE": "103.83"},
]


def test_pick_matches_block():
    assert pick(RESULTS, "605") == (1.42, 103.83)


def test_pick_falls_back_to_first():
    assert pick(RESULTS, "999") == (1.40, 103.80)
    assert pick(RESULTS) == (1.40, 103.80)


def test_pick_no_results():
    assert pick([], "605") == (None, None)


if __name__ == "__main__":
    test_pick_matches_block()
    test_pick_falls_back_to_first()
    test_pick_no_results()
    print("ok")
