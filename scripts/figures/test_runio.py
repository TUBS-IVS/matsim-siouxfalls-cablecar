"""Tests for the run readers of runio.py.

Two forms of the same readers: a plain Path is a run without run id and with the delimiter ';', which is what
make_figures.py always passed; a RunDir (locate_run) adds the run id that prefixes every file name of a MATSim output
and the run's global.defaultDelimiter, which is what samples.py passes. The plain form has to read what it always read.
"""

import gzip
import json

import pytest

import runio
from runio import RunDir, RunError

CONFIG = """<?xml version="1.0" ?>
<!DOCTYPE config SYSTEM "http://www.matsim.org/files/dtd/config_v2.dtd">
<config>
	<module name="controller" >
		<param name="runId" value="{run_id}" />
	</module>
	<module name="global" >
		<param name="defaultDelimiter" value="{delimiter}" />
	</module>
</config>
"""

STATIONS = "station;route;stopFacility;boardings\nS;SN;cc_SN_S;5\nM;SN;cc_SN_M;2\n"
QUEUE = "station;route;minute;maxWaiting\nS;SN;400;2\nS;SN;401;3\n"
PASSENGERS = "person;station;route;wait;los;state\np1;S;SN;3.5;A;BOARDED\np2;S;SN;4;;WAITING_AT_END\n"
LEGS = "person;mode;dep_time\np1;car;21600\np2;pt;22000\n"


def put(root, iteration, name, text, prefix="", delimiter=";"):
    """A file of an iteration: ITERS/it.N/<prefix>N.<name>, written with the delimiter; .gz is compressed."""
    directory = root / "ITERS" / f"it.{iteration}"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{prefix}{iteration}.{name}"
    text = text.replace(";", delimiter)
    if name.endswith(".gz"):
        path.write_bytes(gzip.compress(text.encode("utf-8")))
    else:
        path.write_text(text, encoding="utf-8")
    return path


def events_text(visits, closed=True):
    """An events file with cable car visits (a list of (stop, occupancy)) among other events."""
    lines = ['<?xml version="1.0" encoding="utf-8"?>', '<events version="1.0">',
             '\t<event time="21600.0" type="actend" person="p1" link="7" actType="home"  />']
    for k, (stop, occupancy) in enumerate(visits):
        lines.append(f'\t<event time="{21600.0 + k}" type="cablecarStopVisitClosed" vehicle="cc_x_{k}" stop="{stop}" '
                     f'boarded="0" alighted="0" occupancy="{occupancy}" stillWaiting="0" reason="QUEUE_EMPTY"  />')
    if closed:
        lines.append("</events>")
    return "\n".join(lines) + "\n"


VISITS = [("cc_SN_S", 0), ("cc_SN_S", 3), ("cc_SN_M", 6), ("cc_SN_S", 1)]


# --- the plain Path: what make_figures.py always read -------------------------------------------------------------

def test_a_plain_path_is_a_run_without_run_id_and_with_semicolons(tmp_path):
    put(tmp_path, 3, "cablecar_stations.csv", STATIONS)
    put(tmp_path, 3, "cablecar_queue_per_minute.csv", QUEUE)
    put(tmp_path, 3, "cablecar_passengers.csv.gz", PASSENGERS)
    assert runio.analysed_iterations(tmp_path) == [3]
    assert runio.iteration_dir(tmp_path, 3) == tmp_path / "ITERS" / "it.3"
    assert list(runio.stations_csv(tmp_path, 3).boardings) == [5, 2]
    assert list(runio.queue_per_minute(tmp_path, 3).maxWaiting) == [2, 3]
    passengers = runio.passengers(tmp_path, 3)
    assert list(passengers.person) == ["p1", "p2"]
    assert passengers.los.isna().tolist() == [False, True]  # an empty cell is missing


def test_the_events_of_the_single_station_figures_keep_their_cache_name(tmp_path):
    text = events_text(VISITS) + '\t<event time="1.0" type="VehicleArrivesAtFacility" vehicle="cc_SN_0" ' \
                                 'facility="cc_SN_S" delay="0.0"  />\n'
    path = put(tmp_path, 3, "events.xml.gz", text)
    events = runio.cablecar_events(tmp_path, 3)
    assert set(events.type) == {"cablecarStopVisitClosed", "VehicleArrivesAtFacility"}
    cache = path.parent / "3.cablecar_events_cache.csv.gz"
    assert cache.exists()  # next to the events file, named as before
    again = runio.cablecar_events(tmp_path, 3)  # the second call reads the cache
    assert list(again.columns) == list(events.columns)
    assert len(again) == len(events)


def test_legs_and_trajectories_of_a_plain_path(tmp_path):
    (tmp_path / "output_legs.csv.gz").write_bytes(gzip.compress(LEGS.encode()))
    assert list(runio.legs(tmp_path)["mode"]) == ["car", "pt"]
    directory = tmp_path / "ITERS" / "it.3"
    directory.mkdir(parents=True)
    (directory / "3.cablecar_trajectories.json").write_text(json.dumps({"features": [{"id": 1}, {"id": 2}]}))
    assert runio.trajectories(tmp_path, 3) == [{"id": 1}, {"id": 2}]


def test_a_missing_file_is_a_file_not_found_error_and_a_run_error(tmp_path):
    with pytest.raises(FileNotFoundError):  # what callers always got from pandas
        runio.stations_csv(tmp_path, 1)
    with pytest.raises(RunError, match="does not exist"):  # what the strict readers of samples.py report
        runio.stations_csv(tmp_path, 1)
    with pytest.raises(FileNotFoundError):
        runio.analysed_iterations(tmp_path)  # a directory without ITERS
    with pytest.raises(FileNotFoundError, match="no events file for iteration 1"):
        runio.cablecar_events(tmp_path, 1)


# --- the run directory: run id and delimiter --------------------------------------------------------------------

def test_a_run_dir_adds_the_run_id_to_every_file_and_reads_with_its_delimiter(tmp_path):
    run = RunDir(tmp_path, "my-run.", "|")
    put(tmp_path, 3, "cablecar_stations.csv", STATIONS, "my-run.", "|")
    put(tmp_path, 3, "cablecar_queue_per_minute.csv", QUEUE, "my-run.", "|")
    put(tmp_path, 3, "cablecar_passengers.csv.gz", PASSENGERS, "my-run.", "|")
    (tmp_path / "my-run.output_legs.csv.gz").write_bytes(gzip.compress(LEGS.replace(";", "|").encode()))
    assert run.file(3, "cablecar_stations.csv") == tmp_path / "ITERS" / "it.3" / "my-run.3.cablecar_stations.csv"
    assert run.root_file("output_cablecar.xml") == tmp_path / "my-run.output_cablecar.xml"
    assert runio.analysed_iterations(run) == [3]
    assert list(runio.stations_csv(run, 3).boardings) == [5, 2]
    assert list(runio.queue_per_minute(run, 3).maxWaiting) == [2, 3]
    assert list(runio.passengers(run, 3).person) == ["p1", "p2"]
    assert list(runio.legs(run)["mode"]) == ["car", "pt"]
    assert runio.analysed_iterations(tmp_path) == []  # as a plain path the same directory has no such files


def test_a_run_dir_names_the_events_cache_after_the_run_id(tmp_path):
    run = RunDir(tmp_path, "x.")
    path = put(tmp_path, 3, "events.xml.gz", events_text(VISITS), "x.")
    runio.cablecar_events(run, 3)
    assert (path.parent / "x.3.cablecar_events_cache.csv.gz").exists()


def test_locate_run_reads_the_run_id_and_the_delimiter_from_the_output_config(tmp_path):
    (tmp_path / "my-run.output_config.xml").write_text(CONFIG.format(run_id="my-run", delimiter="|"))
    (tmp_path / "my-run.output_config_reduced.xml").write_text("<config/>")  # not the config
    run = runio.locate_run(tmp_path)
    assert (run.prefix, run.delimiter, run.label) == ("my-run.", "|", "my-run")
    assert run.param("controller", "runId") == "my-run"
    with pytest.raises(RunError, match=r"no global\.randomSeed"):
        run.param("global", "randomSeed")


ANALYSIS_CONFIG = """<?xml version="1.0" encoding="UTF-8"?>
<config>
	<module name="global">
		<param name="defaultDelimiter" value=";" />
	</module>
	<module name="cablecar">
		<param name="analysis" value="true" />
		<parameterset type="evaluation">
			<param name="waitBoundsMinutes" value="4,8,12.5,16,24" />
			<param name="binMinutes" value="30" />
		</parameterset>
	</module>
</config>
"""


def test_the_analysis_settings_come_from_the_output_config(tmp_path):
    (tmp_path / "r.output_config.xml").write_text(ANALYSIS_CONFIG)
    settings = runio.analysis_settings(tmp_path)
    assert settings.wait_bounds_min == (4, 8, 12.5, 16, 24)
    assert settings.area_bounds_m2 == runio.AnalysisSettings().area_bounds_m2  # not in the file: the default
    assert settings.bin_minutes == 30
    assert runio.analysis_settings(runio.locate_run(tmp_path)) == settings
    # the analysis switch of the group is a parameter, not the set; read_config keeps it apart
    assert runio.read_config(tmp_path / "r.output_config.xml")[("cablecar", "analysis")] == "true"


def test_without_an_output_config_the_analysis_settings_are_the_defaults(tmp_path):
    settings = runio.analysis_settings(tmp_path)
    assert settings == runio.AnalysisSettings()
    assert settings.wait_bounds_min == (5, 10, 15, 20, 30)
    assert settings.area_bounds_m2 == (1.2, 0.9, 0.7, 0.3, 0.2)
    assert settings.bin_minutes == 15


def test_a_run_without_run_id_has_no_prefix_and_is_labelled_by_its_directory(tmp_path):
    (tmp_path / "output_config.xml").write_text(CONFIG.format(run_id="null", delimiter=";"))
    run = runio.locate_run(tmp_path)
    assert run.prefix == ""
    assert run.label == tmp_path.name


def test_a_directory_that_is_no_run_is_an_error(tmp_path):
    with pytest.raises(RunError, match="output_config.xml"):
        runio.locate_run(tmp_path)
    with pytest.raises(RunError, match="not a directory"):
        runio.locate_run(tmp_path / "missing")
    (tmp_path / "a.output_config.xml").write_text(CONFIG.format(run_id="a", delimiter=";"))
    (tmp_path / "b.output_config.xml").write_text(CONFIG.format(run_id="b", delimiter=";"))
    with pytest.raises(RunError, match="more than one output config"):
        runio.locate_run(tmp_path)


def test_only_iteration_directories_with_the_stations_file_are_analysed(tmp_path):
    run = RunDir(tmp_path, "r.")
    put(tmp_path, 0, "cablecar_stations.csv", STATIONS, "r.")
    put(tmp_path, 12, "cablecar_stations.csv", STATIONS, "r.")
    (tmp_path / "ITERS" / "it.7").mkdir()  # no cable car files
    (tmp_path / "ITERS" / "other").mkdir()  # not an iteration
    assert run.analysed() == [0, 12]  # in numeric order


def test_a_run_is_analysed_by_the_file_that_the_caller_names(tmp_path):
    # a run without a cable car has the cost file of the analysis but no stations file
    run = RunDir(tmp_path, "r.")
    put(tmp_path, 0, "cablecar_costs.csv", "mode;line\n", "r.")
    put(tmp_path, 5, "cablecar_costs.csv", "mode;line\n", "r.")
    assert run.analysed() == []
    assert run.analysed("cablecar_costs.csv") == [0, 5]


# --- strict reading: ids stay text, columns are checked -------------------------------------------------------------

def test_text_ids_that_pandas_takes_for_missing_stay_text(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("station;route;boardings;waitMean\nNA;None;3;\nnull;NaN;4;1.5\nN/A;nan;5;2.5\nS;SN;6;3\n")
    table = runio.read_table(path, ";", ["station", "route", "boardings", "waitMean"])
    assert list(table.station) == ["NA", "null", "N/A", "S"]
    assert list(table.route) == ["None", "NaN", "nan", "SN"]
    assert table.station.notna().all() and table.route.notna().all()
    assert table.waitMean.isna().tolist() == [True, False, False, False]  # an empty cell is the only missing value


def test_ids_that_look_like_numbers_stay_text(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("station;route;boardings\n101;7;3\n")
    table = runio.read_table(path, ";", ["station", "route", "boardings"])
    assert table.station.tolist() == ["101"] and table.route.tolist() == ["7"]
    assert table.boardings.tolist() == [3]


def test_the_ids_of_the_kpi_and_cost_files_stay_text(tmp_path):
    # lines called 1 and 007, modes called 7 to 9: the KPI files (line, modeBefore) and the cost file (mode, line) are
    # joined on these ids, so a number in one file and a text in the other would not match, and 007 would become 7
    path = tmp_path / "t.csv"
    path.write_text("line;mode;modeBefore;rides\n1;7;1;3\n007;8;2;4\n12;9;3;5\n")
    table = runio.read_table(path, ";", ["line", "mode", "modeBefore", "rides"])
    assert table.line.tolist() == ["1", "007", "12"]
    assert table["mode"].tolist() == ["7", "8", "9"]
    assert table.modeBefore.tolist() == ["1", "2", "3"]
    assert table.rides.tolist() == [3, 4, 5]


def test_read_table_returns_the_columns_asked_for_and_names_a_missing_one(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("station;route;boardings\nS;SN;3\n")
    assert list(runio.read_table(path, ";", ["boardings"]).columns) == ["boardings"]
    assert list(runio.read_table(path, ";").columns) == ["station", "route", "boardings"]  # no columns: all of them
    with pytest.raises(RunError, match=r"t\.csv.*nope"):
        runio.read_table(path, ";", ["boardings", "nope"])


# --- the visit-closed events ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("suffix", ["xml", "xml.gz", "xml.zst"])
def test_read_visits_gives_the_stop_and_the_occupancy_of_every_visit(tmp_path, suffix):
    path = tmp_path / f"3.events.{suffix}"
    data = events_text(VISITS).encode("utf-8")
    if suffix.endswith("gz"):
        data = gzip.compress(data)
    elif suffix.endswith("zst"):
        zstandard = pytest.importorskip("zstandard")
        data = zstandard.ZstdCompressor().compress(data)
    path.write_bytes(data)
    visits = runio.read_visits(path)
    assert visits.stop.tolist() == ["cc_SN_S", "cc_SN_S", "cc_SN_M", "cc_SN_S"]
    assert visits.occupancy.tolist() == [0, 3, 6, 1]


def test_a_zstd_file_of_several_frames_is_read_to_the_end(tmp_path):
    zstandard = pytest.importorskip("zstandard")
    lines = events_text(VISITS).splitlines(keepends=True)
    first, second = "".join(lines[:4]), "".join(lines[4:])  # two frames, cut between two events
    path = tmp_path / "3.events.xml.zst"
    path.write_bytes(zstandard.ZstdCompressor().compress(first.encode()) +
                     zstandard.ZstdCompressor().compress(second.encode()))
    assert runio.read_visits(path).occupancy.tolist() == [0, 3, 6, 1]


@pytest.mark.parametrize("suffix", ["xml", "xml.gz", "xml.zst"])
def test_a_truncated_events_file_is_an_error_not_fewer_visits(tmp_path, suffix):
    data = events_text(VISITS * 20).encode("utf-8")
    if suffix.endswith("gz"):
        data = gzip.compress(data)
    elif suffix.endswith("zst"):
        zstandard = pytest.importorskip("zstandard")
        data = zstandard.ZstdCompressor().compress(data)
    path = tmp_path / f"3.events.{suffix}"
    path.write_bytes(data[:len(data) * 2 // 3])
    with pytest.raises(RunError, match="truncated or damaged"):
        runio.read_visits(path)


def test_an_events_file_that_does_not_end_with_the_closing_tag_is_an_error(tmp_path):
    complete_stream = tmp_path / "3.events.xml.gz"
    complete_stream.write_bytes(gzip.compress(events_text(VISITS, closed=False).encode()))
    with pytest.raises(RunError, match="does not end with </events>"):
        runio.read_visits(complete_stream)
    empty = tmp_path / "4.events.xml"
    empty.write_bytes(b"")
    with pytest.raises(RunError, match="does not end with </events>"):
        runio.read_visits(empty)


def test_a_visit_event_without_a_stop_or_an_occupancy_is_an_error(tmp_path):
    path = tmp_path / "3.events.xml"
    path.write_text('<events version="1.0">\n\t<event time="1.0" type="cablecarStopVisitClosed" vehicle="cc_x_1"  />\n'
                    '</events>\n')
    with pytest.raises(RunError, match="without stop or occupancy"):
        runio.read_visits(path)


def test_a_run_without_events_for_the_iteration_says_which(tmp_path):
    run = RunDir(tmp_path, "r.")
    with pytest.raises(RunError, match=r"events file for iteration 2 \(r\.2\.events\.xml\.gz\)"):
        runio.events_file(run, 2)
    path = put(tmp_path, 2, "events.xml", events_text(VISITS), "r.")
    assert runio.events_file(run, 2) == path
    zst = put(tmp_path, 2, "events.xml.zst", "", "r.")
    assert runio.events_file(run, 2) == zst  # the order is .zst, .gz, plain


# --- the iteration that samples.py and v2runs.py choose ---------------------------------------------------------------

def runs_with(tmp_path, iterations_by_run, name="cablecar_costs.csv"):
    """Run directories a, b, ... with the file `name` in the given iterations (a run id each)."""
    runs = []
    for run_id, iterations in zip("ab", iterations_by_run):
        root = tmp_path / run_id
        root.mkdir()
        for iteration in iterations:
            put(root, iteration, name, "mode;line\n", f"{run_id}.")
        runs.append(RunDir(root, f"{run_id}."))
    return runs


def test_the_iteration_is_the_highest_one_that_every_run_has_the_named_file_for(tmp_path):
    runs = runs_with(tmp_path, [(0, 5), (0, 5)])
    (runs[1].path / "ITERS" / "it.7").mkdir()  # an iteration directory without the file does not count
    assert runio.choose_iteration(runs, None, "cablecar_costs.csv") == 5
    assert runio.choose_iteration(runs, 0, "cablecar_costs.csv") == 0  # an iteration that was asked for wins


def test_the_default_file_is_the_stations_file_and_its_error_says_cable_car_files(tmp_path):
    runs = runs_with(tmp_path, [(0, 5), (0, 5)])  # cost files only
    with pytest.raises(RunError, match=r"a has no iteration with cable car files \(ITERS/it\.N/a\.N\.cablecar_stati"):
        runio.choose_iteration(runs, None)


def test_the_caller_says_what_the_file_is_and_why_a_run_may_lack_it(tmp_path):
    runs = runs_with(tmp_path, [(), (0,)])
    with pytest.raises(RunError, match=r"a has no iteration with a cost file \(ITERS/it\.N/a\.N\.cablecar_costs\.csv"
                                       r"\): not before the cost model"):
        runio.choose_iteration(runs, None, "cablecar_costs.csv", "a cost file", "not before the cost model")


def test_runs_that_end_at_different_iterations_need_an_explicit_choice(tmp_path):
    runs = runs_with(tmp_path, [(0, 5), (0, 3)])
    with pytest.raises(RunError, match=r"different iterations \(.*a: 5, .*b: 3\); pass --iteration"):
        runio.choose_iteration(runs, None, "cablecar_costs.csv")


def test_an_iteration_that_a_run_has_no_file_for_names_the_run_and_the_iterations_it_has(tmp_path):
    runs = runs_with(tmp_path, [(0, 3, 5), (0, 5)])
    with pytest.raises(RunError, match=r"b has no cablecar_costs\.csv for iteration 3; .* are 0, 5"):
        runio.choose_iteration(runs, 3, "cablecar_costs.csv")


def test_a_long_list_of_iterations_is_shortened():
    assert runio.listing([0, 2]) == "0, 2"
    assert runio.listing(list(range(0, 510, 10))) == "0, 10, 20, ..., 480, 490, 500"


# --- the text tables that samples.py and v2runs.py print --------------------------------------------------------------

def test_values_are_formatted_by_kind():
    assert runio.value("count", 1234) == "1,234"
    assert runio.value("count", 4728.201) == "4,728"  # amounts and passenger-km are whole numbers
    assert runio.value("count", -0.4) == "0"  # never "-0"
    assert runio.value("seconds", 76.0) == "76.0"
    assert runio.value("seconds", 1234.56) == "1234.6"  # seconds have no thousands separator
    assert runio.value("share", 0.99822) == "99.8 %"
    assert runio.value("share2", 0.7223) == "72.23 %"  # the mode shares of v2runs.py, whose differences are small
    assert runio.value("persons", 12 / 7) == "1.714"
    assert runio.value("ratio", 2.4667225796664534) == "2.467"
    with pytest.raises(ValueError, match="unknown kind 'furlongs'"):
        runio.value("furlongs", 1)


def test_difference_of_counts_is_absolute_and_relative():
    assert runio.difference("count", 819, 850) == "+31 (+3.8 %)"
    assert runio.difference("count", 700, 835) == "+135 (+19.3 %)"
    assert runio.difference("count", 3000, 2990) == "-10 (-0.3 %)"
    assert runio.difference("count", 7, 28) == "+21 (+300 %)"
    assert runio.difference("count", 5, 5) == "0"
    assert runio.difference("count", 0, 150) == "+150 (n/a)"  # no relative difference to nothing
    # thousands separators in a count, none in the relative difference or in seconds
    assert runio.difference("count", 1000, 12000) == "+11,000 (+1100 %)"
    assert runio.difference("seconds", 1000.0, 2234.5) == "+1234.5 (+123 %)"


def test_difference_of_times_and_persons():
    assert runio.difference("seconds", 1.1, 10.1) == "+9.0 (+818 %)"
    assert runio.difference("seconds", 76.0, 4.5) == "-71.5 (-94.1 %)"
    assert runio.difference("persons", 1.0, 12 / 7) == "+0.714 (+71.4 %)"
    with pytest.raises(ValueError, match="unknown kind 'furlongs'"):
        runio.difference("furlongs", 1, 2)


def test_difference_of_shares_is_in_percentage_points():
    assert runio.difference("share", 0.9982, 1.0) == "+0.2 pp"
    assert runio.difference("share", 0.5, 0.4) == "-10.0 pp"
    assert runio.difference("share", 0.25, 0.25) == "0.0 pp"
    assert runio.difference("share2", 0.7, 0.69) == "-1.00 pp"
    assert runio.difference("share2", 0.2, 0.215) == "+1.50 pp"


def test_a_difference_that_rounds_to_nothing_has_no_sign():
    assert runio.difference("count", 12050, 12048) == "-2 (0.0 %)"  # -0.017 %, not "-0.0 %"
    assert runio.difference("count", 12050, 12050.0000000001) == "0"  # float noise, not "+0"
    assert runio.difference("count", 1000, 999.6) == "0"  # less than half a unit
    assert runio.difference("seconds", 1.0, 1.04) == "0.0"
    assert runio.difference("share2", 0.2, 0.20004) == "0.00 pp"
    assert runio.difference("share2", 0.20004, 0.2) == "0.00 pp"


def test_an_undefined_value_has_no_difference():
    nan = float("nan")
    assert runio.value("seconds", nan) == "n/a"
    assert runio.value("count", None) == "n/a"
    assert runio.difference("share", nan, 0.5) == "n/a"
    assert runio.difference("count", 3, nan) == "n/a"
    assert runio.difference("count", None, 3) == "n/a"


def test_ascii_text_writes_what_is_not_ascii_as_an_escape():
    assert runio.ascii_text("Z\u00fcrich") == "Z\\xfcrich"
    assert runio.ascii_text("plain") == "plain"
    assert runio.ascii_text(7) == "7"


def test_a_markdown_table_right_aligns_the_last_three_columns_unless_told_otherwise():
    text = runio.markdown("**Caption**", ["facility", "100 %", "10 %", "difference"], [["x", "1", "2", "+1"]])
    assert text.splitlines() == ["**Caption**", "", "| facility | 100 % | 10 % | difference |", "|---|---:|---:|---:|",
                                 "| x | 1 | 2 | +1 |"]
    assert "|---|---|---:|---:|---:|" in runio.markdown("c", ["f", "s", "a", "b", "d"], [])
    assert "|---|---:|---:|" in runio.markdown("c", ["f", "a", "b"], [], text_columns=1)
    assert "|---|---|---|---:|" in runio.markdown("c", ["a", "b", "c", "d"], [], text_columns=3)


def test_seeds_are_shown_once_if_they_agree_and_all_if_not():
    assert runio.seed_text(["4711", "4711"], " and ") == "4711"
    assert runio.seed_text(["1", "4711"], " and ") == "1 and 4711"
    assert runio.seed_text(["1", "4711", "1", "2"], ", ") == "1, 4711, 2"  # each once, in the order given


# --- cablecar_events: one typed frame, a cache dir, a guard against cut files ---------------------------------------

def events_with_arrival():
    return events_text(VISITS) + ('\t<event time="1.0" type="VehicleArrivesAtFacility" vehicle="cc_SN_0" '
                                  'facility="cc_SN_S" delay="0.0"  />\n')


def test_the_events_frame_has_the_same_types_on_the_first_call_and_on_the_second(tmp_path):
    put(tmp_path, 3, "events.xml.gz", events_with_arrival())
    first = runio.cablecar_events(tmp_path, 3)
    second = runio.cablecar_events(tmp_path, 3)
    assert (tmp_path / "ITERS" / "it.3" / "3.cablecar_events_cache.csv.gz").exists()
    assert first.dtypes.astype(str).to_dict() == second.dtypes.astype(str).to_dict()
    assert first.time.dtype == "float64"
    assert first.occupancy.dtype == "float64"  # a number, not text (float because the arrival has none)
    assert first.equals(second)


def test_the_events_cache_can_go_to_another_directory_and_the_run_is_not_written(tmp_path):
    run, cache = tmp_path / "run", tmp_path / "cache"
    cache.mkdir()
    path = put(run, 3, "events.xml.gz", events_with_arrival())
    runio.cablecar_events(run, 3, cache)
    assert (cache / "3.cablecar_events_cache.csv.gz").exists()
    assert not (path.parent / "3.cablecar_events_cache.csv.gz").exists()
    assert len(runio.cablecar_events(run, 3, cache)) == 5  # four visits and the arrival


@pytest.mark.parametrize("suffix", ["xml", "xml.gz", "xml.zst"])
def test_cut_events_are_an_error_not_fewer_rows(tmp_path, suffix):
    data = events_text(VISITS * 20).encode("utf-8")
    if suffix.endswith("gz"):
        data = gzip.compress(data)
    elif suffix.endswith("zst"):
        zstandard = pytest.importorskip("zstandard")
        data = zstandard.ZstdCompressor().compress(data)
    directory = tmp_path / "ITERS" / "it.3"
    directory.mkdir(parents=True)
    (directory / f"3.events.{suffix}").write_bytes(data[:len(data) * 2 // 3])
    with pytest.raises(RunError, match="truncated or damaged"):
        runio.cablecar_events(tmp_path, 3)
    assert not (directory / "3.cablecar_events_cache.csv.gz").exists()  # no cache of the cut file


def test_events_without_the_closing_tag_are_an_error(tmp_path):
    put(tmp_path, 3, "events.xml.gz", events_text(VISITS, closed=False))
    with pytest.raises(RunError, match="does not end with </events>"):
        runio.cablecar_events(tmp_path, 3)


def test_the_spec_names_the_technology_of_a_line(tmp_path):
    path = tmp_path / "output_cablecar.xml"
    path.write_text('<cablecar><cabinType id="MDG" capacity="8"/><station id="A" name="a" x="0" y="0"/>'
                    '<line id="L1" cabinType="MDG" technology="MDG"></line></cablecar>', encoding="utf-8")
    assert runio.cablecar_spec(path)["lines"][0]["technology"] == "MDG"
