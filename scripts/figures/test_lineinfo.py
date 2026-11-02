"""The line of the figures from the expanded output_cablecar.xml of a v2 run: any number of routes, boarding stops by
boardingOpen (as samples.py), a technology file."""

import subprocess
import sys
from pathlib import Path

import pytest

import make_figures
import neon
import runio
import samples
from lineinfo import Line, SpecError

# what the Java writer makes of a technology file: the v1 attributes, plus the technology and the preset on the line
SPEC = """<?xml version="1.0" encoding="UTF-8"?>
<cablecar>
	<cabinType id="MDG" capacity="8"/>
	<technology id="MDG" capacity="8" headwaySeconds="8.0" ropeSpeedMps="6.0"/>
	<station id="S" name="South" x="0" y="0" accessSeconds="60.0"/>
	<station id="M" name="Middle" x="0" y="1600" accessSeconds="60.0"/>
	<station id="N" name="North" x="0" y="3800" accessSeconds="60.0"/>
	<line id="L1" cabinType="MDG" technology="MDG">
		<section id="SM" from="S" to="M" travelTimeSeconds="268.0" distanceMeters="1606.0"/>
		<section id="MN" from="M" to="N" travelTimeSeconds="374.0" distanceMeters="2241.0"/>
		<route id="SN" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="8.0">
			<stop station="S" boardingOpen="0.0" boardingClose="16.0" ropeCoupling="20.0"/>
			<stop station="M" alightingClose="10.0" boardingOpen="10.0" boardingClose="26.0" ropeCoupling="30.0"/>
			<stop station="N" alightingClose="10.0"/>
		</route>
		<route id="NS" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="8.0">
			<stop station="N" boardingOpen="0.0" boardingClose="16.0" ropeCoupling="20.0"/>
			<stop station="M" alightingClose="10.0" boardingOpen="10.0" boardingClose="26.0" ropeCoupling="30.0"/>
			<stop station="S" alightingClose="10.0"/>
		</route>
		<route id="SM" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="16.0">
			<stop station="S" boardingOpen="0.0" boardingClose="16.0" ropeCoupling="20.0"/>
			<stop station="M" alightingClose="10.0"/>
		</route>
	</line>
</cablecar>
"""


def spec_of(tmp_path, text=SPEC):
    path = tmp_path / "x.output_cablecar.xml"
    path.write_text(text, encoding="utf-8")
    return runio.cablecar_spec(path)


def test_a_line_may_have_three_routes(tmp_path):
    line = Line(spec_of(tmp_path))
    assert line.routes == ["SN", "NS", "SM"]
    assert line.stations == ["S", "M", "N"]
    assert line.capacity == 8
    assert line.boarding == [("S", "SN"), ("M", "SN"), ("N", "NS"), ("M", "NS"), ("S", "SM")]


def test_a_line_with_one_route_is_drawn(tmp_path):
    only = SPEC[:SPEC.index('\t\t<route id="NS"')] + SPEC[SPEC.index("\t</line>"):]
    assert Line(spec_of(tmp_path, only)).routes == ["SN"]


def test_a_stop_boards_if_it_has_a_boarding_open_not_because_of_its_place_on_the_route(tmp_path):
    # the last stop of route SN boards too (a boardingOpen); the first stop of SM only alights (none)
    text = SPEC.replace('<stop station="N" alightingClose="10.0"/>',
                        '<stop station="N" alightingClose="10.0" boardingOpen="0.0" boardingClose="16.0"/>', 1)
    first = SPEC.index('<route id="SM"')
    text = text.replace('<route id="SM" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="16.0">\n'
                        '\t\t\t<stop station="S" boardingOpen="0.0" boardingClose="16.0" ropeCoupling="20.0"/>',
                        '<route id="SM" firstDeparture="06:00:00" lastDeparture="20:00:00" headwaySeconds="16.0">\n'
                        '\t\t\t<stop station="S" alightingClose="10.0"/>')
    assert first > 0
    boarding = Line(spec_of(tmp_path, text)).boarding
    assert ("N", "SN") in boarding and ("S", "SM") not in boarding


def test_the_boarding_stops_are_those_of_samples(tmp_path):
    spec = spec_of(tmp_path)
    assert set(Line(spec).boarding) == {(f.station, f.route) for f in samples.facilities(spec)}


def test_a_line_without_a_boarding_stop_is_an_error(tmp_path):
    with pytest.raises(SpecError, match="boardingOpen"):
        Line(spec_of(tmp_path, SPEC.replace("boardingOpen", "boardingOpened")))


def test_more_than_two_routes_get_colours_and_names():
    colours = neon.route_colours(["a", "b", "c", "d"])
    assert len(set(colours.values())) == 4
    assert colours["a"] == neon.CYAN and colours["b"] == neon.MAGENTA
    assert all(c in neon.COLOUR_NAMES for c in colours.values())
    assert len(neon.route_colours([str(k) for k in range(9)])) == 9  # the palette starts again


def test_the_spec_of_a_run_is_its_expanded_output_cablecar_xml(tmp_path):
    run = runio.RunDir(tmp_path, "mdg.")
    (tmp_path / "mdg.output_cablecar.xml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "cablecar.xml").write_text("<cablecar/>", encoding="utf-8")  # an old copy that must not win
    assert make_figures.choose_spec(run, tmp_path / "none", None) == tmp_path / "mdg.output_cablecar.xml"
    given = tmp_path / "given.xml"
    given.write_text(SPEC, encoding="utf-8")
    assert make_figures.choose_spec(run, tmp_path / "none", given) == given


def test_without_an_output_spec_the_old_copy_and_then_the_scenario_are_used(tmp_path, capsys):
    run = runio.RunDir(tmp_path, "x.")
    scenario = tmp_path / "scenario"
    scenario.mkdir()
    (scenario / "cablecar.xml").write_text(SPEC, encoding="utf-8")
    assert make_figures.choose_spec(run, scenario, None) == scenario / "cablecar.xml"
    assert "FALLBACK, scenario fallback used 1 of 1 times" in capsys.readouterr().out
    (tmp_path / "cablecar.xml").write_text(SPEC, encoding="utf-8")
    assert make_figures.choose_spec(run, scenario, None) == tmp_path / "cablecar.xml"


def test_the_footer_names_the_technology_or_the_placeholders(tmp_path):
    preset = make_figures.Run(runio.RunDir(tmp_path, "mdg."), 500, tmp_path,
                              tmp_path / "p.xml")
    (tmp_path / "p.xml").write_text(SPEC, encoding="utf-8")
    assert "technology MDG" in preset.footer and "run mdg, iteration 500" in preset.footer
    (tmp_path / "q.xml").write_text(SPEC.replace(' technology="MDG">', ">"), encoding="utf-8")
    plain = make_figures.Run(runio.RunDir(tmp_path, "cablecar."), 500, tmp_path, tmp_path / "q.xml")
    assert "placeholders" in plain.footer


# --- the command line ----------------------------------------------------------------------------------------------

SCRIPT = Path(__file__).resolve().parent / "make_figures.py"
CONFIG = ('<config><module name="controller"><param name="runId" value="v2"/><param name="lastIteration" '
          'value="500"/></module><module name="global"><param name="defaultDelimiter" value=";"/></module></config>')


def run_script(*args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True, timeout=300)


def test_the_script_runs_under_dash_i_without_the_script_directory_on_the_path():
    done = run_script("--help")
    assert done.returncode == 0, done.stderr
    assert "--iteration" in done.stdout and "--cache" in done.stdout


def test_the_default_iteration_is_the_last_one_with_analysis_files(tmp_path):
    (tmp_path / "v2.output_config.xml").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "v2.output_cablecar.xml").write_text(SPEC, encoding="utf-8")
    for iteration in (0, 7, 500):
        directory = tmp_path / "ITERS" / f"it.{iteration}"
        directory.mkdir(parents=True)
        (directory / f"v2.{iteration}.cablecar_stations.csv").write_text("station;route\n", encoding="utf-8")
    done = run_script("--run", str(tmp_path), "--out", str(tmp_path / "img"), "--only", "station-visit")
    assert "iteration 500 (the last with analysis files)" in done.stdout
    assert "v2.500.events.xml" in done.stderr  # it looks for the events of iteration 500, not of 100
    assert done.returncode != 0 and "Traceback" not in done.stderr
