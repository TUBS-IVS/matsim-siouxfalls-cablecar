"""Checks that a run charged every pt trip exactly one pt fare (the CI smoke check).

    python scripts/ci/check_fares.py <output-directory>

Reads *output_trips.csv.gz and *output_events.xml.gz of the run (both describe its last iteration) and fails unless

  - the run has pt trips (rows with main_mode pt),
  - every pt trip has exactly one "pt fare" money event, and no trip has two,
  - a "pt fare" event without a trip row belongs to a trip that was still running at the end of the simulation: the
    cable car contrib charges at the first boarding (reference "trip <n>", n the trip number of the person's plan), so
    such a trip has paid but has no row. It has to be the trip after the person's last recorded trip,
  - no money event has another purpose than "pt fare" or "cablecar surcharge" (a second fare module, such as the
    ptFare module of the base scenario, would show up here or as a second fare of the same trip).

It prints the counts, among them the fares of unfinished trips. Python 3.10 or newer, standard library only.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

FARE = "pt fare"
SURCHARGE = "cablecar surcharge"
_ATTRIBUTE = re.compile(r'(\w+)="([^"]*)"')


def single_file(output: Path, pattern: str) -> Path:
    """The one file of the pattern directly in the output directory (the run id, if any, is its prefix)."""
    files = sorted(output.glob(pattern))
    if len(files) != 1:
        raise SystemExit(f"expected exactly one {pattern} in {output}, found {[f.name for f in files]}")
    return files[0]


@dataclass
class Trips:
    """The trips of output_trips.csv.gz as (person, trip number): all, the pt ones, and the last number per person."""
    all: set[tuple[str, int]] = field(default_factory=set)
    pt: set[tuple[str, int]] = field(default_factory=set)
    last: dict[str, int] = field(default_factory=dict)


def read_trips(path: Path) -> Trips:
    trips = Trips()
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        missing = {"person", "trip_number", "main_mode"} - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"{path} has no column {sorted(missing)}")
        for row in reader:
            key = (row["person"], int(row["trip_number"]))
            trips.all.add(key)
            if row["main_mode"] == "pt":
                trips.pt.add(key)
            trips.last[key[0]] = max(trips.last.get(key[0], 0), key[1])
    return trips


def read_money(path: Path) -> list[dict[str, str]]:
    """The attributes of every personMoney event; MATSim writes one event per line."""
    events = []
    with gzip.open(path, "rb") as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            if 'type="personMoney"' in line:
                events.append(dict(_ATTRIBUTE.findall(line)))
    return events


def check(trips: Trips, money: list[dict[str, str]]) -> tuple[list[str], dict[str, int]]:
    """The problems found and the counts."""
    problems: list[str] = []
    paid: dict[tuple[str, int], int] = {}
    unfinished = 0
    for event in money:
        purpose = event.get("purpose")
        if purpose == SURCHARGE:
            continue
        if purpose != FARE:
            problems.append(f"money event with the purpose {purpose!r} (person {event.get('person')})")
            continue
        reference = event.get("reference", "")
        if not reference.startswith("trip "):
            problems.append(f"'{FARE}' event of {event.get('person')} without a trip reference: {reference!r}")
            continue
        key = (event["person"], int(reference[len("trip "):]))
        paid[key] = paid.get(key, 0) + 1
    for key, count in sorted(paid.items()):
        if count > 1:
            problems.append(f"trip {key} paid {count} fares")
        if key not in trips.pt:
            if key in trips.all:
                problems.append(f"trip {key} paid a fare but is not a pt trip")
            elif key[1] != trips.last.get(key[0], 0) + 1:
                problems.append(f"trip {key} paid a fare but has no row and is not the trip after the last recorded one")
            else:
                unfinished += 1
    unpaid = sorted(trips.pt - paid.keys())
    if unpaid:
        problems.append(f"{len(unpaid)} pt trips paid no fare, e.g. {unpaid[:5]}")
    if not trips.pt:
        problems.append("the run has no pt trip")
    counts = {"pt_trips": len(trips.pt), "fare_events": sum(paid.values()), "unfinished_trips_with_fare": unfinished}
    return problems, counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("output", type=Path, help="output directory of a run")
    a = ap.parse_args(argv)
    trips = read_trips(single_file(a.output, "*output_trips.csv.gz"))
    money = read_money(single_file(a.output, "*output_events.xml.gz"))
    problems, counts = check(trips, money)
    print(f"pt trips (main_mode pt):          {counts['pt_trips']}")
    print(f"'{FARE}' money events:             {counts['fare_events']}")
    print(f"of them trips running at the end: {counts['unfinished_trips_with_fare']}")
    for problem in problems:
        print(f"FAILED: {problem}", file=sys.stderr)
    if not problems:
        print("fare check ok: one fare per pt trip")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
