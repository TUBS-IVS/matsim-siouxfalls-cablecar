"""Tests for samples.py, the sample fidelity figures.

The runs are synthetic and tiny: one line A - B with two routes, 3-seat cabins and two boarding facilities, A on route
AB and B on route BA. Every expected number is worked out by hand in the test, so the tests pin the computations: a
companion is a person, the 95th percentile is the nearest rank of the Java evaluator, the peak queue is the largest
per-minute maximum, and the occupancy comes from the visit-closed events. The readers themselves are tested in
test_runio.py.
"""

import gzip
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import runio
import samples
from runio import RunError

HERE = Path(__file__).resolve().parent
GRADES = "ABCDEF"

SPEC = """<?xml version="1.0" encoding="UTF-8"?>
<cablecar>
	<cabinType id="cabin3" capacity="3"/>
	<station id="A" name="Alpha" x="0" y="0"/>
	<station id="B" name="Beta" x="1000" y="0"/>
	<line id="L1" cabinType="cabin3">
		<section id="AB" from="A" to="B" travelTimeSeconds="100" distanceMeters="1000"/>
		<route id="AB" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="12.0">
			<stop station="A" boardingOpen="0.0" boardingClose="12.0"/>
			<stop station="B" alightingClose="8.0"/>
		</route>
		<route id="BA" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="12.0">
			<stop station="B" boardingOpen="0.0" boardingClose="12.0"/>
			<stop station="A" alightingClose="8.0"/>
		</route>
	</line>
</cablecar>
"""

PASSENGER_COLUMNS = ["person", "station", "route", "stopFacility", "vehicle", "queueEntry", "serviceStart",
                     "serviceEnd", "boarded", "cabinDeparture", "wait", "tripDuration", "los", "state", "censored"]
QUEUE_COLUMNS = ["station", "route", "minute", "queueEntries", "servicesStarted", "rho", "meanWaiting", "maxWaiting",
                 "waitingAtEnd"]
STATION_COLUMNS = ["station", "route", "stopFacility", "boardings", "alightings", "waitMean", "waitP95", "maxWaiting",
                   "losA", "losB", "losC", "losD", "losE", "losF", "censored", "meanOccupancyAtDeparture"]


# --- building synthetic runs -----------------------------------------------------------------------------------

def respec(stations=("A", "B"), routes=("AB", "BA")):
    """SPEC with other ids: station A and B and the routes AB and BA are renamed to the given ids."""
    a, b = stations
    ab, ba = routes
    return (SPEC.replace('id="AB"', f'id="{ab}"').replace('id="BA"', f'id="{ba}"').replace('id="A"', f'id="{a}"')
            .replace('id="B"', f'id="{b}"').replace('from="A" to="B"', f'from="{a}" to="{b}"')
            .replace('station="A"', f'station="{a}"').replace('station="B"', f'station="{b}"'))


def facility_id(station, route):
    return f"cc_{route}_{station}"


def write_csv(path, columns, rows, delimiter=";"):
    lines = [delimiter.join(columns)]
    for row in rows:
        lines.append(delimiter.join("" if row.get(c) is None else str(row[c]) for c in columns))
    text = "\n".join(lines) + "\n"
    if path.suffix == ".gz":
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.write(text)
    else:
        path.write_text(text, encoding="utf-8")


def passenger(person, wait, los="A", state="BOARDED", station="A", route="AB"):
    return dict(person=person, station=station, route=route, stopFacility=facility_id(station, route),
                vehicle="cc_x_1", queueEntry=25000, serviceStart=25000 + wait, serviceEnd=25001 + wait,
                boarded=25001 + wait, cabinDeparture=25010 + wait, wait=wait, tripDuration=600, los=los,
                state=state, censored=str(state != "BOARDED").lower())


def queue_row(minute, max_waiting, at_end=0, station="A", route="AB"):
    return dict(station=station, route=route, minute=minute, queueEntries=0, servicesStarted=0, rho=0,
                meanWaiting=0, maxWaiting=max_waiting, waitingAtEnd=at_end)


def station_row(station, route, **values):
    row = dict(station=station, route=route, stopFacility=facility_id(station, route), boardings=0, alightings=0,
               maxWaiting=0, censored=0, losA="", losB="", losC="", losD="", losE="", losF="")
    row.update(values)
    return row


def stations_rows(**by_facility):
    """The four stops of the line; the boarding ones get their values, the others are empty."""
    rows = []
    for station, route in (("A", "AB"), ("B", "AB"), ("B", "BA"), ("A", "BA")):
        rows.append(station_row(station, route, **by_facility.get(f"{station}{route}", {})))
    return rows


def event_lines(visits):
    """An events file with cable car visits among other events; visits is a list of (facility, occupancy)."""
    lines = ['<?xml version="1.0" encoding="utf-8"?>', '<events version="1.0">',
             '\t<event time="21600.0" type="actend" person="p1" link="7" actType="home"  />']
    for k, (stop, occupancy) in enumerate(visits):
        lines.append(f'\t<event time="{21600.0 + k}" type="cablecarStopVisitClosed" vehicle="cc_x_{k}" stop="{stop}" '
                     f'boarded="0" alighted="0" occupancy="{occupancy}" stillWaiting="0" reason="QUEUE_EMPTY"  />')
        lines.append(f'\t<event time="{21600.0 + k}" type="VehicleDepartsAtFacility" vehicle="cc_x_{k}" '
                     f'facility="{stop}" delay="0.0"  />')
    lines += ['\t<event time="80000.0" type="actstart" person="p1" link="7" actType="home"  />', "</events>"]
    return "\n".join(lines) + "\n"


def write_iteration(run, prefix, iteration, *, passengers, queue, visits, stations=None, events="gz", delimiter=";"):
    """The analysis files and the events file of one iteration (events: gz, zst, plain or None)."""
    directory = run / "ITERS" / f"it.{iteration}"
    directory.mkdir(parents=True)
    write_csv(directory / f"{prefix}{iteration}.cablecar_stations.csv", STATION_COLUMNS,
              stations if stations is not None else stations_rows(), delimiter)
    write_csv(directory / f"{prefix}{iteration}.cablecar_passengers.csv.gz", PASSENGER_COLUMNS, passengers, delimiter)
    write_csv(directory / f"{prefix}{iteration}.cablecar_queue_per_minute.csv", QUEUE_COLUMNS, queue, delimiter)
    text = event_lines(visits)
    if events == "gz":
        (directory / f"{prefix}{iteration}.events.xml.gz").write_bytes(gzip.compress(text.encode("utf-8")))
    elif events == "zst":
        import zstandard
        (directory / f"{prefix}{iteration}.events.xml.zst").write_bytes(
            zstandard.ZstdCompressor().compress(text.encode()))
    elif events == "plain":
        (directory / f"{prefix}{iteration}.events.xml").write_text(text, encoding="utf-8")


def write_run(root, name, *, sample, passengers, queue, visits, stations=None, run_id="auto", iterations=(2,),
              last_iteration=None, events="gz", delimiter=";", seed=4711, spec=SPEC):
    """A run directory like the one MATSim writes: the output config and spec, and the analysis files and the events
    file of every iteration given."""
    run = root / name
    run.mkdir(parents=True)
    run_id = name if run_id == "auto" else run_id
    prefix = "" if run_id is None else f"{run_id}."
    last = max(iterations) if last_iteration is None else last_iteration
    (run / f"{prefix}output_config.xml").write_text(
        '<?xml version="1.0" ?>\n<!DOCTYPE config SYSTEM "http://www.matsim.org/files/dtd/config_v2.dtd">\n<config>\n'
        f'\t<module name="cablecar" >\n\t\t<param name="sampleSize" value="{sample}" />\n\t</module>\n'
        f'\t<module name="controller" >\n\t\t<param name="lastIteration" value="{last}" />\n'
        f'\t\t<param name="runId" value="{"null" if run_id is None else run_id}" />\n\t</module>\n'
        f'\t<module name="global" >\n\t\t<param name="defaultDelimiter" value="{delimiter}" />\n'
        f'\t\t<param name="randomSeed" value="{seed}" />\n\t</module>\n</config>\n', encoding="utf-8")
    (run / f"{prefix}output_cablecar.xml").write_text(spec, encoding="utf-8")
    for iteration in iterations:
        write_iteration(run, prefix, iteration, passengers=passengers, queue=queue, visits=visits, stations=stations,
                        events=events, delimiter=delimiter)
    return run


# The canonical pair. 100 % run, facility A/AB: five boarded persons with the waits 0, 0, 10, 20 and 350 s (one of
# them on a trip of 60 min or more, so without a grade) and one person still waiting at the end. Facility B/BA: two.
FULL_A = [passenger("f1", 0), passenger("f2", 0), passenger("f3", 10), passenger("f4", 350, "B"),
          passenger("f5", 20, los=None), passenger("f6", 5000, "F", "WAITING_AT_END")]
FULL_B = [passenger("g1", 0, station="B", route="BA"), passenger("g2", 2, station="B", route="BA")]
FULL_QUEUE = ([queue_row(1000, 1, 0), queue_row(1001, 4, 2), queue_row(1002, 2, 2), queue_row(1003, 4, 0)]
              + [queue_row(1000, 1, 0, station="B", route="BA")])
FULL_VISITS = ([("cc_AB_A", o) for o in (0, 0, 0, 1, 2, 3)] + [("cc_BA_B", o) for o in (0, 0, 1, 1)]
               + [("cc_AB_B", 0)] * 2)  # the visits of the terminus, which does not board, are left out
FULL_STATIONS = stations_rows(
    AAB=dict(boardings=5, waitMean=76, waitP95=350, maxWaiting=4, losA=0.6, losB=0.2, losC=0, losD=0, losE=0,
             losF=0.2, censored=1, meanOccupancyAtDeparture=1.0),
    BBA=dict(boardings=2, waitMean=1, waitP95=2, maxWaiting=1, losA=1, losB=0, losC=0, losD=0, losE=0, losF=0,
             censored=0, meanOccupancyAtDeparture=0.5))


def group(agent, waits, station="A", route="AB"):
    """An agent and its companions, one row each: the first wait is the agent's, the others the companions' ."""
    people = [agent] + [f"{agent}#c{k}" for k in range(1, len(waits))]
    return [passenger(p, w, station=station, route=route) for p, w in zip(people, waits)]


# 10 % run: a group of ten (the agent and nine companions) at each facility
SAMPLE_A = group("s1", range(10))
SAMPLE_B = group("s2", [0] * 9 + [4], station="B", route="BA")
SAMPLE_QUEUE = ([queue_row(1000, 10, 8), queue_row(1001, 6, 0)]
                + [queue_row(1000, 2, 0, station="B", route="BA")])
SAMPLE_VISITS = ([("cc_AB_A", o) for o in (0, 0, 0, 3, 3, 3, 3)] + [("cc_BA_B", o) for o in (0, 1, 1, 1, 1, 1, 3)])
SAMPLE_STATIONS = stations_rows(
    AAB=dict(boardings=10, waitMean=4.5, waitP95=9, maxWaiting=10, losA=1, losB=0, losC=0, losD=0, losE=0, losF=0,
             censored=0, meanOccupancyAtDeparture=12 / 7),
    BBA=dict(boardings=10, waitMean=0.4, waitP95=4, maxWaiting=2, losA=1, losB=0, losC=0, losD=0, losE=0, losF=0,
             censored=0, meanOccupancyAtDeparture=8 / 7))


def changed(rows, index, column, value):
    """Copies of the stations rows with one value changed; row 0 is A/AB."""
    rows = [dict(r) for r in rows]
    rows[index][column] = value
    return rows


def canonical_pair(root, full_stations=FULL_STATIONS, sample_stations=SAMPLE_STATIONS, full_id="auto",
                   sample_id="auto", **both):
    full = write_run(root, "full", sample=1.0, passengers=FULL_A + FULL_B, queue=FULL_QUEUE, visits=FULL_VISITS,
                     stations=full_stations, run_id=full_id, **both)
    sample = write_run(root, "sample", sample=0.1, passengers=SAMPLE_A + SAMPLE_B, queue=SAMPLE_QUEUE,
                       visits=SAMPLE_VISITS, stations=sample_stations, run_id=sample_id, **both)
    return full, sample


def pair_without_boardings_at_b(root, empty):
    """The canonical pair, but nobody boards at B/BA in one run ("full" or "sample"): its cabins still visit the
    stop, and there is no queue and no wait."""
    def run(name, size, a_rows, b_rows, queue, visits, stations):
        if name == empty:
            stations = [dict(r) for r in stations]
            stations[2] = station_row("B", "BA", boardings=0, maxWaiting=0, censored=0, meanOccupancyAtDeparture=0.0)
            b_rows = []
            queue = [r for r in queue if r["station"] == "A"]
            visits = [v for v in visits if v[0] != "cc_BA_B"] + [("cc_BA_B", 0)] * 4
        return write_run(root, name, sample=size, passengers=a_rows + b_rows, queue=queue, visits=visits,
                         stations=stations)

    return (run("full", 1.0, FULL_A, FULL_B, FULL_QUEUE, FULL_VISITS, FULL_STATIONS),
            run("sample", 0.1, SAMPLE_A, SAMPLE_B, SAMPLE_QUEUE, SAMPLE_VISITS, SAMPLE_STATIONS))


def load(run, iteration=2):
    return samples.load_run(runio.locate_run(run), iteration)


def facility_of(data, station, route):
    return next(f for f in samples.facilities(data.spec) if (f.station, f.route) == (station, route))


# --- the facilities ----------------------------------------------------------------------------------------------

def spec_of(stops, capacity=None):
    """The parts of a parsed spec that facilities() reads: one line with one route over the given stops."""
    return dict(lines=[dict(id="L", cabinType="c", routes=["R"], sections=[])], capacity={"c": 6} if capacity is None
                else capacity, routes={"R": dict(line="L", stops=stops)})


def test_a_stop_boards_if_the_spec_gives_it_a_boarding_window():
    # Y only alights; Z is the last stop and boards (a round trip): the Java reader asks for boardingOpen
    stops = [dict(station="X", boardingOpen="0"), dict(station="Y", alightingClose="8"),
             dict(station="Z", boardingOpen="0", alightingClose="8")]
    found = samples.facilities(spec_of(stops))
    assert [(f.station, f.route, f.capacity) for f in found] == [("X", "R", 6), ("Z", "R", 6)]
    assert [f.label for f in found] == ["X · X → Z", "Z · X → Z"]
    assert [f.table_label for f in found] == ["X / X -> Z", "Z / X -> Z"]
    assert [f.key for f in found] == ["X/R", "Z/R"]


def test_the_table_label_is_ascii_whatever_the_ids():
    found = samples.facilities(spec_of([dict(station="Zürich", boardingOpen="0"), dict(station="Bern")]))
    assert found[0].label == "Zürich · Zürich → Bern"  # the figures can show it
    # the tables show an escape, never a letter that a shell would garble
    assert found[0].table_label == "Z\\xfcrich / Z\\xfcrich -> Bern"


def test_a_spec_without_a_boarding_stop_or_with_an_unknown_cabin_is_an_error():
    with pytest.raises(RunError, match="no stop that boards"):
        samples.facilities(spec_of([dict(station="X", alightingClose="8")]))
    with pytest.raises(RunError, match="cabin type 'c'"):
        samples.facilities(spec_of([dict(station="X", boardingOpen="0")], capacity={}))


# --- the 95th percentile ---------------------------------------------------------------------------------------

def test_nearest_rank_is_the_percentile_of_the_java_evaluator():
    # CablecarEvaluator.percentile: element ceil(percent * n / 100) - 1 of the sorted values, in integers
    assert samples.nearest_rank(range(1, 21), 95) == 19  # a linear percentile (numpy) would say 19.05
    assert samples.nearest_rank(range(1, 11), 95) == 10
    assert samples.nearest_rank(range(1, 101), 95) == 95
    assert samples.nearest_rank(range(1, 101), 50) == 50
    assert samples.nearest_rank([5, 1, 4, 2, 3], 95) == 5  # it sorts first
    assert samples.nearest_rank([7], 95) == 7
    assert math.isnan(samples.nearest_rank([], 95))


# --- companions are persons --------------------------------------------------------------------------------------

def test_a_companion_has_its_own_row_and_counts_as_a_person(tmp_path):
    run = write_run(tmp_path, "ten", sample=0.1, passengers=group("a1", range(10)), queue=[], visits=[],
                    stations=stations_rows())
    data = load(run)
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    assert stats.boardings == 10  # not 1: the nine companions are persons, each with a row
    assert stats.companions == 9
    assert stats.wait_mean == pytest.approx(4.5)
    assert stats.wait_p95 == 9  # the 10th of ten waits; a linear percentile would give 8.55
    assert list(stats.waits) == list(range(10))


def test_a_companion_id_that_comes_back_counts_once_per_row(tmp_path):
    # the id carries no leg: an agent who returns to the station while a companion of its earlier leg still waits there
    # has two companions with one id; each row is a person
    rows = [passenger("a1#c1", 2), passenger("a1#c1", 6), passenger("a1", 0)]
    data = load(write_run(tmp_path, "back", sample=0.1, passengers=rows, queue=[], visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    assert stats.boardings == 3
    assert stats.companions == 2


def test_rows_of_another_facility_are_not_counted(tmp_path):
    rows = [passenger("p1", 1), passenger("p2", 2, station="B", route="BA"),
            passenger("p3", 3, station="B", route="AB")]
    data = load(write_run(tmp_path, "mixed", sample=1.0, passengers=rows, queue=[], visits=[]))
    assert samples.measure(data, facility_of(data, "A", "AB")).boardings == 1
    assert samples.measure(data, facility_of(data, "B", "BA")).boardings == 1


# --- waits, censored people and LOS shares -----------------------------------------------------------------------

def test_waits_come_from_the_boarded_persons_and_censored_people_are_counted_apart(tmp_path):
    data = load(write_run(tmp_path, "full", sample=1.0, passengers=FULL_A, queue=[], visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    assert stats.boardings == 5
    assert stats.censored == 1  # the person still waiting at the end is not a boarding and has no finished wait
    assert list(stats.waits) == [0, 0, 10, 20, 350]
    assert stats.wait_mean == pytest.approx(76.0)
    assert stats.wait_p95 == 350  # rank 5 of 5; a linear percentile would give 284


def test_a_person_in_service_at_the_end_is_censored_too(tmp_path):
    rows = [passenger("p1", 4), passenger("p2", 3, "A", "IN_SERVICE_AT_END")]
    data = load(write_run(tmp_path, "end", sample=1.0, passengers=rows, queue=[], visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    assert (stats.boardings, stats.censored) == (1, 1)
    assert list(stats.waits) == [4]
    assert stats.los[0] == 2  # both have a grade: the censored people count in the shares


def test_los_shares_use_the_rows_with_a_grade(tmp_path):
    data = load(write_run(tmp_path, "full", sample=1.0, passengers=FULL_A, queue=[], visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    # five rows have a grade: A, A, A, B and the censored F; the boarded person of a long trip has none and is left out
    assert stats.los_n == 5
    assert [stats.los_share(g) for g in GRADES] == pytest.approx([0.6, 0.2, 0, 0, 0, 0.2])


def test_los_shares_of_a_facility_nobody_uses_are_undefined(tmp_path):
    data = load(write_run(tmp_path, "none", sample=1.0, passengers=[], queue=[], visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    assert stats.boardings == 0
    assert stats.los_n == 0
    assert math.isnan(stats.los_share("A"))
    assert math.isnan(stats.wait_mean) and math.isnan(stats.wait_p95)


def test_an_unknown_los_grade_is_an_error(tmp_path):
    data = load(write_run(tmp_path, "odd", sample=1.0, passengers=[passenger("p1", 1, los="Z")], queue=[], visits=[]))
    with pytest.raises(RunError, match="grade"):
        samples.measure(data, facility_of(data, "A", "AB"))


# --- the peak queue ----------------------------------------------------------------------------------------------

def test_the_peak_queue_is_the_largest_minute_maximum_of_the_facility(tmp_path):
    queue = [queue_row(1000, 1, 0), queue_row(1001, 4, 2), queue_row(1002, 2, 2), queue_row(1003, 4, 0),
             queue_row(1000, 9, 9, station="B", route="BA")]
    data = load(write_run(tmp_path, "queue", sample=1.0, passengers=[], queue=queue, visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    # maxWaiting, not waitingAtEnd (whose largest value is 2): a queue can rise and fall inside one minute
    assert stats.peak_queue == 4
    assert stats.peak_minute == 1001  # the first of the minutes with the peak
    assert samples.measure(data, facility_of(data, "B", "BA")).peak_queue == 9


def test_a_facility_that_never_queues_has_a_peak_queue_of_zero(tmp_path):
    other = [queue_row(5, 1, station="B", route="BA")]
    data = load(write_run(tmp_path, "empty", sample=1.0, passengers=[], queue=other, visits=[]))
    stats = samples.measure(data, facility_of(data, "A", "AB"))
    assert stats.peak_queue == 0
    assert stats.peak_minute is None


# --- occupancy at departure --------------------------------------------------------------------------------------

@pytest.mark.parametrize("events", ["gz", "zst", "plain"])
def test_the_occupancy_distribution_comes_from_the_visit_closed_events(tmp_path, events):
    if events == "zst":
        pytest.importorskip("zstandard")
    data = load(write_run(tmp_path, "occ", sample=1.0, passengers=[], queue=[], visits=FULL_VISITS, events=events))
    a = samples.measure(data, facility_of(data, "A", "AB"))
    assert list(a.occupancy) == [3, 1, 1, 1]  # visits with 0, 1, 2 and 3 on board, capacity 3, empty ones included
    assert a.departures == 6
    assert a.occupancy_mean == pytest.approx(1.0)
    assert a.occupancy_share(0) == pytest.approx(0.5)
    b = samples.measure(data, facility_of(data, "B", "BA"))
    assert list(b.occupancy) == [2, 2, 0, 0]


def test_an_occupancy_above_the_cabin_capacity_is_an_error(tmp_path):
    data = load(write_run(tmp_path, "over", sample=1.0, passengers=[], queue=[], visits=[("cc_AB_A", 4)]))
    with pytest.raises(RunError, match="capacity"):
        samples.measure(data, facility_of(data, "A", "AB"))


def test_missing_events_are_an_error_that_names_the_iteration(tmp_path):
    run = write_run(tmp_path, "noevents", sample=1.0, passengers=[], queue=[], visits=[], events=None)
    with pytest.raises(RunError, match="events.*iteration 2"):
        load(run)


def test_a_truncated_events_file_is_reported_as_truncated_not_as_a_wrong_mean(tmp_path):
    run = write_run(tmp_path, "cut", sample=1.0, passengers=[], queue=[], visits=FULL_VISITS * 30)
    path = run / "ITERS" / "it.2" / "cut.2.events.xml.gz"
    data = path.read_bytes()
    path.write_bytes(data[:len(data) // 2])
    with pytest.raises(RunError, match="cut.2.events.xml.gz is truncated or damaged"):
        load(run)


# --- the check against the stations file ------------------------------------------------------------------------

def test_the_runs_are_checked_against_their_stations_files(tmp_path):
    full, sample = canonical_pair(tmp_path)
    samples.compare(load(full), load(sample))  # consistent: no error


@pytest.mark.parametrize("column, value", [("boardings", 6), ("censored", 0), ("maxWaiting", 5), ("waitMean", 75),
                                           ("waitP95", 20), ("losA", 0.5), ("meanOccupancyAtDeparture", 1.1)])
def test_a_number_that_the_stations_file_does_not_confirm_is_an_error(tmp_path, column, value):
    full, sample = canonical_pair(tmp_path, full_stations=changed(FULL_STATIONS, 0, column, value))
    with pytest.raises(RunError, match=f"A/AB.*{column}"):
        samples.compare(load(full), load(sample))


def test_different_lines_are_not_compared(tmp_path):
    full, _ = canonical_pair(tmp_path)
    other = write_run(tmp_path, "other", sample=0.1, passengers=SAMPLE_A + SAMPLE_B, queue=SAMPLE_QUEUE,
                      visits=SAMPLE_VISITS, stations=SAMPLE_STATIONS, spec=SPEC.replace('capacity="3"', 'capacity="4"'))
    with pytest.raises(RunError, match="same line"):
        samples.compare(load(full), load(other))


# --- difference and number formats ---------------------------------------------------------------------------------

def test_difference_of_counts_is_absolute_and_relative():
    assert samples.difference("count", 819, 850) == "+31 (+3.8 %)"
    assert samples.difference("count", 7, 28) == "+21 (+300 %)"
    assert samples.difference("count", 850, 819) == "-31 (-3.6 %)"
    assert samples.difference("count", 5, 5) == "0"
    assert samples.difference("count", 0, 28) == "+28 (n/a)"  # no relative difference to nothing


def test_difference_of_times_and_shares():
    assert samples.difference("seconds", 1.1, 10.1) == "+9.0 (+818 %)"
    assert samples.difference("seconds", 76.0, 4.5) == "-71.5 (-94.1 %)"
    assert samples.difference("share", 0.9982, 1.0) == "+0.2 pp"  # shares differ in percentage points
    assert samples.difference("share", 0.5, 0.4) == "-10.0 pp"
    assert samples.difference("share", 0.25, 0.25) == "0.0 pp"
    assert samples.difference("persons", 1.0, 12 / 7) == "+0.714 (+71.4 %)"


def test_an_undefined_value_has_no_difference():
    nan = float("nan")
    assert samples.difference("seconds", nan, 3.0) == "n/a"
    assert samples.difference("share", 0.5, nan) == "n/a"
    assert samples.value("seconds", nan) == "n/a"


def test_values_are_formatted_by_kind():
    assert samples.value("count", 1234) == "1,234"
    assert samples.value("seconds", 76.0) == "76.0"
    assert samples.value("share", 0.99822) == "99.8 %"
    assert samples.value("persons", 12 / 7) == "1.714"


def test_a_sample_size_becomes_the_column_label():
    assert samples.percent_label(1.0) == "100 %"
    assert samples.percent_label(0.1) == "10 %"
    assert samples.percent_label(0.25) == "25 %"
    assert samples.percent_label(0.001) == "0.1 %"
    assert samples.percent_label(0.07) == "7 %"


# --- the tables ------------------------------------------------------------------------------------------------

@pytest.fixture
def report(tmp_path):
    full, sample = canonical_pair(tmp_path)
    return samples.report(samples.compare(load(full), load(sample)))


def test_one_markdown_table_per_metric_group(report):
    captions = [line for line in report.splitlines() if line.startswith("**")]
    assert [c.split("**")[1] for c in captions] == ["Boardings", "Peak queue", "Waits", "Level of service",
                                                    "Occupancy at departure"]
    assert report.count("| facility |") == 5


def test_the_boardings_table_counts_the_companions(report):
    assert "| facility | 100 % | 10 % | difference |" in report
    assert "| A / A -> B | 5 | 10 | +5 (+100 %) |" in report  # ten persons at 10 %: the agent and nine companions
    assert "| B / B -> A | 2 | 10 | +8 (+400 %) |" in report


def test_the_companions_are_counted_under_the_boardings_table(report):
    # 7 boardings at 100 % and none of them a companion; 20 at 10 %, of which the nine companions of each of two agents
    assert "Companions are 0 of the 7 boardings of the 100 % run and 18 of the 20 of the 10 % run (90.0 %)." in report


def test_the_peak_queue_table_names_the_minute(report):
    assert "| A / A -> B | 4 at 16:41 | 10 at 16:40 | +6 (+150 %) |" in report
    assert "| B / B -> A | 1 at 16:40 | 2 at 16:40 | +1 (+100 %) |" in report


def test_the_waits_table_has_the_mean_and_the_95th_percentile(report):
    assert "| facility | statistic | 100 % | 10 % | difference |" in report
    assert "| A / A -> B | mean wait (s) | 76.0 | 4.5 | -71.5 (-94.1 %) |" in report
    assert "| A / A -> B | 95th-percentile wait (s) | 350.0 | 9.0 | -341.0 (-97.4 %) |" in report


def test_the_los_table_lists_the_grades_that_occur_and_the_people_behind_them(report):
    assert "| A / A -> B | LOS A | 60.0 % | 100.0 % | +40.0 pp |" in report
    assert "| A / A -> B | LOS B | 20.0 % | 0.0 % | -20.0 pp |" in report
    assert "| A / A -> B | LOS F | 20.0 % | 0.0 % | -20.0 pp |" in report
    assert "| A / A -> B | LOS C |" not in report  # no run has a wait in grade C there
    assert "| A / A -> B | persons in the shares | 5 | 10 | +5 (+100 %) |" in report
    assert "| A / A -> B | of which censored | 1 | 0 | -1 (-100 %) |" in report


def test_the_occupancy_table_has_the_distribution_and_the_mean(report):
    assert "| A / A -> B | departures | 6 | 7 | +1 (+16.7 %) |" in report
    assert "| A / A -> B | 0 on board | 50.0 % | 42.9 % | -7.1 pp |" in report
    assert "| A / A -> B | 3 on board (full) | 16.7 % | 57.1 % | +40.5 pp |" in report
    assert "| A / A -> B | mean on board | 1.000 | 1.714 | +0.714 (+71.4 %) |" in report


def test_the_report_has_nothing_the_five_metrics_do_not_ask_for(report):
    # no pooled rows (their P95 and mean are not in the stations file, so nothing confirms them) and no distance
    assert "all facilities" not in report
    assert "distance" not in report


def test_the_report_says_what_was_compared_and_how_to_read_the_difference(report):
    intro = report.splitlines()[0]
    assert "iteration 2" in intro
    assert "10 % run sample against the 100 % run full" in intro  # the run ids of the synthetic runs
    assert "seed 4711" in intro
    assert "minus" in intro and "percentage points" in intro
    assert "|---|---:|---:|---:|" in report  # the three number columns are right-aligned


def test_the_report_is_ascii_so_that_a_redirect_gives_an_ascii_file_in_bash_and_cmd(report):
    assert report.isascii()  # PowerShell and cmd decode a pipe with the OEM code page: no middle dot, arrow or dash


def test_the_report_is_ascii_even_if_a_run_id_is_not(tmp_path):
    full, sample = canonical_pair(tmp_path, full_id="läuft")
    text = samples.report(samples.compare(load(full), load(sample)))
    assert text.isascii()
    assert "l\\xe4uft" in text.splitlines()[0]  # an escape, not a dropped letter


def test_the_docstring_is_ascii_because_it_is_the_help_text():
    assert samples.__doc__.isascii()


# --- a facility that nobody boards at in one of the runs --------------------------------------------------------------

def test_a_facility_without_boardings_in_the_sample_run_compares_as_n_a(tmp_path, capsys):
    full, sample = pair_without_boardings_at_b(tmp_path, "sample")
    out = tmp_path / "img"
    samples.main([str(full), str(sample), str(out)])  # compare, report and all five figures
    text = capsys.readouterr().out
    assert "| B / B -> A | 2 | 0 | -2 (-100 %) |" in text
    assert "| B / B -> A | 1 at 16:40 | 0 | -1 (-100 %) |" in text
    assert "| B / B -> A | mean wait (s) | 1.0 | n/a | n/a |" in text
    assert "| B / B -> A | 95th-percentile wait (s) | 2.0 | n/a | n/a |" in text
    assert "| B / B -> A | LOS A | 100.0 % | n/a | n/a |" in text
    assert "| B / B -> A | persons in the shares | 2 | 0 | -2 (-100 %) |" in text
    assert "| B / B -> A | 0 on board | 50.0 % | 100.0 % | +50.0 pp |" in text  # the cabins still visit
    assert len(list(out.glob("samples_*.png"))) == 5


def test_a_facility_without_boardings_in_the_full_run_compares_as_n_a(tmp_path, capsys):
    full, sample = pair_without_boardings_at_b(tmp_path, "full")
    out = tmp_path / "img"
    samples.main([str(full), str(sample), str(out)])
    text = capsys.readouterr().out
    assert "| B / B -> A | 0 | 10 | +10 (n/a) |" in text
    assert "| B / B -> A | 0 | 2 at 16:40 | +2 (n/a) |" in text
    assert "| B / B -> A | mean wait (s) | n/a | 0.4 | n/a |" in text
    assert "| B / B -> A | LOS A | n/a | 100.0 % | n/a |" in text
    assert "| B / B -> A | persons in the shares | 0 | 10 | +10 (n/a) |" in text
    assert len(list(out.glob("samples_*.png"))) == 5


# --- runs, iterations and file names -------------------------------------------------------------------------------

def test_a_run_without_a_run_id_is_loaded_from_files_without_a_prefix(tmp_path):
    full = write_run(tmp_path, "full", sample=1.0, passengers=FULL_A, queue=FULL_QUEUE, visits=FULL_VISITS,
                     run_id=None)
    data = samples.load_run(runio.locate_run(full), 2)
    assert data.run.label == "full"  # the directory name stands in for the run id
    assert samples.measure(data, facility_of(data, "A", "AB")).boardings == 5


def test_a_run_id_prefixes_every_file_and_the_delimiter_is_the_runs(tmp_path):
    run = write_run(tmp_path, "x", sample=1.0, passengers=FULL_A, queue=FULL_QUEUE, visits=FULL_VISITS,
                    run_id="my-run", delimiter="|")
    data = samples.load_run(runio.locate_run(run), 2)
    assert data.run.label == "my-run"
    assert samples.measure(data, facility_of(data, "A", "AB")).boardings == 5
    assert data.sample == 1.0
    assert data.seed == "4711"


def test_the_iteration_defaults_to_the_highest_one_with_cable_car_files(tmp_path):
    full, sample = (write_run(tmp_path, n, sample=s, passengers=[], queue=[], visits=[], iterations=(0, 2, 5))
                    for n, s in (("full", 1.0), ("sample", 0.1)))
    (full / "ITERS" / "it.7").mkdir()  # an iteration directory without the cable car files does not count
    runs = [runio.locate_run(full), runio.locate_run(sample)]
    assert samples.choose_iteration(runs, None) == 5
    assert samples.choose_iteration(runs, 2) == 2  # --iteration wins


def test_runs_that_end_at_different_iterations_need_an_explicit_choice(tmp_path):
    full = write_run(tmp_path, "full", sample=1.0, passengers=[], queue=[], visits=[], iterations=(0, 5))
    sample = write_run(tmp_path, "sample", sample=0.1, passengers=[], queue=[], visits=[], iterations=(0, 3))
    runs = [runio.locate_run(full), runio.locate_run(sample)]
    with pytest.raises(RunError, match="different iterations.*--iteration"):
        samples.choose_iteration(runs, None)


def test_a_run_without_cable_car_files_has_no_iteration_to_choose(tmp_path):
    run = write_run(tmp_path, "bare", sample=1.0, passengers=[], queue=[], visits=[], iterations=(), last_iteration=0)
    with pytest.raises(RunError, match="no iteration with cable car files"):
        samples.choose_iteration([runio.locate_run(run)], None)


def test_station_and_route_ids_that_look_like_numbers_stay_text(tmp_path):
    stations = [station_row("1", "10", boardings=1), station_row("2", "10"), station_row("2", "20"),
                station_row("1", "20")]
    run = write_run(tmp_path, "numeric", sample=1.0, passengers=[passenger("p1", 3, station="1", route="10")],
                    queue=[queue_row(5, 1, station="1", route="10")], visits=[("cc_10_1", 2)], stations=stations,
                    spec=respec(("1", "2"), ("10", "20")))
    data = load(run)
    first = facility_of(data, "1", "10")
    assert first.label == "1 · 1 → 2"
    stats = samples.measure(data, first)
    assert (stats.boardings, stats.peak_queue, list(stats.occupancy)) == (1, 1, [0, 0, 1, 0])


def test_station_and_route_ids_that_pandas_reads_as_missing_stay_text(tmp_path):
    # a station called NA and a route called None: pandas' default reading made both missing, and the run stopped
    # with "cablecar_stations.csv has 0 rows for NA/None"
    stations = [station_row("NA", "None", boardings=1), station_row("null", "None"), station_row("null", "NaN"),
                station_row("NA", "NaN")]
    run = write_run(tmp_path, "odd-ids", sample=1.0, passengers=[passenger("p1", 3, station="NA", route="None")],
                    queue=[queue_row(5, 2, station="NA", route="None")], visits=[("cc_None_NA", 2)], stations=stations,
                    spec=respec(("NA", "null"), ("None", "NaN")))
    data = load(run)
    first = facility_of(data, "NA", "None")
    assert first.key == "NA/None"
    stats = samples.measure(data, first)
    assert (stats.boardings, stats.peak_queue, list(stats.occupancy)) == (1, 2, [0, 0, 1, 0])
    second = facility_of(data, "null", "NaN")
    assert samples.measure(data, second).boardings == 0


def test_a_stations_file_without_a_column_is_an_error_that_names_the_file(tmp_path):
    run = write_run(tmp_path, "broken", sample=1.0, passengers=[], queue=[], visits=[])
    (run / "ITERS" / "it.2" / "broken.2.cablecar_stations.csv").write_text("station;route;stopFacility\n")
    with pytest.raises(RunError, match=r"cablecar_stations\.csv.*boardings"):
        load(run)


def test_the_notes_say_what_was_compared_and_when_a_run_ended_before_its_last_iteration(tmp_path):
    full = write_run(tmp_path, "full", sample=1.0, passengers=[], queue=[], visits=[], iterations=(0, 2),
                     last_iteration=5)
    sample = write_run(tmp_path, "sample", sample=0.1, passengers=[], queue=[], visits=[], iterations=(0, 2),
                       last_iteration=5, seed=1)
    data = [load(full), load(sample)]
    notes = samples.run_notes(data, None)
    assert "100 %" in notes[0] and "run id full" in notes[0] and "iteration 2" in notes[0] and "seed 4711" in notes[0]
    # not a fallback, but nobody should have to guess: the config says 5, the files end at 2
    assert any("controller.lastIteration is 5" in n and "files is 2" in n for n in notes)
    assert any("different seeds (4711 and 1)" in n for n in notes)
    assert not any("lastIteration" in n for n in samples.run_notes(data, 2))  # an iteration that was asked for


# --- what the figures draw ---------------------------------------------------------------------------------------

def test_the_distribution_of_waits_is_a_step_function_to_the_end_of_the_axis():
    x, y = samples.ecdf(np.array([0.0, 0.0, 10.0, 20.0, 350.0]), 400.0)
    assert list(x) == [0, 0, 10, 20, 350, 400]  # it starts at 0 and the last step runs to the end of the axis
    assert list(y) == pytest.approx([0, 0.4, 0.6, 0.8, 1.0, 1.0])  # two of five waited 0 s


def test_the_day_axis_runs_from_the_first_departure_to_half_an_hour_after_the_last(tmp_path):
    full, sample = canonical_pair(tmp_path)
    assert samples.day_range(samples.compare(load(full), load(sample))) == (360, 1230)  # 06:00 to 20:30


def test_the_day_axis_is_widened_to_hold_a_peak_outside_the_operating_hours(tmp_path):
    full = write_run(tmp_path, "full", sample=1.0, passengers=FULL_A + FULL_B, queue=FULL_QUEUE, visits=FULL_VISITS,
                     stations=FULL_STATIONS)
    late = [queue_row(1300, 10, 8), queue_row(1301, 6, 0), queue_row(300, 2, station="B", route="BA")]
    sample = write_run(tmp_path, "sample", sample=0.1, passengers=SAMPLE_A + SAMPLE_B, queue=late,
                       visits=SAMPLE_VISITS, stations=SAMPLE_STATIONS)
    assert samples.day_range(samples.compare(load(full), load(sample))) == (290, 1310)  # 10 minutes around the peaks


# --- the script ------------------------------------------------------------------------------------------------

def test_main_draws_the_figures_and_prints_the_tables(tmp_path, capsys):
    full, sample = canonical_pair(tmp_path)
    out = tmp_path / "img"
    samples.main([str(full), str(sample), str(out)])
    names = sorted(p.name for p in out.glob("*.png"))
    assert names == ["samples_boardings.png", "samples_los.png", "samples_occupancy.png", "samples_queue.png",
                     "samples_waits.png"]
    from PIL import Image
    for name in names:
        with Image.open(out / name) as image:
            image.verify()
    captured = capsys.readouterr()
    assert "| A / A -> B | 5 | 10 | +5 (+100 %) |" in captured.out
    assert captured.out.isascii()
    assert "iteration 2" in captured.err  # what was compared goes to stderr, so stdout stays a markdown document
    assert "| facility |" not in captured.err


def test_main_compares_the_iteration_that_was_asked_for(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(samples, "DRAWINGS", {})  # the figures are not the point here
    full, sample = canonical_pair(tmp_path)  # iteration 2 holds the canonical numbers
    # iteration 0 holds the other run's data in each run, so that the numbers swap
    write_iteration(full, "full.", 0, passengers=SAMPLE_A + SAMPLE_B, queue=SAMPLE_QUEUE, visits=SAMPLE_VISITS,
                    stations=SAMPLE_STATIONS)
    write_iteration(sample, "sample.", 0, passengers=FULL_A + FULL_B, queue=FULL_QUEUE, visits=FULL_VISITS,
                    stations=FULL_STATIONS)
    samples.main([str(full), str(sample), str(tmp_path / "img"), "--iteration", "0"])
    captured = capsys.readouterr()
    assert "| A / A -> B | 10 | 5 | -5 (-50.0 %) |" in captured.out
    assert "iteration 0" in captured.err and "lastIteration" not in captured.err  # asked for: no note
    samples.main([str(full), str(sample), str(tmp_path / "img")])  # without it the highest one
    captured = capsys.readouterr()
    assert "| A / A -> B | 5 | 10 | +5 (+100 %) |" in captured.out
    assert "iteration 2" in captured.err


def test_main_stops_with_a_message_when_a_run_is_not_confirmed(tmp_path):
    full, sample = canonical_pair(tmp_path, full_stations=changed(FULL_STATIONS, 0, "boardings", 99))
    with pytest.raises(SystemExit, match="error: .*A/AB.*boardings"):
        samples.main([str(full), str(sample), str(tmp_path / "img")])
    assert not (tmp_path / "img").exists() or not list((tmp_path / "img").glob("*.png"))


def test_the_help_runs_under_python_dash_i():
    # -I keeps the script's own directory off sys.path; the script has to add it to import neon and runio. The help is
    # the docstring, which has to be ASCII: a console of another code page must be able to print it
    done = subprocess.run([sys.executable, "-I", str(HERE / "samples.py"), "--help"], capture_output=True, text=True,
                          timeout=180)
    assert done.returncode == 0, done.stderr
    assert "usage:" in done.stdout


def test_the_command_of_the_brief_gives_ascii_markdown_with_line_feeds(tmp_path):
    full, sample = canonical_pair(tmp_path)
    out = tmp_path / "img"
    done = subprocess.run([sys.executable, "-I", str(HERE / "samples.py"), str(full), str(sample), str(out)],
                          capture_output=True, timeout=300)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    text = done.stdout.decode("ascii")  # plain ASCII: a redirect gives an ASCII file in bash and cmd (Windows PowerShell 5.1 writes UTF-16 with >)
    assert "| A / A -> B | 5 | 10 | +5 (+100 %) |" in text
    assert "\r" not in text  # plain line feeds, whatever the platform
    assert len(list(out.glob("samples_*.png"))) == 5
