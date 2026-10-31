#!/usr/bin/env python3
"""Tables of the Sioux Falls v2 runs: every cable car variant against the base run without a cable car (B6, task 36).

    python -I scripts/figures/v2runs.py --base <base run> <variant run> [<variant run> ...] [--iteration N]

The arguments are output directories of runs: the base run (a run without a cable car: `--no-cablecar` of
RunSiouxFallsCablecar, with the same fare and cost analysis as the variants), then one directory per cable car
variant. The script compares the runs at their last iteration, which has to be the same in all of them (--iteration
picks another one that the runs wrote analysis files for), and prints one markdown section per variant to stdout, in
the order of the command line, so that docs/siouxfalls-v2-runs.md can quote the numbers. Every section has seven tables:

    Mode shares                   per mode: the base, the variant and the difference in percentage points
    Cable car line                rides, passenger-km, transfer share, share of the pt trips, most people outside
    Mode before                   the cable car trips of the line by the mode of the same trip in the first iteration
    Waits and level of service    per station and direction: boardings, mean and 95th-percentile wait, the LOS shares
                                  A to F, most people outside the waiting area
    Cable car costs and energy    cost per day with its unsourced share, energy per day and per passenger-km
    Costs of the other pt lines   per line and for all of them: the base, the variant and the difference
    Fare revenue                  the cable car, the other pt lines and all of them: base, variant, difference

What was compared, the label of every variant and where it comes from, and every note go to stderr; stdout stays a
markdown document. It is plain ASCII, because PowerShell and cmd decode what a program writes with the OEM code page:
every shell then shows the same text. The redirect > gives an ASCII file in bash and cmd; Windows PowerShell 5.1 writes
UTF-16 with >, so there pipe into Out-File -Encoding ascii.

Where each number comes from (iteration N of a run; <id>. is its run id, absent without one). Every file is read by the
readers of runio.py, by column name and with the delimiter of the run's output config (global.defaultDelimiter), so the
columns that the script does not read, and the order of all columns, do not matter; a column that a file lacks is an
error that names the file:

    mode shares           <id>.modestats.csv in the output directory, the row of iteration N: one column per mode,
                          the share of the trips by main mode (a trip with a cable car ride is a pt trip). A mode that
                          the file of a run does not list has not occurred in that run, so its share counts as 0
    cable car line        <id>.cablecar_stats.csv in the output directory, the row of iteration N and the line: rides,
                          passengerKm, transferShare, ptTripShare (cable car trips over all pt trips), maxOutside
    mode before           <id>.cablecar_mode_shift.csv in the output directory, the rows of iteration N and the line:
                          modeBefore and cablecarTrips; the share is the trips of a mode over the trips of the line
    waits, LOS, outside   ITERS/it.N/<id>.N.cablecar_stations.csv, one row per stop facility (station and direction):
                          boardings, waitMean, waitP95, losA to losF, maxOutside. The waits and shares of a station
                          that nobody boards at are empty in the file and read n/a
    cable car costs       ITERS/it.N/<id>.N.cablecar_costs.csv, the rows with the mode cablecar, one per line: total
                          (USD per simulated day), unsourcedShare (the share of the total that rests on parameters
                          without a source, empty for a total of 0 or less: n/a), kWh and kWhPerPassengerKm (empty
                          without passenger-km: n/a)
    other pt lines        the same file, the rows of every other mode, one per transit line: total
    fare revenue          the same file, fareRevenue, summed over the cablecar rows, over the other rows and over all

A line that has no row in one of the two runs reads n/a there and counts as 0 in the sums.

The maximum outside. The analysis writes maxOutside = 0 both for "nobody waited outside" and for a stop without a
waitingAreaCapacity, and of the five Sioux Falls files only the 6-seat one sets a capacity. The script therefore reads
the run's own <id>.output_cablecar.xml and prints n/a for a stop without a waitingAreaCapacity (a stop that only alights
has none) and for a line none of whose stops has one. A maximum above 0 where the specification gives no capacity, and
a stop or a line of the files that the specification does not have, are errors.

The cost parameters. The costs of the buses are only comparable if the runs used the same cost parameters, so the script
compares the <id>.output_cablecarCosts.xml of every variant with that of the base, entry by entry (order, comments and
white space do not matter). A difference, or a missing file, is a note on stderr and no error.

The iteration. The last iteration is the highest one that has a cablecar_costs.csv: every run with the analysis on
writes that file, with or without a cable car, in its first and its last iteration and in every writeAnalysisInterval-th
one (the base has no stations file, which is why that file cannot tell it). It has to be the same in all runs. The base
needs its cablecar_costs.csv: a base made before the cost model existed has none, and the script stops with a message.

Persons, not agents. These runs are 100 % runs, but the script does not assume it and weights nothing. Below 100 % the
files already count the companions of an agent as persons: rides, boardings, waits, LOS shares and the maximum outside
(a companion is a row <agentId>#c<k> of the passenger file), the trips of the mode before (an agent's trip counts 1 +
the companions of its first cable car leg), and, from the cost model, the passengers and the fare revenue of the buses
(scaled to the full population). The mode shares and the share of the pt trips are ratios of the agents' trips.

The label of a variant is its run id; a run without a run id is labelled by the name of its cable car file
(cablecar.cablecarFile of its output config, without the extension), and one without either by its directory. The
labels have to differ, and none may be base, the name of the column of the base run. A note on stderr says how many
labels come from each source. The base has to be a run without a cable car: its cablecar_costs.csv has no cable car
line, and the file of every variant has one, with the lines of its cablecar_stats.csv.
"""

from __future__ import annotations

import argparse
import math
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

# python -I leaves the directory of the script off sys.path; runio lives next to it
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import pandas as pd  # noqa: E402

import runio  # noqa: E402
from runio import RunError, ascii_text, difference, markdown, value  # noqa: E402

CABLECAR_MODE = "cablecar"  # the mode of a cable car line in cablecar_costs.csv (CostModel.CABLECAR_MODE)
BASE_LABEL = "base"  # the column of the base run
GRADES = tuple("ABCDEF")
SHARES_ADD_UP = 1e-3  # the shares of a row of modestats.csv add up to 1, up to this (a writer may round them)

MODESTATS_FILE = "modestats.csv"
STATS_FILE = "cablecar_stats.csv"
MODE_SHIFT_FILE = "cablecar_mode_shift.csv"
STATIONS_FILE = "cablecar_stations.csv"
COSTS_FILE = "cablecar_costs.csv"
SPEC_FILE = "output_cablecar.xml"  # the specification the run used, in the output directory
COST_PARAMETERS_FILE = "output_cablecarCosts.xml"  # the effective cost parameters of the run
# The attributes that name an entry of the cost parameters (the others are what the entry says)
ENTRY_NAMES = ("technology", "priceLevel", "id", "name", "vehicleType")

# The columns that are read; every other column of these files does not matter. The ids are text (runio.TEXT_COLUMNS),
# the other columns have to be numbers: an empty cell is NaN, which a table shows as n/a.
STATS_COLUMNS = ("iteration", "line", "rides", "passengerKm", "transferShare", "ptTripShare", "maxOutside")
STATS_NUMBERS = tuple(c for c in STATS_COLUMNS if c != "line")
MODE_SHIFT_COLUMNS = ("iteration", "line", "modeBefore", "cablecarTrips")
MODE_SHIFT_NUMBERS = ("iteration", "cablecarTrips")
STATION_COLUMNS = ("station", "route", "boardings", "waitMean", "waitP95", *(f"los{g}" for g in GRADES), "maxOutside")
STATION_NUMBERS = tuple(c for c in STATION_COLUMNS if c not in ("station", "route"))
COST_COLUMNS = ("mode", "line", "total", "unsourcedShare", "kWh", "kWhPerPassengerKm", "fareRevenue")
COST_NUMBERS = tuple(c for c in COST_COLUMNS if c not in ("mode", "line"))


# ---------------------------------------------------------------------------------------------------------------
# Reading the runs
# ---------------------------------------------------------------------------------------------------------------

def read(run: runio.RunDir, path: Path, columns, numbers) -> pd.DataFrame:
    """The columns of a file by name; those in numbers have to hold numbers (an empty cell is NaN)."""
    frame = runio.read_table(path, run.delimiter, columns)
    for column in numbers:
        try:
            frame[column] = pd.to_numeric(frame[column])
        except (ValueError, TypeError):
            raise RunError(f"{path}: column {column} has a cell that is not a number") from None
    return frame


def choose_iteration(runs: list[runio.RunDir], given: int | None) -> int:
    """--iteration, else the highest iteration with a cablecar_costs.csv, the file of every run with the analysis on
    (the base has no stations file, which samples.py goes by): the same in every run."""
    return runio.choose_iteration(
        runs, given, COSTS_FILE, f"a {COSTS_FILE}",
        "the analysis writes it in the first and the last iteration and in every writeAnalysisInterval-th one, in a "
        "run with a cable car and in one without, but not with cablecar.analysis off, not after "
        "controller.cleanItersAtEnd=delete and not in a run from before the cost model")


def cablecar_file_name(run: runio.RunDir) -> str | None:
    """The name of the cable car file of the run's output config (cablecar.cablecarFile), without its directory, which
    is written with the separators of the machine that ran it; None if the config has none."""
    value = run.config.get(("cablecar", "cablecarFile"))
    if value is None or value.strip() in ("", "null"):
        return None
    return PureWindowsPath(value.strip()).name or None  # PureWindowsPath knows both separators, whatever the platform


def variant_label(run: runio.RunDir) -> tuple[str, str]:
    """The label of a variant and where it comes from: the run id; without one the name of the cable car file without
    its extension; without that the name of the directory."""
    if run.prefix:
        return run.prefix[:-1], "run id"
    name = cablecar_file_name(run)
    if name:
        return PureWindowsPath(name).stem, "cable car file"
    return run.path.resolve().name, "directory name"


def mode_shares(run: runio.RunDir, iteration: int) -> dict[str, float]:
    """The share of the trips by mode at an iteration: modestats.csv, one column per mode and a row per iteration."""
    path = run.root_file(MODESTATS_FILE)
    table = runio.read_table(path, run.delimiter)
    if "iteration" not in table.columns:
        raise RunError(f"{path}: the file has no column iteration")
    modes = [c for c in table.columns if c != "iteration"]
    for column in table.columns:
        try:
            table[column] = pd.to_numeric(table[column])
        except (ValueError, TypeError):
            raise RunError(f"{path}: column {column} has a cell that is not a number") from None
    rows = table[table["iteration"] == iteration]
    if len(rows) != 1:
        raise RunError(f"{path} has {len(rows)} rows for iteration {iteration}, not one")
    shares = {mode: float(rows[mode].iloc[0]) for mode in modes}
    total = sum(shares.values())
    if not abs(total - 1) <= SHARES_ADD_UP:  # also true for a NaN
        raise RunError(f"{path}: the shares of iteration {iteration} add up to {total:g}, not to 1: is every column "
                       f"but iteration a mode?")
    return shares


@dataclass(frozen=True, eq=False)
class Specification:
    """What the tables need of the run's own output_cablecar.xml: its stops (route, station) and lines, and which of
    them have a waitingAreaCapacity (a line has one if one of its stops has)."""
    name: str
    stops: frozenset
    limited_stops: frozenset
    lines: frozenset
    limited_lines: frozenset


@dataclass(frozen=True, eq=False)
class CablecarData:
    """What a cable car run has besides the modes and the costs: its KPI rows of the iteration, its stations and its
    specification."""
    stats: pd.DataFrame  # cablecar_stats.csv, one row per line
    mode_shift: pd.DataFrame  # cablecar_mode_shift.csv, rows per line and mode before
    stations: pd.DataFrame  # cablecar_stations.csv, one row per stop facility
    spec: Specification


@dataclass(frozen=True, eq=False)
class RunData:
    """One iteration of a run: what the tables read."""
    run: runio.RunDir
    iteration: int
    sample: float
    seed: str
    cablecar_file: str | None
    modes: dict  # the share of the trips by mode
    costs: pd.DataFrame  # cablecar_costs.csv, one row per line
    cost_parameters: dict | None  # the entries of output_cablecarCosts.xml; None if the run has no such file
    cablecar: CablecarData | None  # None in a run without a cable car


@dataclass(frozen=True, eq=False)
class Variant:
    data: RunData
    label: str
    source: str  # where the label comes from: run id, cable car file or directory name


@dataclass(frozen=True, eq=False)
class Comparison:
    iteration: int
    base: RunData
    variants: list


def rows_of(frame: pd.DataFrame, iteration: int) -> pd.DataFrame:
    return frame[frame["iteration"] == iteration]


def read_specification(run: runio.RunDir) -> Specification:
    """The stops and lines of the run's own output_cablecar.xml, and which of them have a waitingAreaCapacity."""
    path = run.root_file(SPEC_FILE)
    if not path.exists():
        raise RunError(f"{run.path} has no {path.name}, the specification the run used")
    try:
        spec = runio.cablecar_spec(path)
        stops = {(route_id, stop["station"]) for route_id, route in spec["routes"].items() for stop in route["stops"]}
    except (ET.ParseError, KeyError, TypeError, ValueError) as e:
        raise RunError(f"{path} cannot be read as a cable car specification ({type(e).__name__}: {e})") from None
    limited = {(route_id, stop["station"]) for route_id, route in spec["routes"].items() for stop in route["stops"]
               if stop.get("waitingAreaCapacity")}
    limited_lines = {line["id"] for line in spec["lines"]
                     if any((route, stop["station"]) in limited for route in line["routes"]
                            for stop in spec["routes"][route]["stops"])}
    lines = frozenset(line["id"] for line in spec["lines"])
    return Specification(path.name, frozenset(stops), frozenset(limited), lines, frozenset(limited_lines))


def check_against_specification(spec: Specification, stats: pd.DataFrame, stats_path: Path, stations: pd.DataFrame,
                                stations_path: Path) -> None:
    """The files and the specification have to agree: every stop and line is in the specification, and where it gives no
    waitingAreaCapacity nobody is outside (the files write 0 there, which a table then reads as n/a)."""
    rows = stations.to_dict("records")
    unknown = sorted(f"{r['station']}/{r['route']}" for r in rows if (r["route"], r["station"]) not in spec.stops)
    if unknown:
        raise RunError(f"{stations_path}: the stops {', '.join(unknown)} are not in {spec.name}")
    for r in rows:
        if (r["route"], r["station"]) not in spec.limited_stops and r["maxOutside"] > 0:
            raise RunError(f"{stations_path}: {r['station']}/{r['route']} has maxOutside {r['maxOutside']:g}, but "
                           f"{spec.name} gives that stop no waitingAreaCapacity")
    unknown = sorted(set(stats["line"]) - spec.lines)
    if unknown:
        raise RunError(f"{stats_path}: the line {unknown[0]} is not in {spec.name}")
    for r in stats.to_dict("records"):
        if r["line"] not in spec.limited_lines and r["maxOutside"] > 0:
            raise RunError(f"{stats_path}: the line {r['line']} has maxOutside {r['maxOutside']:g}, but {spec.name} "
                           f"gives none of its stops a waitingAreaCapacity")


def cost_parameters(path: Path) -> dict[str, dict[str, str]] | None:
    """The entries of an output_cablecarCosts.xml: the path of an entry (its tags, each with the values of the
    attributes that name it) and what the entry says (its other attributes). None for a run that has no such file."""
    if not path.exists():
        return None
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        raise RunError(f"{path} is not well-formed XML ({e})") from None
    entries: dict[str, dict[str, str]] = {}

    def add(element, parent: str) -> None:
        key = (parent + "/" if parent else "") + element.tag
        key += "".join(f"[{element.get(name)}]" for name in ENTRY_NAMES if element.get(name) is not None)
        unique, copies = key, 1
        while unique in entries:  # the same entry twice: both are kept, so that no difference is lost
            copies += 1
            unique = f"{key}#{copies}"
        entries[unique] = {name: text for name, text in element.attrib.items() if name not in ENTRY_NAMES}
        for child in element:
            add(child, key)

    add(root, "")
    return entries


def shortened(text: str | None, limit: int = 40) -> str:
    if text is None:
        return "(none)"
    return text if len(text) <= limit else text[:limit - 3] + "..."


def parameter_differences(base: dict, other: dict, other_label: str) -> list[str]:
    """The entries that differ between the cost parameters of the base and of another run, one text each."""
    found = []
    for key in sorted(set(base) | set(other)):
        if key not in other:
            found.append(f"{key} only in {BASE_LABEL}")
        elif key not in base:
            found.append(f"{key} only in {other_label}")
        elif base[key] != other[key]:
            changed = ", ".join(f"{name} {shortened(base[key].get(name))} -> {shortened(other[key].get(name))}"
                                for name in sorted(set(base[key]) | set(other[key]))
                                if base[key].get(name) != other[key].get(name))
            found.append(f"{key}: {changed}")
    return found


def load_cablecar(run: runio.RunDir, iteration: int, cost_lines: set) -> CablecarData:
    """The KPI rows of the iteration, which have to be about the lines that the costs name, and the stations file."""
    stats_path = run.root_file(STATS_FILE)
    stats = rows_of(read(run, stats_path, STATS_COLUMNS, STATS_NUMBERS), iteration)
    if stats.empty:
        raise RunError(f"{stats_path} has no row for iteration {iteration}")
    for line, rows in stats["line"].value_counts().items():
        if rows != 1:
            raise RunError(f"{stats_path} has {rows} rows for the line {line} at iteration {iteration}, not one")
    if set(stats["line"]) != cost_lines:
        raise RunError(f"{run.path}: {STATS_FILE} has the lines {', '.join(sorted(stats['line']))}, but {COSTS_FILE} "
                       f"has the cable car lines {', '.join(sorted(cost_lines))}")
    shift_path = run.root_file(MODE_SHIFT_FILE)
    shift = rows_of(read(run, shift_path, MODE_SHIFT_COLUMNS, MODE_SHIFT_NUMBERS), iteration)
    unknown = sorted(set(shift["line"]) - cost_lines)
    if unknown:
        raise RunError(f"{shift_path} has rows for the line {unknown[0]} at iteration {iteration}, which {STATS_FILE} "
                       f"does not have")
    stations_path = run.file(iteration, STATIONS_FILE)
    stations = read(run, stations_path, STATION_COLUMNS, STATION_NUMBERS)
    spec = read_specification(run)
    check_against_specification(spec, stats, stats_path, stations, stations_path)
    return CablecarData(stats.reset_index(drop=True), shift.reset_index(drop=True), stations, spec)


def load_run(run: runio.RunDir, iteration: int, with_cablecar: bool) -> RunData:
    """The modes, the costs and, for a cable car run, the KPI files of an iteration."""
    size = run.param("cablecar", "sampleSize")
    try:
        sample = float(size)
    except ValueError:
        raise RunError(f"{run.path}: cablecar.sampleSize is {size!r}, not a number") from None
    modes = mode_shares(run, iteration)
    costs_path = run.file(iteration, COSTS_FILE)
    costs = read(run, costs_path, COST_COLUMNS, COST_NUMBERS)
    on = costs["mode"] == CABLECAR_MODE  # a cable car line has its specification id, a bus its transit line id
    for lines in (costs["line"][on], costs["line"][~on]):
        twice = lines[lines.duplicated()]
        if len(twice):
            raise RunError(f"{costs_path}: the line {twice.iloc[0]} has more than one row")
    cost_lines = set(costs["line"][on])
    if with_cablecar and not cost_lines:
        raise RunError(f"{run.path} has no cable car line in its {COSTS_FILE} (mode {CABLECAR_MODE}): is it a run with "
                       f"a cable car?")
    if not with_cablecar and cost_lines:
        raise RunError(f"{run.path} is given as the base, but its {COSTS_FILE} has the cable car lines "
                       f"{', '.join(sorted(cost_lines))}: the base has to be a run without a cable car")
    return RunData(run, iteration, sample, run.param("global", "randomSeed"), cablecar_file_name(run), modes, costs,
                   cost_parameters(run.root_file(COST_PARAMETERS_FILE)),
                   load_cablecar(run, iteration, cost_lines) if with_cablecar else None)


def compare(base: Path, variants: list[Path], given: int | None = None) -> Comparison:
    """Locate the runs, choose the iteration, and read the base and every variant, each with its label."""
    runs = [runio.locate_run(path) for path in [base, *variants]]
    iteration = choose_iteration(runs, given)
    base_data = load_run(runs[0], iteration, with_cablecar=False)
    seen: dict[str, Path] = {}
    labelled = []
    for run in runs[1:]:
        label, source = variant_label(run)
        if label == BASE_LABEL:
            raise RunError(f"the label {BASE_LABEL} is the name of the column of the base run, but {run.path} would "
                           f"be labelled so by its {source}; give it another run id")
        if label in seen:
            raise RunError(f"the label {label} is that of {seen[label]} and of {run.path}; give the runs different "
                           f"run ids")
        seen[label] = run.path
        labelled.append(Variant(load_run(run, iteration, with_cablecar=True), label, source))
    return Comparison(iteration, base_data, labelled)


# ---------------------------------------------------------------------------------------------------------------
# Numbers and tables
# ---------------------------------------------------------------------------------------------------------------

def mode_table(base: RunData, variant: Variant) -> str:
    modes = list(base.modes) + [m for m in variant.data.modes if m not in base.modes]  # the base's order
    rows = []
    for mode in modes:
        a, b = base.modes.get(mode, 0.0), variant.data.modes.get(mode, 0.0)
        rows.append([ascii_text(mode), value("share2", a), value("share2", b), difference("share2", a, b)])
    return markdown("**Mode shares** (share of the trips by main mode; a trip with a cable car ride is a pt trip; "
                    "the difference is in percentage points)", ["mode", BASE_LABEL, ascii_text(variant.label),
                                                              "difference"], rows)


def cablecar_table(variant: Variant) -> str:
    cablecar = variant.data.cablecar
    rows = []
    for r in cablecar.stats.to_dict("records"):
        outside = value("count", r["maxOutside"]) if r["line"] in cablecar.spec.limited_lines else "n/a"
        rows.append([ascii_text(r["line"]), value("count", r["rides"]), value("count", r["passengerKm"]),
                     value("share", r["transferShare"]), value("share", r["ptTripShare"]), outside])
    return markdown("**Cable car line** (the day; rides are persons, companions included; transfer share: rides with "
                    "another transit line directly before or after; share of pt trips: cable car trips over all pt "
                    "trips; max outside: most people waiting outside a full waiting area, n/a for a line none of "
                    "whose stops has a waitingAreaCapacity in output_cablecar.xml, because the file then says 0 for "
                    "no limit)",
                    ["line", "rides", "passenger-km", "transfer share", "share of pt trips", "max outside"], rows,
                    text_columns=1)


def mode_before_table(variant: Variant) -> str:
    cablecar = variant.data.cablecar
    rows = []
    for line in cablecar.stats["line"]:
        mine = cablecar.mode_shift[cablecar.mode_shift["line"] == line].to_dict("records")
        total = sum(r["cablecarTrips"] for r in mine)
        if not mine:
            rows.append([ascii_text(line), "no cable car trips", "0", "n/a"])
        for r in mine:
            share = r["cablecarTrips"] / total if total else math.nan
            rows.append([ascii_text(line), ascii_text(r["modeBefore"]), value("count", r["cablecarTrips"]),
                         value("share", share)])
    return markdown("**Mode before** (cable car trips of the day by the mode of the same trip in the first iteration "
                    "of the run; an agent's trip counts with the companions of its first cable car leg)",
                    ["line", "mode before", "cable car trips", "share"], rows, text_columns=2)


def station_table(variant: Variant) -> str:
    cablecar = variant.data.cablecar
    rows = []
    for r in cablecar.stations.to_dict("records"):
        limited = (r["route"], r["station"]) in cablecar.spec.limited_stops
        outside = value("count", r["maxOutside"]) if limited else "n/a"
        rows.append([ascii_text(f"{r['station']} / {r['route']}"), value("count", r["boardings"]),
                     value("seconds", r["waitMean"]), value("seconds", r["waitP95"]),
                     *(value("share", r[f"los{g}"]) for g in GRADES), outside])
    return markdown("**Waits and level of service per station and direction** (boarded persons, companions included; "
                    "LOS shares of the waits of trips under 60 min and of the censored people; max outside: most "
                    "people waiting outside a full waiting area, n/a at a stop without a waitingAreaCapacity in "
                    "output_cablecar.xml, because the file then says 0 for no limit, not for nobody outside; other "
                    "n/a: no value in the file, because nobody boarded or no wait counts in a share)",
                    ["station / route", "boardings", "mean wait (s)", "95th-percentile wait (s)",
                     *(f"LOS {g}" for g in GRADES), "max outside"], rows, text_columns=1)


def cablecar_cost_table(variant: Variant) -> str:
    costs = variant.data.costs
    rows = [[ascii_text(r["line"]), value("count", r["total"]), value("share", r["unsourcedShare"]),
             value("count", r["kWh"]), value("ratio", r["kWhPerPassengerKm"])]
            for r in costs[costs["mode"] == CABLECAR_MODE].to_dict("records")]
    return markdown("**Cable car costs and energy** (per simulated day; USD of the price base of the cost file; "
                    "unsourced share: the share of the cost that rests on parameters without a source, see "
                    "docs/costs.md)",
                    ["line", "cost per day (USD)", "unsourced share", "energy (kWh)",
                     "energy per passenger-km (kWh)"], rows, text_columns=1)


def by_line(costs: pd.DataFrame, column: str) -> dict[str, float]:
    """The column by line for every line that is not a cable car line."""
    other = costs[costs["mode"] != CABLECAR_MODE]
    return {line: float(x) for line, x in zip(other["line"], other[column])}


def other_lines_table(base: RunData, variant: Variant) -> str:
    a, b = by_line(base.costs, "total"), by_line(variant.data.costs, "total")
    rows = [[ascii_text(line), value("count", a.get(line)), value("count", b.get(line)),
             difference("count", a.get(line), b.get(line))] for line in sorted(set(a) | set(b))]
    all_a, all_b = sum(a.values()), sum(b.values())
    rows.append(["all other pt lines", value("count", all_a), value("count", all_b), difference("count", all_a, all_b)])
    return markdown("**Costs of the other pt lines** (USD per simulated day; the cable car is not one of them; n/a: "
                    "the line did not run, and counts as 0 in the sum)",
                    ["line", BASE_LABEL, ascii_text(variant.label), "difference"], rows)


def revenue(costs: pd.DataFrame) -> tuple[float, float]:
    """The fare revenue of the cable car lines and of the other lines."""
    on = costs["mode"] == CABLECAR_MODE
    return (sum(float(x) for x in costs["fareRevenue"][on]), sum(float(x) for x in costs["fareRevenue"][~on]))


def fare_table(base: RunData, variant: Variant) -> str:
    (base_cc, base_other), (cc, other) = revenue(base.costs), revenue(variant.data.costs)
    rows = [[name, value("count", a), value("count", b), difference("count", a, b)] for name, a, b in
            (("cable car", base_cc, cc), ("other pt lines", base_other, other),
             ("all pt lines", base_cc + base_other, cc + other))]
    return markdown("**Fare revenue** (USD per simulated day; the fare of a trip is shared among its rides by "
                    "passenger-km)", ["lines", BASE_LABEL, ascii_text(variant.label), "difference"], rows)


def seed_text(c: Comparison) -> str:
    seeds = [c.base.seed] + [v.data.seed for v in c.variants]
    return ("seeds " if len(set(seeds)) > 1 else "seed ") + runio.seed_text(seeds, ", ")


def intro(c: Comparison) -> str:
    runs = ", ".join(ascii_text(v.label) + (f" ({ascii_text(v.data.cablecar_file)})" if v.data.cablecar_file else "")
                     for v in c.variants)
    return (f"Sioux Falls v2 runs at iteration {c.iteration}: the cable car runs {runs} against the base run "
            f"{ascii_text(c.base.run.label)}, which has no cable car ({ascii_text(seed_text(c))}). The difference is "
            f"the cable car run minus the base run: shares in percentage points (pp), amounts in USD per day with the "
            f"relative difference in %. Rides, boardings, waits and trips are persons, companions of a sample run "
            f"included, as the analysis writes them; the script weights nothing.")


def report(c: Comparison) -> str:
    """The markdown: a paragraph that says what was compared and how to read the difference, then the seven tables of
    every variant. The text is ASCII only, whatever the ids of the runs are."""
    parts = [intro(c)]
    for variant in c.variants:
        parts.append(f"### {ascii_text(variant.label)}")
        parts += [mode_table(c.base, variant), cablecar_table(variant), mode_before_table(variant),
                  station_table(variant), cablecar_cost_table(variant), other_lines_table(c.base, variant),
                  fare_table(c.base, variant)]
    return "\n\n".join(parts) + "\n"


# ---------------------------------------------------------------------------------------------------------------
# The script
# ---------------------------------------------------------------------------------------------------------------

def run_facts(d: RunData) -> list[str]:
    return [f"run id {d.run.prefix[:-1]}" if d.run.prefix else "no run id", f"iteration {d.iteration}",
            f"sample size {d.sample:g}", f"seed {d.seed}"]


def who_notes(c: Comparison) -> list[str]:
    """What was compared, and where each label comes from, with the rate of each source: the cable car file and the
    directory only stand in for a missing run id."""
    notes = [f"{BASE_LABEL}: {c.base.run.path}  ({', '.join(run_facts(c.base))})"]
    for v in c.variants:
        facts = run_facts(v.data)
        facts[1:1] = [f"label from the {v.source}", f"cable car file {v.data.cablecar_file or 'unknown'}"]
        notes.append(f"{v.label}: {v.data.run.path}  ({', '.join(facts)})")
    sources = [v.source for v in c.variants]
    notes.append(f"labels: {sources.count('run id')} of {len(sources)} cable car runs labelled by the run id, "
                 f"{sources.count('cable car file')} by the cable car file, {sources.count('directory name')} by the "
                 f"directory name")
    return notes


def doubt_notes(c: Comparison, given: int | None) -> list[str]:
    """What to keep in mind when reading the differences: a run that ended before its last iteration, and runs that
    differ in the seed or the sample size."""
    notes = []
    for d in [c.base] + [v.data for v in c.variants]:
        last = d.run.config.get(("controller", "lastIteration"))
        if given is None and last is not None and last.strip().isdigit() and int(last) != d.iteration:
            notes.append(f"note: {d.run.path}: controller.lastIteration is {last}, but the highest iteration with "
                         f"analysis files is {d.iteration}")
    for what, name, of in (("seeds", "seed", str), ("sample sizes", "sample", lambda x: f"{x:g}")):
        values = [(BASE_LABEL, getattr(c.base, name))] + [(v.label, getattr(v.data, name)) for v in c.variants]
        if len({x for _, x in values}) > 1:
            shown = ", ".join(f"{k}: {of(x)}" for k, x in values)
            notes.append(f"note: the runs have different {what} ({shown})")
    return notes


def cost_parameter_notes(c: Comparison) -> list[str]:
    """Whether the variants used the cost parameters of the base, which the costs of the other pt lines need to be
    comparable: the rate, and a note for every difference or missing file. None of them stops the script."""
    base = c.base.cost_parameters
    if base is None:
        return [f"note: {BASE_LABEL} has no {COST_PARAMETERS_FILE} (a run from before it was written): whether the "
                f"cable car runs used its cost parameters is not known"]
    notes, same = [], 0
    for v in c.variants:
        mine = v.data.cost_parameters
        if mine is None:
            notes.append(f"note: {v.label} has no {COST_PARAMETERS_FILE} (a run from before it was written): "
                         f"whether it used the cost parameters of {BASE_LABEL} is not known")
            continue
        found = parameter_differences(base, mine, v.label)
        if not found:
            same += 1
            continue
        notes.append(f"note: the cost parameters of {v.label} differ from those of {BASE_LABEL} "
                     f"({COST_PARAMETERS_FILE}): {len(found)} of {len(set(base) | set(mine))} entries differ, so the "
                     f"costs of the other pt lines are not compared under the same parameters; first: "
                     + "; ".join(found[:3]))
    return [f"cost parameters: {same} of {len(c.variants)} cable car runs have the same {COST_PARAMETERS_FILE} as "
            f"{BASE_LABEL} ({len(base)} entries)"] + notes


def stand_in_notes(c: Comparison) -> list[str]:
    """Where a table puts 0 for what a run does not have, with the rate: a mode that a modestats.csv does not list has
    not occurred (share 0), and a transit line that ran in one run only counts as 0 in the sum of the other pt lines."""
    notes = []
    for v in c.variants:
        for mode in v.data.modes:
            if mode not in c.base.modes:
                notes.append(f"note: mode {mode} is not in the {MODESTATS_FILE} of {BASE_LABEL}: its share counts as 0")
        for mode in c.base.modes:
            if mode not in v.data.modes:
                notes.append(f"note: mode {mode} is not in the {MODESTATS_FILE} of {v.label}: its share counts as 0")
    notes = notes or [f"modes: {', '.join(c.base.modes)} in every {MODESTATS_FILE}"]
    base_lines = set(by_line(c.base.costs, "total"))
    counts = []
    for v in c.variants:
        lines = set(by_line(v.data.costs, "total"))
        counts.append(f"{len(lines)} in {v.label} ({len(base_lines & lines)} in both)")
    return notes + [f"other pt lines: {len(base_lines)} in {BASE_LABEL}, " + ", ".join(counts)]


def run_notes(c: Comparison, given: int | None) -> list[str]:
    """The lines for stderr, which keep stdout a markdown document."""
    return who_notes(c) + doubt_notes(c, given) + cost_parameter_notes(c) + stand_in_notes(c)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, required=True,
                        help="output directory of the base run, a run without a cable car")
    parser.add_argument("variants", type=Path, nargs="+", help="output directory of a cable car run")
    parser.add_argument("--iteration", type=int, help="iteration to compare (default: the highest one with analysis "
                        "files, the same in every run)")
    args = parser.parse_args(argv)
    # stdout is a markdown document of plain ASCII, so it writes plain line feeds on every platform; stderr names paths
    # and run ids, which may have any character, and must not stop on one
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(newline="\n")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        comparison = compare(args.base, args.variants, args.iteration)
    except RunError as e:
        raise SystemExit(f"error: {e}") from None
    for line in run_notes(comparison, args.iteration):
        print(line, file=sys.stderr)
    print(report(comparison), end="", flush=True)


if __name__ == "__main__":
    main()
