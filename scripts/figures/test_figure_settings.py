"""The figures take the peak window and the wait bounds of the run's analysis settings (cablecar.evaluation), not fixed values."""

from types import SimpleNamespace

import pytest

import make_figures
import runio
import samples
from runio import RunDir, RunError

CONFIG = """<?xml version="1.0" encoding="UTF-8"?>
<config>
	<module name="cablecar">
		<parameterset type="evaluation">
			<param name="waitBoundsMinutes" value="{bounds}" />
			<param name="peakWindowMinutes" value="30" />
		</parameterset>
	</module>
</config>
"""


def run_dir(path, bounds="4,8,12,16,24"):
    path.mkdir(parents=True, exist_ok=True)
    (path / "output_config.xml").write_text(CONFIG.format(bounds=bounds), encoding="utf-8")
    return RunDir(path)


def test_the_peak_window_of_the_run_shades_and_names_the_peak(tmp_path):
    run = SimpleNamespace(los=runio.analysis_settings(run_dir(tmp_path)))
    assert make_figures.peak_span(run, 100) == (100, 130)
    assert make_figures.peak_words(run) == "peak window (30 min)"
    default = SimpleNamespace(los=runio.AnalysisSettings())
    assert make_figures.peak_span(default, 100) == (100, 160)


def test_the_samples_legend_takes_the_wait_bounds_of_the_runs(tmp_path):
    spec = {"lines": [], "routes": [], "capacity": {}}
    full = SimpleNamespace(run=run_dir(tmp_path / "full"), spec=spec)
    comparison = SimpleNamespace(full=full)
    assert samples.wait_labels(comparison) == ["< 4 min", "< 8", "< 12", "< 16", "< 24", "≥ 24"]

    other = SimpleNamespace(run=run_dir(tmp_path / "sample", bounds="5,10,15,20,30"), spec=spec)
    with pytest.raises(RunError, match="grade the waits differently"):
        samples.compare(full, other)
