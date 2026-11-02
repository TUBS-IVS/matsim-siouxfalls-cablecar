"""Tests of check_fares.py on small synthetic run directories."""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_fares  # noqa: E402


def write_run(tmp: Path, trips: list[tuple[str, int, str]], money: list[tuple[str, str, str]]) -> Path:
    """A run directory with an output_trips.csv.gz of (person, trip_number, main_mode) and an events file of money events
    (person, purpose, reference)."""
    rows = ["person;trip_number;trip_id;main_mode"] + [f"{p};{n};{p}_{n};{m}" for p, n, m in trips]
    with gzip.open(tmp / "run.output_trips.csv.gz", "wt", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")
    events = ['<?xml version="1.0" encoding="utf-8"?>', '<events version="1.0">']
    events += [f'\t<event time="1.0" type="personMoney" person="{p}" amount="-1.5" purpose="{u}" transactionPartner="pt operator" '
               f'reference="{r}"  />' for p, u, r in money]
    events.append("</events>")
    with gzip.open(tmp / "run.output_events.xml.gz", "wt", encoding="utf-8") as f:
        f.write("\n".join(events) + "\n")
    return tmp


TRIPS = [("a", 1, "pt"), ("a", 2, "car"), ("b", 1, "pt"), ("b", 2, "pt")]
ONE_EACH = [("a", "pt fare", "trip 1"), ("b", "pt fare", "trip 1"), ("b", "pt fare", "trip 2")]


def test_one_fare_per_pt_trip_passes(tmp_path, capsys):
    run = write_run(tmp_path, TRIPS, ONE_EACH)

    assert check_fares.main([str(run)]) == 0
    assert "fare check ok" in capsys.readouterr().out


def test_a_second_fare_module_fails(tmp_path, capsys):
    # the vsp PtFareModule of the base charges with the same purpose: every pt trip pays twice
    run = write_run(tmp_path, TRIPS, ONE_EACH + ONE_EACH)

    assert check_fares.main([str(run)]) == 1
    assert "paid 2 fares" in capsys.readouterr().err


def test_a_trip_without_fare_and_a_fare_of_a_car_trip_fail(tmp_path, capsys):
    run = write_run(tmp_path, TRIPS, [("a", "pt fare", "trip 2"), ("b", "pt fare", "trip 1"), ("b", "pt fare", "trip 2")])

    assert check_fares.main([str(run)]) == 1
    err = capsys.readouterr().err
    assert "('a', 2) paid a fare but is not a pt trip" in err
    assert "1 pt trips paid no fare" in err


def test_the_fare_of_an_unfinished_trip_counts_only_after_the_last_recorded_trip(tmp_path, capsys):
    ok = write_run(tmp_path, TRIPS, ONE_EACH + [("b", "pt fare", "trip 3"), ("c", "pt fare", "trip 1")])
    assert check_fares.main([str(ok)]) == 0
    assert "running at the end: 2" in capsys.readouterr().out

    later = write_run(tmp_path, TRIPS, ONE_EACH + [("b", "pt fare", "trip 5")])
    assert check_fares.main([str(later)]) == 1
    assert "not the trip after the last recorded one" in capsys.readouterr().err


def test_other_purposes_fail_and_the_surcharge_passes(tmp_path, capsys):
    run = write_run(tmp_path, TRIPS, ONE_EACH + [("a", "cablecar surcharge", "trip 1")])
    assert check_fares.main([str(run)]) == 0
    capsys.readouterr()

    other = write_run(tmp_path, TRIPS, ONE_EACH + [("a", "toll", "")])
    assert check_fares.main([str(other)]) == 1
    assert "purpose 'toll'" in capsys.readouterr().err


def test_a_run_without_pt_trips_fails(tmp_path, capsys):
    run = write_run(tmp_path, [("a", 1, "car")], [])

    assert check_fares.main([str(run)]) == 1
    assert "no pt trip" in capsys.readouterr().err


def test_missing_files_stop_with_a_message(tmp_path):
    with pytest.raises(SystemExit, match="expected exactly one"):
        check_fares.main([str(tmp_path)])
