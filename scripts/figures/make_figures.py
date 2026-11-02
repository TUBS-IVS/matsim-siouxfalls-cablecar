#!/usr/bin/env python3
"""Generate the documentation figures of the Sioux Falls cable car from a run.

    python -I scripts/figures/make_figures.py --run output/siouxfalls-example [--iteration 500]

writes the PNGs to docs/img/. The run needs the events and the analysis files of that iteration (default: the last
iteration that has the analysis files); its files may carry a run id (<runId>.output_config.xml, the readers find it
from the output config). The run directory is only read from, unless --cache says where the events cache goes (default:
next to the events file). The Sioux Falls
inputs come from the base scenario, scenarios/siouxfalls-2026/scenarios/siouxfalls-2026 (--scenario). --only NAME draws a
single figure.

The line is not written down in the code. Stations, routes (the first one cyan, the second magenta), boarding stops,
distances and operating hours come from the output_cablecar.xml of the run, the specification with the technology
presets expanded (--spec; default <runId>.output_cablecar.xml of the run, else <run>/cablecar.xml, else
scenarios/cablecar/cablecar.xml, which is logged as a fallback). A line may have any number of routes (the colours
come from neon.ROUTE_PALETTE). The stop the single-station figures look at, and the minute, come from the analysis
files (lineinfo.py). No sentence in a figure states a result of one particular run: the numbers and the course of the
boardings, the iteration at which innovation stops (from the run's output config) and whether cabin, headway and
times are placeholders or a technology preset (from the spec) are computed. A sentence that states a result of one
run has to be marked "RUN CLAIM" in the code and checked against every new run; there is none at present (checked
against the v2 runs cablecar and mdg at iteration 500).
"""

from __future__ import annotations

import argparse
import itertools
import sys
from functools import cached_property
from pathlib import Path

# python -I leaves the directory of the script off sys.path; neon, runio and lineinfo live next to it
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

import lineinfo  # noqa: E402
import neon  # noqa: E402
import pttimes  # noqa: E402
import runio  # noqa: E402
from lineinfo import number_word  # noqa: E402
from neon import (AMBER, AXIS, BG, CYAN, GRID, LOS_COLOURS, LOS_GRADES, MAGENTA, MUTED, TEXT, TEXT2, VIOLET,  # noqa: E402
                  WHITE, los_bar)

REPO = Path(__file__).resolve().parents[2]
# the inputs of the base scenario (git submodule) and the cable car files of this repository
SCENARIO = REPO / "scenarios" / "siouxfalls-2026" / "scenarios" / "siouxfalls-2026"
CABLECAR = REPO / "scenarios" / "cablecar"
FIGURES = {}


def figure(name):
    def register(fn):
        FIGURES[name] = fn
        return fn
    return register


def hhmm(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"


def hhmmss(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def choose_spec(run: runio.RunDir | Path, scenario: Path, given: Path | None) -> Path:
    """The cablecar.xml to draw: --spec, else the run's expanded output_cablecar.xml, else a copy cablecar.xml in the
    run directory, else the one in the directory scenario (a fallback; main passes scenarios/cablecar)."""
    run = runio.as_run(run)
    if given is not None:
        path, source = given, "--spec"
    elif run.root_file("output_cablecar.xml").exists():
        path, source = run.root_file("output_cablecar.xml"), "output_cablecar.xml of the run; scenario fallback used 0 of 1 times"
    elif (run.path / "cablecar.xml").exists():
        path, source = run.path / "cablecar.xml", "copy in the run directory; scenario fallback used 0 of 1 times"
    else:
        path = scenario / "cablecar.xml"
        source = (f"FALLBACK, scenario fallback used 1 of 1 times: {run.path} has neither "
                  f"{run.root_file('output_cablecar.xml').name} nor cablecar.xml, so this is the spec of "
                  f"the scenario, which may have changed since the run")
    if not path.exists():
        raise SystemExit(f"error: the spec {path} does not exist")
    print(f"spec: {path} ({source})")
    return path


class Run:
    """Lazy access to one iteration of a run, to the scenario inputs and to the line the spec describes."""

    def __init__(self, run: runio.RunDir | Path, iteration: int, scenario: Path, spec: Path, cache: Path | None = None):
        self.dir, self.it, self.scenario, self.spec_path = runio.as_run(run), iteration, scenario, spec
        self.cache = cache  # where the caches go; None: into the run directory

    @cached_property
    def footer(self) -> str:
        """The line under every figure: the run, the iteration, and whether cabin, headway and service times are the
        placeholders of the grid example (a line without a technology preset) or those of a preset."""
        technology = self.spec["lines"][0].get("technology") if self.spec["lines"] else None
        what = (f"technology {technology}: cabin, headway and times of its preset" if technology else
                "cabin, headway and service times are placeholders")
        return f"Sioux Falls run {self.dir.label}, iteration {self.it}  ·  {what}  ·  matsim-cablecar"

    @property
    def cache_dir(self) -> Path:
        """Where the caches of the figures go: --cache, else the run directory."""
        return self.cache or self.dir.path

    @cached_property
    def events(self) -> pd.DataFrame:
        return runio.cablecar_events(self.dir, self.it, self.cache)

    @cached_property
    def los(self) -> runio.AnalysisSettings:
        """The wait and area bounds of the run's analysis (its output config, else the defaults)."""
        return runio.analysis_settings(self.dir)

    @cached_property
    def stations(self) -> pd.DataFrame:
        stations = runio.stations_csv(self.dir, self.it)
        try:
            self.line.check(stations)
        except lineinfo.SpecError as e:
            raise lineinfo.SpecError(f"{e}; does the spec {self.spec_path} belong to the run {self.dir}?") from None
        return stations

    @cached_property
    def queue(self) -> pd.DataFrame:
        return runio.queue_per_minute(self.dir, self.it)

    @cached_property
    def passengers(self) -> pd.DataFrame:
        return runio.passengers(self.dir, self.it)

    @cached_property
    def spec(self) -> dict:
        return runio.cablecar_spec(self.spec_path)

    @cached_property
    def line(self) -> lineinfo.Line:
        line = lineinfo.Line(self.spec)
        if len(self.spec["lines"]) > 1:
            others = ", ".join(info["id"] for info in self.spec["lines"][1:])
            print(f"note: the spec has more than one line; the figures draw the first, {line.id} (not {others})")
        wide = [s for s in line.stations if len(s) > 3]
        if wide:
            print(f"note: station ids longer than three characters ({', '.join(wide)}) do not fit the axis labels of "
                  f"space-time and the legend of queue-day; check those two figures")
        return line

    @cached_property
    def colours(self) -> dict:
        """Route id -> colour: the first route cyan, the second magenta."""
        return neon.route_colours(self.line.routes)

    @cached_property
    def boarding(self) -> list:
        """(station, route) of every boarding stop, in route order."""
        return self.line.boarding

    @cached_property
    def facilities(self) -> dict:
        """(station, route) of every boarding stop -> stop facility id."""
        return self.line.facilities(self.stations)

    @cached_property
    def strong(self) -> list:
        """The two boarding stops with the most boardings (drawn in full colour), the earlier queue peak first."""
        strong = self.line.strong(self.stations)
        print("strong stops (most boardings): " + ", ".join(f"{s} / {r}" for s, r in strong))
        return strong

    @cached_property
    def schedule(self) -> pttimes.Schedule:
        return pttimes.Schedule.load(self.scenario / "transitSchedule.xml.gz")

    @cached_property
    def bus_lines(self) -> list[str]:
        """The bus lines with a stop within 300 m of a station, in station order."""
        st = self.spec["stations"]
        return list(dict.fromkeys(line for s in self.line.stations
                                  for line in self.schedule.lines_near((st[s]["x"], st[s]["y"]))))

    @cached_property
    def bus_colours(self) -> dict:
        """Bus line -> colour for the lines at the stations (amber, magenta, violet, ...); the cable car stays cyan."""
        palette = [AMBER, MAGENTA, VIOLET, "#5FD4FF", "#C0EE22", "#F16C07"]
        return {line: palette[k % len(palette)] for k, line in enumerate(self.bus_lines)}

    @cached_property
    def focus(self) -> lineinfo.Focus:
        """The stop and minute of the largest queue: what the single-station figures look at."""
        focus = self.line.focus(self.stations, self.queue)
        what = ("FALLBACK, no boarding stop ever queues: the stop with the most boardings, its minute with the most "
                "queue entries; fallback used 1 of 1 times" if focus.fallback else
                f"largest queue, {focus.waiting} waiting; {focus.queueing} of {focus.stops} boarding stops ever queue; "
                "fallback used 0 of 1 times")
        print(f"focus: {focus.station} / {focus.route} at {hhmm(focus.minute * 60)} ({what})")
        return focus


# ---------------------------------------------------------------------------------------------------------------
# The station: one real sequence of cabin visits
# ---------------------------------------------------------------------------------------------------------------

@figure("station-visit")
def station_visit(run: Run, out: Path, cabins=5):
    ev = run.events
    focus = run.focus
    facility = run.facilities[(focus.station, focus.route)]
    a_close, b_open, b_close, rope = run.line.windows(focus.station, focus.route)
    capacity = run.line.capacity
    arrivals = ev[(ev.type == "VehicleArrivesAtFacility") & (ev.stop == facility)].sort_values("time")
    arrivals = arrivals.reset_index(drop=True)
    if len(arrivals) < cabins:
        raise lineinfo.SpecError(f"only {len(arrivals)} cabin visits at {facility}, the figure needs {cabins}")
    # the cabins shown: the visit nearest to the middle of the focus minute is the middle one of them
    centre = int((arrivals.time - (focus.minute * 60 + 30)).abs().idxmin())
    first = min(max(centre - cabins // 2, 0), len(arrivals) - cabins)
    visits = arrivals.iloc[first:first + cabins]
    closed = ev[(ev.type == "cablecarStopVisitClosed") & (ev.stop == facility)].set_index("vehicle")
    services = ev[(ev.type == "cablecarPassengerService") & (ev.stop == facility)]

    t0 = visits.time.iloc[0]
    headway = run.line.headway(focus.route)
    lanes = max(1, int(np.ceil((b_close - b_open) / headway - 1e-9)))  # cabins whose windows are open at once
    boarded = [int(closed.loc[v].boarded) for v in visits.vehicle]
    waiting = max(int(closed.loc[v].stillWaiting) for v in visits.vehicle)
    rhythm = (f"Boarding windows of {b_close - b_open:.0f} s open every {headway:.0f} s, so {number_word(lanes)} cabins "
              f"board at once; the next person takes the cabin whose door is free first."
              if lanes > 1 else
              f"Each cabin boards for {b_close - b_open:.0f} of every {headway:.0f} s; a person who no longer fits takes "
              f"the next cabin.")
    fig = neon.card(10, 6.0, "Anatomy of a station visit",
                    f"Station {focus.station}, direction {run.line.arrow(focus.route)}, {day_part(focus.minute)} peak: "
                    f"{number_word(cabins)} consecutive cabins, which take {min(boarded)} to {max(boarded)} people each "
                    f"while {'nobody waits' if waiting == 0 else f'at most {waiting} wait'}.\n{rhythm}", run.footer)
    ax = fig.add_axes([0.13, 0.15, 0.645, 0.59])
    neon.style_axes(ax, grid_axis=None)
    h = 0.52
    # the cabin before the first one shown: its passengers who did not fit are the white "next head" of the first row
    carried = []
    if first > 0:
        before = arrivals.vehicle.iloc[first - 1]
        carried = list(services[(services.vehicle == before) & (services.kind == "DURATION_ASSIGNED")].person)
    for i, (_, visit) in enumerate(visits.iterrows()):
        y = cabins - 1 - i
        arr = visit.time - t0
        ax.plot([arr, arr + rope], [y, y], color=AXIS, lw=0.8, zorder=1)
        for (x0, x1, colour, alpha) in ((arr, arr + a_close, AMBER, 0.07), (arr + b_open, arr + b_close, CYAN, 0.12),
                                       (arr + b_close, arr + rope, VIOLET, 0.10)):
            ax.add_patch(Rectangle((x0, y - h / 2), x1 - x0, h, facecolor=colour, alpha=alpha, lw=0, zorder=1))
        ax.plot([arr + b_open, arr + b_close], [y + h / 2] * 2, color=CYAN, lw=0.8, alpha=0.55, zorder=2)
        ax.plot([arr + b_open, arr + b_close], [y - h / 2] * 2, color=CYAN, lw=0.8, alpha=0.55, zorder=2)
        mine = services[services.vehicle == visit.vehicle]
        last_end = arr + b_open
        for _, s in mine[mine.kind == "SERVICE_STARTED"].iterrows():
            vs, ve = float(s.virtualStart) - t0, float(s.virtualEnd) - t0
            colour = AMBER if s.process == "ALIGHTING" else CYAN
            highlight = (s.process == "BOARDING" and s.person in carried)
            if highlight:
                colour = WHITE
            bh = 0.30
            ax.add_patch(Rectangle((vs, y - bh / 2 - 0.05), ve - vs, bh + 0.1, facecolor=colour, alpha=0.18, lw=0,
                                   zorder=3))
            ax.add_patch(Rectangle((vs, y - bh / 2), ve - vs, bh, facecolor=colour, edgecolor=BG, lw=1.4,
                                   zorder=4))
            if s.process == "BOARDING":
                last_end = max(last_end, ve)
        for _, s in mine[mine.kind == "DURATION_ASSIGNED"].iterrows():
            carried.append(s.person)
            d = float(s.duration)
            ax.add_patch(Rectangle((last_end + 0.06, y - 0.15), d - 0.12, 0.30, facecolor="none", edgecolor=WHITE,
                                   lw=0.9, alpha=0.75, zorder=4))
            ax.plot([arr + b_close] * 2, [y - 0.32, y + 0.32], color=WHITE, lw=0.9, alpha=0.6, zorder=4)
            if i < cabins - 1:
                nxt = services[(services.vehicle == visits.vehicle.iloc[i + 1]) & (services.person == s.person)
                               & (services.kind == "SERVICE_STARTED")]
                target = float(nxt.virtualStart.iloc[0]) - t0 + 0.4 if len(nxt) else arr + rope
                arrow = FancyArrowPatch((last_end + d * 0.6, y - 0.17), (target, y - 1 + 0.2),
                                        connectionstyle="arc3,rad=-0.3", arrowstyle="-|>,head_length=3,head_width=2",
                                        color=WHITE, lw=0.9, alpha=0.8, zorder=5)
                ax.add_patch(arrow)
        c = closed.loc[visit.vehicle]
        ax.text(arr + rope + 0.8, y + 0.07, f"{int(c.boarded)} in" + (f", {int(c.alighted)} out" if c.alighted else ""),
                color=TEXT, fontsize=8.5, va="bottom")
        ax.text(arr + rope + 0.8, y - 0.07, f"{int(c.occupancy)}/{capacity} seats  ·  "
                f"{c.reason.replace('_', ' ').lower()}  ·  {int(c.stillWaiting)} waiting",
                color=TEXT2, fontsize=7.2, va="top")
        ax.text(-1.2, y, f"cabin {visit.vehicle.split('_')[-1]}", color=TEXT, fontsize=8.5, ha="right", va="bottom")
        ax.text(-1.2, y - 0.05, f"arrives {hhmmss(visit.time)}", color=MUTED, fontsize=7, ha="right", va="top")
    # strip: when does the station board, and with how many cabins at once? (one lane per cabin boarding at once)
    yb = -1.25
    last = visits.time.iloc[-1] - t0
    ax.plot([0, last + rope], [yb, yb], color=AXIS, lw=0.8)
    lane_h = 0.32 / lanes
    for k, (_, visit) in enumerate(visits.iterrows()):
        arr = visit.time - t0
        ax.add_patch(Rectangle((arr + b_open, yb + 0.16 - (k % lanes + 1) * lane_h), b_close - b_open, lane_h,
                               facecolor=CYAN, alpha=0.85, edgecolor=BG, lw=1.2, zorder=3))
    for k in range(cabins - 1):
        gap = (visits.time.iloc[k + 1] + b_open) - (visits.time.iloc[k] + b_close)
        if gap >= 1:
            ax.text(visits.time.iloc[k] - t0 + b_close + gap / 2, yb - 0.30, f"{gap:.0f} s idle", color=MUTED,
                    fontsize=6.5, ha="center", va="top")
    ax.text(-1.2, yb, "station boards", color=TEXT, fontsize=8.5, ha="right", va="bottom")
    ax.text(-1.2, yb - 0.05, f"{number_word(lanes)} cabins at once" if lanes > 1 else
            f"{b_close - b_open:.0f} of every {headway:.0f} s", color=MUTED, fontsize=7, ha="right", va="top")
    ax.set_xlim(-0.5, last + rope + 0.5)
    ax.set_ylim(yb - 0.6, cabins - 0.45)
    ax.set_yticks([])
    ticks = np.arange(0, last + rope + 1, 6)
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"+{t:.0f}" for t in ticks], fontsize=7.5)
    ax.set_xlabel(f"seconds after {hhmmss(t0)}", fontsize=8, color=MUTED, labelpad=6)
    ax.spines["bottom"].set_visible(False)
    # legend
    lx, ly = 0.045, 0.775
    items = [("alighting window", AMBER, 0.25), ("boarding window", CYAN, 0.3), ("rope coupling", VIOLET, 0.3),
             ("alighting", AMBER, 1), ("boarding", CYAN, 1),
             ("a head that boards the next cabin instead", WHITE, 1)]
    for label, colour, alpha in items:
        fig.patches.append(Rectangle((lx, ly), 0.012, 0.02, transform=fig.transFigure, facecolor=colour,
                                     alpha=alpha, lw=0))
        fig.text(lx + 0.017, ly + 0.010, label, color=TEXT2, fontsize=7.2, va="center")
        lx += 0.03 + len(label) * 0.0062
    neon.save(fig, out / "station-visit.png")


# ---------------------------------------------------------------------------------------------------------------
# Shared helpers for the station results
# ---------------------------------------------------------------------------------------------------------------

def day_part(minute: float) -> str:
    """'morning', 'afternoon' or 'evening' for a minute of the day."""
    return "morning" if minute < 12 * 60 else "afternoon" if minute < 16 * 60 else "evening"


def facility_label(run: Run, station: str, route: str) -> str:
    return f"{station}  ·  {run.line.arrow(route)}"


def facility_colour(run: Run, station: str, route: str, weak_alpha: float = 0.55):
    colour = run.colours[route]
    return colour if (station, route) in run.strong else neon.dim(colour, weak_alpha)


def minutes(run: Run, station: str, route: str, lo: int, hi: int) -> pd.DataFrame:
    """Per-minute rows of one facility on [lo, hi], with zero counts where the analysis wrote no row."""
    q = run.queue[(run.queue.station == station) & (run.queue.route == route)].set_index("minute")
    full = q.reindex(range(lo, hi + 1))
    for col in ("queueEntries", "servicesStarted", "meanWaiting", "maxWaiting", "waitingAtEnd"):
        full[col] = full[col].fillna(0)
    return full


def time_axis(ax, lo_min: int, hi_min: int, step_min: int) -> None:
    ticks = np.arange(np.ceil(lo_min / step_min) * step_min, hi_min + 1, step_min)
    ax.set_xticks(ticks)
    ax.set_xticklabels([hhmm(t * 60) for t in ticks])
    ax.set_xlim(lo_min, hi_min)


# ---------------------------------------------------------------------------------------------------------------
# The alignment
# ---------------------------------------------------------------------------------------------------------------

@figure("siouxfalls-line")
def siouxfalls_line(run: Run, out: Path):
    from matplotlib.colors import LinearSegmentedColormap
    from scipy.ndimage import gaussian_filter
    _, ends = runio.network(run.scenario / "network.xml.gz")
    routes, stops = runio.bus_routes(run.scenario / "transitSchedule.xml.gz", ends)
    acts = runio.activity_coordinates(run.scenario / "population.xml.gz", run.cache_dir)
    line = run.line
    st = run.spec["stations"]
    order = line.stations
    xs, ys = [st[s]["x"] for s in order], [st[s]["y"] for s in order]
    seg = np.array(list(ends.values()))
    farthest = max(min(np.hypot(x - sx, y - sy) for x, y in stops.values()) for sx, sy in zip(xs, ys))
    fig = neon.card(10, 5.9, f"Line {line.id} on Sioux Falls",
                    f"{number_word(len(order)).capitalize()} stations over {line.length / 1000:.1f} km. Every station "
                    f"lies within {np.ceil(farthest / 10) * 10:.0f} m of a bus stop, and its marker grows with its "
                    f"boardings.\nGlow: where the {len(acts):,} activities of the plans take place.", run.footer)
    haze = LinearSegmentedColormap.from_list("haze", [(0, (0.03, 0.04, 0.09, 0.0)), (0.35, (0.10, 0.10, 0.32, 0.55)),
                                                      (0.75, (0.30, 0.18, 0.75, 0.80)), (1, (0.75, 0.45, 1.0, 0.95))])
    boardings = run.stations.groupby("station").boardings.sum()

    def base(ax, bounds, lw_net, lw_bus, cell, blur, strength):
        x0, x1, y0, y1 = bounds
        bins = [np.arange(x0, x1 + cell, cell), np.arange(y0, y1 + cell, cell)]
        hist, _, _ = np.histogram2d(acts[:, 0], acts[:, 1], bins=bins)
        dens = gaussian_filter(np.log1p(hist), blur)
        ax.imshow(strength * dens.T / dens.max(), origin="lower", extent=(x0, x1, y0, y1), cmap=haze, vmin=0, vmax=1,
                  interpolation="bilinear", zorder=0)
        ax.add_collection(LineCollection(seg.reshape(-1, 2, 2), colors="#222B3D", linewidths=lw_net, zorder=1))
        ax.add_collection(LineCollection(routes, colors="#6E5BFF", linewidths=lw_bus, alpha=0.55, zorder=2))
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal")
        ax.axis("off")

    # overview
    axL = fig.add_axes([0.035, 0.07, 0.34, 0.72])
    nx = np.concatenate([seg[:, 0], seg[:, 2]])
    ny = np.concatenate([seg[:, 1], seg[:, 3]])
    lo_x, hi_x = np.percentile(nx, [0.5, 99.5])
    lo_y, hi_y = np.percentile(ny, [0.5, 99.5])
    base(axL, (lo_x, hi_x, lo_y, hi_y), 0.25, 0.5, 250, 1.6, 1.0)
    neon.glow_line(axL, xs, ys, CYAN, lw=1.6, glow=5)
    # the detail: the stations plus a margin, widened to the shape of its axes
    detail = [0.39, 0.07, 0.585, 0.72]
    zx0, zx1, zy0, zy1 = line.map_window(detail[2] * fig.get_figwidth() / (detail[3] * fig.get_figheight()))
    # The offsets below are metres for a detail 4450 m wide, the one of the first line; u keeps them the same size on
    # the page for a wider or narrower window.
    u = (zx1 - zx0) / 4450.0
    axL.add_patch(Rectangle((zx0, zy0), zx1 - zx0, zy1 - zy0, fill=False, edgecolor=TEXT2, lw=0.7, zorder=6))
    axL.text(lo_x, hi_y, "Sioux Falls, SD", color=TEXT2, fontsize=8, va="top")
    # detail
    axR = fig.add_axes(detail)
    base(axR, (zx0, zx1, zy0, zy1), 0.7, 1.2, 40 * u, 5.0, 0.62)
    near = [(x, y) for (x, y) in stops.values()
            if min(np.hypot(x - sx, y - sy) for sx, sy in zip(xs, ys)) < 300]
    if near:
        axR.scatter(*zip(*near), s=9, color="#B7A8FF", linewidths=0, zorder=4, alpha=0.9)
    neon.glow_line(axR, xs, ys, CYAN, lw=3.0, glow=12, layers=10, alpha=0.05, zorder=5)
    for a, b, sec in line.sections():
        mx, my = (st[a]["x"] + st[b]["x"]) / 2, (st[a]["y"] + st[b]["y"]) / 2
        # the text runs along the section, never upside down, and sits on its right-hand side (below, for a section
        # that runs west to east)
        ang = (np.degrees(np.arctan2(st[b]["y"] - st[a]["y"], st[b]["x"] - st[a]["x"])) + 80) % 180 - 80
        side = np.radians(ang)
        axR.text(mx + 110 * u * np.sin(side), my - 110 * u * np.cos(side),
                 f"{sec['distance']:,.0f} m  ·  {sec['time']:.0f} s", color=TEXT2, fontsize=7.5, ha="center",
                 va="top", rotation=ang, rotation_mode="anchor", zorder=7)
    west_east = max(xs) - min(xs) >= max(ys) - min(ys)
    for s in order:
        x, y = st[s]["x"], st[s]["y"]
        neon.glow_dot(axR, x, y, CYAN, size=60 + boardings.get(s, 0) / 12, glow=5, zorder=8)
        name, count = f"{s}  {st[s]['name']}", f"{boardings.get(s, 0):,} boardings"
        if west_east:  # the name above the marker, the boardings below
            axR.text(x, y + 150 * u, name, color=TEXT, fontsize=10, ha="center", va="bottom", zorder=9)
            axR.text(x, y - 290 * u, count, color=TEXT2, fontsize=7.5, ha="center", va="top", zorder=9)
        else:  # south-north: both beside the marker, on the side the section labels are not
            axR.text(x - 170 * u, y + 30 * u, name, color=TEXT, fontsize=10, ha="right", va="bottom", zorder=9)
            axR.text(x - 170 * u, y - 30 * u, count, color=TEXT2, fontsize=7.5, ha="right", va="top", zorder=9)
    # scale bar and legend
    bar = min((100, 200, 500, 1000, 2000, 5000, 10000), key=lambda length: abs(length - 0.22 * (zx1 - zx0)))
    sx0, sy0 = zx0 + 150 * u, zy0 + 170 * u
    axR.plot([sx0, sx0 + bar], [sy0, sy0], color=TEXT2, lw=1.2, solid_capstyle="butt", zorder=9)
    axR.text(sx0 + bar / 2, sy0 + 50 * u, f"{bar / 1000:g} km" if bar >= 1000 else f"{bar} m", color=TEXT2,
             fontsize=7.5, ha="center", va="bottom", zorder=9)
    lx = zx1 - 1650 * u
    for k, (label, colour, kind) in enumerate(((f"cable car {line.id} ({line.headway_text()} s headway)", CYAN, "line"),
                                               ("bus routes", "#6E5BFF", "line"),
                                               ("bus stops within 300 m", "#B7A8FF", "dot"))):
        ly = zy0 + (480 - k * 150) * u
        if kind == "line":
            axR.plot([lx, lx + 160 * u], [ly, ly], color=colour, lw=2 if k == 0 else 1.2, zorder=9)
        else:
            axR.scatter([lx + 80 * u], [ly], s=9, color=colour, zorder=9)
        axR.text(lx + 220 * u, ly, label, color=TEXT2, fontsize=7.5, va="center", zorder=9)
    neon.save(fig, out / "siouxfalls-line.png")


def join_words(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def distance_to_path(point, path) -> float:
    """Metres from a point to the nearest point of a polyline."""
    p = np.asarray(point, dtype=float)
    best = float("inf")
    for a, b in itertools.pairwise(np.asarray(path, dtype=float)):
        v = b - a
        t = np.clip(np.dot(p - a, v) / np.dot(v, v), 0, 1)
        best = min(best, float(np.hypot(*(p - (a + t * v)))))
    return best


@figure("siouxfalls-why-here")
def siouxfalls_why_here(run: Run, out: Path):
    """The bus lines the stations link, and where those lines meet without the cable car."""
    from matplotlib.colors import LinearSegmentedColormap
    from scipy.ndimage import gaussian_filter
    _, ends = runio.network(run.scenario / "network.xml.gz")
    bus = runio.bus_line_routes(run.scenario / "transitSchedule.xml.gz", ends)
    acts = runio.activity_coordinates(run.scenario / "population.xml.gz", run.cache_dir)
    line, schedule, colours = run.line, run.schedule, run.bus_colours
    st = run.spec["stations"]
    path = [(st[s]["x"], st[s]["y"]) for s in line.stations]
    linked = run.bus_lines
    meet, never = [], []
    for a, b in itertools.combinations(linked, 2):
        point = schedule.meeting(a, b)
        if point is None:
            never.append((a, b))
        else:
            meet.append((a, b, point, distance_to_path(point, path)))
    along = pttimes.share_along(path, [p for _, p in bus])
    clauses = [f"{a} and {b} meet {d / 1000:.1f} km from it" if d >= 300 else f"{a} and {b} meet at it"
               for a, b, _, d in meet] + [f"{a} and {b} never meet" for a, b in never]
    fig = neon.card(8.6, 9.4, "Why the line runs here",
                    f"Its {number_word(len(line.stations))} stations lie at stops of bus lines {join_words(linked)}, so "
                    f"every station is a transfer point.\nWithout the cable car, lines {join_words(clauses)}.\n"
                    + ("No bus runs along the line: " if along < 0.1 else "")
                    + f"{along:.0%} of it lies within 200 m of a bus route.",
                    "Bus routes from the scenario's schedule, along their links  ·  rings: the closest stops of two "
                    "lines (within 300 m)  ·  glow: where the activities of the plans take place")
    ax = fig.add_axes([0.03, 0.05, 0.94, 0.78])
    xs = [p[0] for p in path] + [m[2][0] for m in meet]
    ys = [p[1] for p in path] + [m[2][1] for m in meet]
    margin = 900.0
    x0, x1, y0, y1 = min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin
    aspect = 0.94 * fig.get_figwidth() / (0.78 * fig.get_figheight())
    if (x1 - x0) / (y1 - y0) < aspect:
        grow = ((y1 - y0) * aspect - (x1 - x0)) / 2
        x0, x1 = x0 - grow, x1 + grow
    else:
        grow = ((x1 - x0) / aspect - (y1 - y0)) / 2
        y0, y1 = y0 - grow, y1 + grow
    u = (x1 - x0) / 6400.0
    cell = 50 * u
    hist, _, _ = np.histogram2d(acts[:, 0], acts[:, 1], bins=[np.arange(x0, x1 + cell, cell), np.arange(y0, y1 + cell, cell)])
    dens = gaussian_filter(np.log1p(hist), 4)
    haze = LinearSegmentedColormap.from_list("haze", [(0, (0.03, 0.04, 0.09, 0.0)), (0.35, (0.10, 0.10, 0.32, 0.55)),
                                                      (0.75, (0.30, 0.18, 0.75, 0.80)), (1, (0.75, 0.45, 1.0, 0.95))])
    ax.imshow(0.5 * dens.T / dens.max(), origin="lower", extent=(x0, x1, y0, y1), cmap=haze, vmin=0, vmax=1,
              interpolation="bilinear", zorder=0)
    seg = np.array(list(ends.values()))
    ax.add_collection(LineCollection(seg.reshape(-1, 2, 2), colors="#1C2333", linewidths=0.35, zorder=1))
    for name, pts in bus:
        if name not in colours:
            ax.plot(pts[:, 0], pts[:, 1], color="#3B4160", lw=1.4, zorder=2, solid_capstyle="round")
    for name, pts in bus:
        if name in colours:
            ax.plot(pts[:, 0], pts[:, 1], color=colours[name], lw=2.0, alpha=0.9, zorder=3, solid_capstyle="round")
    for a, b, (mx, my), _ in meet:
        ax.scatter([mx], [my], s=150, facecolors="none", edgecolors=TEXT, linewidths=1.2, zorder=6)
        ax.text(mx + 170 * u, my, f"{a} meets {b}", color=TEXT, fontsize=8.5, va="center", ha="left", zorder=6)
    neon.glow_line(ax, [p[0] for p in path], [p[1] for p in path], CYAN, lw=3.4, glow=13, layers=10, alpha=0.05,
                   zorder=7)
    for s, (x, y) in zip(line.stations, path):
        neon.glow_dot(ax, x, y, CYAN, size=90, zorder=8)
        ax.scatter([x], [y], s=22, color=BG, zorder=9, linewidths=0)
        ax.text(x - 200 * u, y, s, color=TEXT, fontsize=13, fontweight="bold", ha="right", va="center", zorder=9)
        here = schedule.lines_near((x, y))
        if here:
            ax.text(x - 650 * u, y + 130 * u, "bus " + "/".join(here), color=TEXT, fontsize=9, ha="right", va="center",
                    zorder=9,
                    bbox=dict(boxstyle="round,pad=0.25", fc=BG, ec=colours.get(here[0], TEXT2), lw=1.0))
    mid = len(path) // 2
    ax.text((path[mid - 1][0] + path[mid][0]) / 2 + 220 * u, (path[mid - 1][1] + path[mid][1]) / 2,
            f"cable car\n{line.length / 1000:.1f} km", color=TEXT2, fontsize=8.5, ha="left", va="center", zorder=9)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.plot([x1 - 1400 * u, x1 - 400 * u], [y0 + 250 * u] * 2, color=TEXT2, lw=1.2, zorder=9)
    ax.text(x1 - 900 * u, y0 + 330 * u, "1 km" if abs(u - 1) < 0.35 else f"{1000 * u:,.0f} m", color=TEXT2,
            fontsize=8, ha="center", va="bottom", zorder=9)
    neon.save(fig, out / "siouxfalls-why-here.png")


@figure("siouxfalls-travel-times")
def siouxfalls_travel_times(run: Run, out: Path):
    """Public transport between the station areas: by bus without the cable car, against the cable car."""
    line, schedule = run.line, run.schedule
    st = run.spec["stations"]
    xy = {s: (st[s]["x"], st[s]["y"]) for s in line.stations}
    rows = []
    pairs = sorted(itertools.combinations(line.stations, 2),
                   key=lambda p: (line.stations.index(p[1]) - line.stations.index(p[0]), line.stations.index(p[0])))
    for a, b in pairs:
        there, lines = schedule.bus_trip(xy[a], xy[b])
        back, _ = schedule.bus_trip(xy[b], xy[a])
        rows.append((f"{a} ↔ {b}", (there + back) / 2 / 60, (line.ride_time(a, b) + line.ride_time(b, a)) / 2 / 60,
                     lines))
    finite = [r[1] for r in rows if np.isfinite(r[1])]
    transfers = sorted({len(r[3]) - 1 for r in rows if r[3]})
    headways = sorted({round(r.headway / 60) for r in schedule.routes})
    fig = neon.card(8.6, 4.9, "Minutes instead of a detour",
                    f"Between the station areas the bus takes {min(finite):.0f} to {max(finite):.0f} minutes, with "
                    f"{' or '.join(str(t) for t in transfers)} transfer{'s' if max(transfers) > 1 else ''}. The cable "
                    f"car takes "
                    f"{min(r[2] for r in rows):.0f} to {max(r[2] for r in rows):.0f} minutes.",
                    f"Half the headway as waiting per boarding (bus every {join_words([str(h) for h in headways])} min, "
                    f"cable car every {line.headway_text()} s), in-vehicle times from the schedules, transfer walks; the "
                    f"cable car\nruns at the travel times of its sections and stays at a station in between until its "
                    f"rope coupling; mean of both directions")
    ax = fig.add_axes([0.16, 0.16, 0.74, 0.56])
    neon.style_axes(ax, grid_axis="x")
    h = 0.32
    top = max(max(finite), max(r[2] for r in rows))
    for k, (label, bus, cable, lines) in enumerate(rows):
        y = len(rows) - 1 - k
        if np.isfinite(bus):
            ax.barh(y + h / 2 + 0.03, bus, height=h, color="#8A7BFF", zorder=3)
            count = len(lines) - 1
            text = f"{bus:.0f} min · bus {'+'.join(lines)} · {count} transfer{'' if count == 1 else 's'}"
            ax.text(bus + 0.012 * top, y + h / 2 + 0.03, text, color=TEXT2, fontsize=8.5, va="center")
        else:
            ax.text(0.012 * top, y + h / 2 + 0.03, "no bus connection", color=TEXT2, fontsize=8.5, va="center")
        ax.barh(y - h / 2 - 0.03, cable, height=h, color=CYAN, zorder=3)
        ax.text(cable + 0.012 * top, y - h / 2 - 0.03, f"{cable:.0f} min", color=TEXT, fontsize=8.5, va="center",
                fontweight="bold")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows][::-1], color=TEXT, fontsize=10)
    ax.set_xlim(0, top * 1.45)
    ax.set_xlabel("minutes", color=TEXT2, fontsize=8.5)
    ax.tick_params(axis="x", colors=TEXT2, labelsize=8)
    ax.tick_params(axis="y", length=0)
    lx = 0.16
    for colour, text in (("#8A7BFF", "bus, no cable car"), (CYAN, "cable car")):
        ax.figure.patches.append(Rectangle((lx, 0.768), 0.016, 0.026, transform=fig.transFigure, facecolor=colour,
                                           edgecolor="none"))
        fig.text(lx + 0.024, 0.781, text, color=TEXT2, fontsize=9, va="center")
        lx += 0.2
    neon.save(fig, out / "siouxfalls-travel-times.png")


@figure("siouxfalls-transfers")
def siouxfalls_transfers(run: Run, out: Path):
    """How the riders of the last iteration reach and leave every station: on foot, or from or to which bus line."""
    import matplotlib.ticker as ticker
    line = run.line
    station_of = {f"cc_{route}_{s}": s for route in line.routes for s in line.route_stations(route)}
    legs = runio.legs(run.dir)
    pt = legs[legs.transit_line.notna()].copy()
    pt["t"] = pd.to_timedelta(pt.dep_time).dt.total_seconds()
    pt = pt.sort_values(["trip_id", "t"])
    pt["before"] = pt.groupby("trip_id").transit_line.shift(1)
    pt["after"] = pt.groupby("trip_id").transit_line.shift(-1)
    cc = pt[pt.access_stop_id.isin(station_of)].copy()

    def mode(transit_line):
        if pd.isna(transit_line):
            return "on foot"
        return "cable car" if str(transit_line).startswith("cc_") else "bus " + pttimes.line_name(str(transit_line))

    cc["from"] = cc.before.map(mode)
    cc["to"] = cc.after.map(mode)
    cc["board"] = cc.access_stop_id.map(station_of)
    cc["alight"] = cc.egress_stop_id.map(station_of)
    board = cc.groupby(["board", "from"]).size().unstack(fill_value=0)
    alight = cc.groupby(["alight", "to"]).size().unstack(fill_value=0)
    share = float(((cc["from"] != "on foot") | (cc["to"] != "on foot")).mean())
    kinds = sorted({k for k in list(board.columns) + list(alight.columns) if k != "on foot"},
                   key=lambda k: (k.removeprefix("bus ") not in run.bus_lines, k))
    spare = iter(["#5FD4FF", "#C0EE22", "#F16C07", "#37FFD3", WHITE])
    colour = {k: run.bus_colours.get(k.removeprefix("bus "), None) or next(spare) for k in kinds}
    colour["on foot"] = "#3A4256"
    kinds.append("on foot")
    title = "Most riders change from or to a bus" if share >= 0.5 else "How riders reach and leave the line"
    fig = neon.card(8.6, 5.4, title,
                    f"How the {len(cc):,} rides of the last iteration reach and leave each station: {share:.0%} of them "
                    "come from a bus or go on to one.\nUpper bar of each station: boarding there; lower bar: alighting "
                    "there.",
                    f"Last iteration of the run {run.dir.label}  ·  MATSim's output_legs: the public transport leg "
                    "before and after each cable car leg of a trip")
    ax = fig.add_axes([0.10, 0.12, 0.76, 0.60])
    neon.style_axes(ax, grid_axis="x")
    for k, station in enumerate(line.stations):
        y = len(line.stations) - 1 - k
        for dy, table, word in ((0.18, board, "board"), (-0.18, alight, "alight")):
            if station not in table.index:
                continue
            row = table.loc[station]
            total = row.sum()
            left = 0.0
            for kind in kinds:
                v = float(row.get(kind, 0)) / total if total else 0.0
                if v <= 0:
                    continue
                ax.barh(y + dy, v, left=left, height=0.3, color=colour[kind], edgecolor=BG, linewidth=1.2, zorder=3)
                if v >= 0.07:
                    ax.text(left + v / 2, y + dy, f"{v:.0%}", color=TEXT if kind == "on foot" else BG, fontsize=7.5,
                            ha="center", va="center", fontweight="bold", zorder=4)
                left += v
            ax.text(1.01, y + dy, f"{word} {total:,.0f}", color=TEXT2, fontsize=7.5, va="center", ha="left")
    ax.set_yticks(range(len(line.stations)))
    ax.set_yticklabels(line.stations[::-1], color=TEXT, fontsize=12, fontweight="bold")
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(ticker.PercentFormatter(1.0))
    ax.tick_params(axis="x", colors=TEXT2, labelsize=8)
    ax.tick_params(axis="y", length=0)
    lx = 0.10
    for kind in kinds:
        fig.patches.append(Rectangle((lx, 0.768), 0.014, 0.024, transform=fig.transFigure, facecolor=colour[kind],
                                     edgecolor="none"))
        fig.text(lx + 0.02, 0.78, kind, color=TEXT2, fontsize=8.5, va="center")
        lx += 0.12
    neon.save(fig, out / "siouxfalls-transfers.png")


@figure("space-time")
def space_time(run: Run, out: Path):
    feats = runio.trajectories(run.dir, run.it)
    line, focus = run.line, run.focus
    lo, hi = line.space_time_window(focus)  # seconds
    pos = line.positions  # station -> metres along the first route
    order = {route: line.route_stations(route) for route in line.routes}
    closed = run.events[run.events.type == "cablecarStopVisitClosed"]
    occ = {(v, s): float(o) for v, s, o in zip(closed.vehicle, closed.stop, closed.occupancy)}
    capacity = line.capacity
    names = {r: neon.COLOUR_NAMES[run.colours[r]] for r in line.routes}
    cabins = join_words([f"{line.arrow(r)} cabins {names[r]}" for r in line.routes])
    # the fullest departures in the window: mean occupancy of the cabins leaving each boarding stop
    stop_of = {facility: key for key, facility in run.facilities.items()}
    window = closed[(closed.time >= lo) & (closed.time <= hi) & closed.stop.isin(stop_of)]
    fullest = window.groupby("stop").occupancy.mean()
    f_station, f_route = stop_of[fullest.idxmax()]
    fig = neon.card(10, 6.2, "Every cabin, every second",
                    f"Space-time diagram, {hhmm(lo)}–{hhmm(hi)}: each line is one cabin, brighter and thicker the fuller "
                    f"it is; {cabins}.\nThe fullest cabins leave {f_station} toward {line.destination(f_route)}, "
                    f"with {fullest.max():.1f} people on average. Below: people waiting at {focus.station} "
                    f"({line.arrow(focus.route)}).", run.footer)
    ax = fig.add_axes([0.09, 0.33, 0.885, 0.47])
    neon.style_axes(ax, grid_axis=None)
    for s, p in pos.items():
        ax.axhline(p / 1000, color=GRID, lw=0.8, zorder=0)
    segments = {r: ([], [], []) for r in order}
    for f in feats:
        route = f["properties"]["route"]
        pts = f["geometry"]["coordinates"]
        times = [p[3] for p in pts]
        if times[-1] < lo or times[0] > hi or len(pts) != 2 * len(order[route]):
            continue
        vehicle = f["properties"]["vehicle"]
        for i, station in enumerate(order[route]):
            t_arr, t_dep = times[2 * i], times[2 * i + 1]
            segs, alphas, widths = segments[route]
            segs.append([(t_arr / 60, pos[station] / 1000), (t_dep / 60, pos[station] / 1000)])
            alphas.append(0.10)
            widths.append(0.6)
            if i + 1 < len(order[route]):  # the cabin leaves this stop with the occupancy of its visit
                o = occ.get((vehicle, run.facilities[(station, route)]), 0.0)
                nxt = order[route][i + 1]
                segs.append([(t_dep / 60, pos[station] / 1000), (times[2 * i + 2] / 60, pos[nxt] / 1000)])
                share = o / capacity
                alphas.append(0.10 + 0.90 * share ** 0.7)
                widths.append(0.4 + 1.6 * share)
    for route, (segs, alphas, widths) in segments.items():
        colours = [(*neon.to_rgb(run.colours[route]), a) for a in alphas]
        ax.add_collection(LineCollection(segs, colors=colours, linewidths=widths, capstyle="round", zorder=3))
    ax.set_ylim(-0.12, line.length / 1000 + 0.12)
    ax.set_yticks([p / 1000 for p in pos.values()])
    ax.set_yticklabels([f"{s}  {p / 1000:.2f} km" for s, p in pos.items()])
    time_axis(ax, lo / 60, hi / 60, 5)
    ax.tick_params(axis="x", labelbottom=False)
    ax.spines["bottom"].set_visible(False)
    # occupancy key
    kx, ky = 0.70, 0.825
    fig.text(kx - 0.01, ky + 0.012, "occupancy", color=TEXT2, fontsize=7.4, ha="right", va="center")
    for k, o in enumerate(range(0, capacity + 1, 2)):
        share = o / capacity
        x0 = kx + k * 0.045
        fig.add_artist(plt_line(fig, x0, ky, CYAN, 0.10 + 0.90 * share ** 0.7, 0.4 + 1.6 * share))
        fig.text(x0 + 0.016, ky - 0.012, f"{o}", color=MUTED, fontsize=6.8, ha="center", va="top")
    # queue strip
    axq = fig.add_axes([0.09, 0.105, 0.885, 0.19])
    neon.style_axes(axq, grid_axis="y")
    m = minutes(run, focus.station, focus.route, int(lo // 60), int(hi // 60))
    x = m.index.values + 0.5
    colour = run.colours[focus.route]
    axq.fill_between(x, m.meanWaiting.values, color=colour, alpha=0.12, lw=0, step=None)
    neon.glow_line(axq, x, m.meanWaiting.values, colour, lw=1.4, glow=5, layers=5)
    top = m.maxWaiting.idxmax()
    peak = max(m.maxWaiting.max(), 1)  # a stop that never queues still gets an axis
    axq.annotate(f"{int(m.maxWaiting.max())} waiting at {hhmm(top * 60)}", xy=(top + 0.5, m.meanWaiting[top]),
                 xytext=(top + 1.5, peak * 1.25), color=TEXT, fontsize=7.5, va="center",
                 arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6))
    axq.text(lo / 60 + 0.2, peak * 1.25, f"people waiting at {focus.station} ({line.arrow(focus.route)})",
             color=TEXT2, fontsize=7.5, va="center")
    axq.set_ylim(0, peak * 1.45)
    axq.yaxis.set_major_locator(neon.mpl.ticker.MaxNLocator(3))
    time_axis(axq, lo / 60, hi / 60, 5)
    neon.save(fig, out / "space-time.png")


def plt_line(fig, x0, y, colour, alpha, lw):
    from matplotlib.lines import Line2D
    return Line2D([x0, x0 + 0.032], [y + 0.012, y + 0.012], transform=fig.transFigure, color=colour, alpha=alpha,
                  lw=lw, solid_capstyle="round")


# ---------------------------------------------------------------------------------------------------------------
# Queues and level of service
# ---------------------------------------------------------------------------------------------------------------

def peak_span(run: Run, start: int) -> tuple[int, int]:
    """The minutes of the peak window that starts at minute `start`: cablecar.evaluation.peakWindowMinutes of the run."""
    return start, start + run.los.peak_window_minutes


def peak_words(run: Run) -> str:
    """The peak window as the texts name it, with its length."""
    return f"peak window ({run.los.peak_window_minutes} min)"


@figure("queue-day")
def queue_day(run: Run, out: Path):
    lo, hi = run.line.hours
    (a_station, a_route), (b_station, b_route) = run.strong  # the earlier queue peak first
    st = run.stations.set_index(["station", "route"])
    most = st.loc[run.boarding].maxWaiting.astype(int)
    if most.max() < 10:
        (w_station, w_route) = most.idxmax()
        lead = (f"Hardly anyone queues: at most {most.max()} people wait at once, at {w_station} toward "
                f"{run.line.destination(w_route)}.")
    else:
        part = [f"at {s} toward {run.line.destination(r)} in the {day_part(st.loc[(s, r), 'peakHourStart'])}"
                for s, r in ((a_station, a_route), (b_station, b_route))]
        lead = f"Two queues matter: {part[0]} and {part[1]}."
    fig = neon.card(10, 4.8, "Queues over the day",
                    f"Time-weighted number of people waiting per minute at every station that boards. {lead}\nShaded: "
                    f"the {peak_words(run)} of the two busiest stops, by queue entries. Labels read station · direction.",
                    run.footer)
    ax = fig.add_axes([0.07, 0.13, 0.80, 0.62])
    neon.style_axes(ax)
    for station, route in run.boarding:
        m = minutes(run, station, route, lo, hi)
        x = m.index.values + 0.5
        colour = facility_colour(run, station, route)
        strong = (station, route) in run.strong
        if strong:
            peak = st.loc[(station, route), "peakHourStart"]
            ax.axvspan(*peak_span(run, peak), color=run.colours[route], alpha=0.06, lw=0, zorder=0)
            ax.fill_between(x, m.meanWaiting.values, color=colour, alpha=0.10, lw=0, zorder=1)
            neon.glow_line(ax, x, m.meanWaiting.values, colour, lw=1.5, glow=6, layers=6)
            top = m.meanWaiting.idxmax()
            ax.annotate(f"{facility_label(run, station, route)}\nup to "
                        f"{int(st.loc[(station, route), 'maxWaiting'])} waiting", xy=(top + 0.5, m.meanWaiting.max()),
                        xytext=(top + 25, m.meanWaiting.max()), color=TEXT, fontsize=8, va="center",
                        arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6))
        else:
            ax.plot(x, m.meanWaiting.values, color=colour, lw=1.0, zorder=2)
    ax.set_ylabel("people waiting", fontsize=8)
    ax.set_ylim(0, None)
    time_axis(ax, lo, hi, 120)
    # legend (direct labels carry the two big ones; the legend names every boarding stop)
    for k, (station, route) in enumerate(run.boarding):
        y = 0.70 - k * 0.07
        fig.add_artist(plt_line(fig, 0.885, y, facility_colour(run, station, route), 1,
                                1.6 if (station, route) in run.strong else 1.0))
        fig.text(0.925, y + 0.012, facility_label(run, station, route), color=TEXT2, fontsize=7.5, va="center")
    neon.save(fig, out / "queue-day.png")


@figure("los-overview")
def los_overview(run: Run, out: Path):
    st = run.stations.set_index(["station", "route"])
    from matplotlib.transforms import blended_transform_factory
    area = run.line.area_text()
    against = f", against the placeholder area of {area}" if area else ""
    rows = st.loc[run.boarding]
    late = int(rows.waitsAtLeast20Min.fillna(0).sum())
    benchmark = "All waits meet the 20-minute benchmark" if late == 0 else f"{late:,} waits miss the 20-minute benchmark"
    grades = rows.areaLos.dropna()
    if grades.empty:
        area_text = "no stop has a waiting area"
    elif grades.max() == "A":
        area_text = "the waiting area stays at grade A everywhere"
    else:
        worst = grades.max()  # the grades A to F sort alphabetically
        at = [facility_label(run, s, r) for (s, r), g in grades.items() if g == worst]
        area_text = f"the area drops to {worst} at {join_words(at)}"
    fig = neon.card(10, 5.0, "Level of service per station",
                    f"Share of waits per Flesser grade (trips under 60 min), whole day and {peak_words(run)}. Right: waiting "
                    f"area per person at the largest\nqueue{against}. {benchmark}; {area_text}.", run.footer)
    ax = fig.add_axes([0.20, 0.10, 0.43, 0.60])
    neon.style_axes(ax, grid_axis=None)
    ax.spines["bottom"].set_visible(False)
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.6, len(run.boarding) - 0.4)
    ax.set_yticks([])
    ax.set_xticks([])
    mixed = blended_transform_factory(fig.transFigure, ax.transData)
    for k, (station, route) in enumerate(run.boarding):
        row = st.loc[(station, route)]
        y0 = (len(run.boarding) - 1 - k) * 1.0
        los_bar(ax, y0 + 0.15, {g: row[f"los{g}"] for g in LOS_GRADES}, 0.22)
        los_bar(ax, y0 - 0.15, {g: row[f"peakLos{g}"] for g in LOS_GRADES}, 0.22)
        ax.text(-0.015, y0 + 0.15, "whole day", color=MUTED, fontsize=7, ha="right", va="center")
        ax.text(-0.015, y0 - 0.15, "peak window", color=MUTED, fontsize=7, ha="right", va="center")
        ax.text(0.045, y0, facility_label(run, station, route), color=TEXT, fontsize=9.5, va="center",
                transform=mixed)
        ax.text(0.66, y0 + 0.13, f"{int(row.boardings):,} boardings", color=TEXT, fontsize=8, va="center",
                transform=mixed)
        ax.text(0.66, y0 - 0.15, f"wait mean {row.waitMean:.0f} s  ·  P95 {row.waitP95:.0f} s  ·  "
                f"max {row.waitMax:.0f} s", color=TEXT2, fontsize=7.2, va="center", transform=mixed)
        grade = row.areaLos
        if isinstance(grade, str):
            ax.add_patch(Rectangle((0.885, y0 - 0.26), 0.032, 0.52, transform=mixed, facecolor=LOS_COLOURS[grade],
                                   lw=0, clip_on=False))
            ax.text(0.901, y0, grade, color=BG, fontsize=11, ha="center", va="center", transform=mixed)
            per_person = row.areaPerPersonAtPeak
            ax.text(0.925, y0 + 0.12, f"{per_person:.0f}" if per_person >= 10 else f"{per_person:.2f}", color=TEXT,
                    fontsize=7.5, va="center",
                    transform=mixed)
            ax.text(0.925, y0 - 0.14, "m² per person", color=MUTED, fontsize=6.6, va="center", transform=mixed)
    ax.text(0.66, len(run.boarding) - 0.42, "boardings and waits", color=MUTED, fontsize=7, va="bottom",
            transform=mixed)
    ax.text(0.885, len(run.boarding) - 0.42, "area LOS at the peak", color=MUTED, fontsize=7, va="bottom",
            transform=mixed)
    lx = 0.20
    for grade, b in zip(LOS_GRADES, neon.wait_bound_labels(run.los)):
        fig.patches.append(Rectangle((lx, 0.745), 0.018, 0.032, transform=fig.transFigure,
                                     facecolor=LOS_COLOURS[grade], lw=0))
        fig.text(lx + 0.009, 0.761, grade, color=BG, fontsize=7.5, ha="center", va="center")
        fig.text(lx + 0.023, 0.761, b, color=TEXT2, fontsize=7, va="center")
        lx += 0.07
    neon.save(fig, out / "los-overview.png")


@figure("waits-by-minute")
def waits_by_minute(run: Run, out: Path):
    station, route = run.focus.station, run.focus.route
    lo, hi = run.line.waits_window(run.focus)  # minutes
    p = run.passengers
    p = p[(p.station == station) & (p.route == route) & (p.state == "BOARDED")]
    p = p[(p.queueEntry >= lo * 60) & (p.queueEntry < hi * 60)]
    m = minutes(run, station, route, lo, hi)
    longest = float(p["wait"].max()) if len(p) else 0.0
    bounds = neon.wait_bounds_min(run.los)
    grade = LOS_GRADES[int(np.searchsorted(bounds, longest / 60, side="right")) - 1]
    tail = (f"Even the longest wait, {longest / 60:.1f} min, stays in grade {grade}." if longest >= 60 else
            f"Nobody waits longer than {longest:.0f} s: grade A throughout.")
    fig = neon.card(10, 4.9, "Waits against the LOS bands",
                    f"Station {station}, direction {run.line.arrow(route)}: every dot is one passenger's wait "
                    f"(service start − queue entry), plotted at the minute they joined the queue.\nThe line is the "
                    f"mean per minute. {tail}", run.footer)
    ax = fig.add_axes([0.07, 0.13, 0.81, 0.61])
    neon.style_axes(ax, grid_axis=None)
    ymax = 12.5
    for k, grade in enumerate(LOS_GRADES[:3]):
        y0, y1 = bounds[k], min(bounds[k + 1], ymax)
        ax.axhspan(y0, y1, color=LOS_COLOURS[grade], alpha=0.07, lw=0, zorder=0)
        ax.axhline(y0, color=LOS_COLOURS[grade], alpha=0.35, lw=0.7, zorder=1)
        ax.add_patch(Rectangle((hi + 1.2, (y0 + y1) / 2 - 0.55), 2.2, 1.1, facecolor=LOS_COLOURS[grade], lw=0,
                               clip_on=False))
        ax.text(hi + 2.3, (y0 + y1) / 2, grade, color=BG, fontsize=9, ha="center", va="center")
        ax.text(hi + 4.2, (y0 + y1) / 2, f"{y0}–{bounds[k + 1]} min", color=MUTED, fontsize=7,
                ha="left", va="center")
    x = p.queueEntry.values / 60
    colour = run.colours[route]
    ax.scatter(x, p["wait"].values / 60, s=5, color=colour, alpha=0.55, linewidths=0, zorder=3)
    mean = m.meanWait.values / 60
    neon.glow_line(ax, m.index.values + 0.5, mean, WHITE, lw=1.3, glow=5, layers=5, alpha=0.06, zorder=4)
    worst = p.loc[p["wait"].idxmax()]
    if worst["wait"] / 60 > ymax:
        print(f"note: waits-by-minute: the longest wait, {worst['wait'] / 60:.1f} min, lies above the y range "
              f"of {ymax} min; raise ymax in waits_by_minute")
    ax.annotate(f"longest wait {worst['wait'] / 60:.1f} min", xy=(worst.queueEntry / 60, worst["wait"] / 60),
                xytext=(worst.queueEntry / 60 + 6, worst["wait"] / 60 + 2.2), color=TEXT, fontsize=7.5,
                arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6))
    ax.set_ylim(0, ymax)
    ax.set_ylabel("wait (min)", fontsize=8)
    time_axis(ax, lo, hi, 15)
    ax.set_xlim(lo, hi)
    ax.set_xlabel("queue entry", fontsize=8, color=MUTED)
    fig.add_artist(plt_line(fig, 0.07, 0.765, WHITE, 1, 1.4))
    fig.text(0.106, 0.777, "mean wait per minute", color=TEXT2, fontsize=7.5, va="center")
    fig.patches.append(neon.mpl.patches.Circle((0.27, 0.777), 0.004, transform=fig.transFigure, color=colour))
    fig.text(0.278, 0.777, "one passenger", color=TEXT2, fontsize=7.5, va="center")
    neon.save(fig, out / "waits-by-minute.png")


@figure("arrivals-capacity")
def arrivals_capacity(run: Run, out: Path):
    station, route = run.focus.station, run.focus.route
    lo, hi = run.line.waits_window(run.focus)  # minutes
    st = run.stations.set_index(["station", "route"]).loc[(station, route)]
    m = minutes(run, station, route, lo, hi)
    arrivals, started = int(m.queueEntries.max()), int(m.servicesStarted.max())
    if run.focus.waiting < 10:
        tail = (f"At most {arrivals} people arrive in one minute, and they start boarding within that minute: the "
                f"station keeps up.")
    else:
        tail = (f"At most {started} start boarding in one minute while up to {arrivals} arrive, so a queue "
                f"builds.")
    fig = neon.card(10, 4.9, "Arrivals against capacity",
                    f"Station {station}, direction {run.line.arrow(route)}, per minute. Bars: people joining the queue "
                    f"(λ). Cyan: boardings started (achieved μ). The cabins could take\n{st.nominalMu:.0f} people per "
                    f"minute. {tail}", run.footer)
    ax = fig.add_axes([0.07, 0.13, 0.80, 0.63])
    neon.style_axes(ax)
    x = m.index.values
    ax.bar(x + 0.5, m.queueEntries.values, width=0.72, color=AMBER, alpha=0.85, lw=0, zorder=2)
    neon.glow_line(ax, x + 0.5, m.servicesStarted.values, CYAN, lw=1.6, glow=6, layers=6, zorder=4)
    ax.axhline(st.nominalMu, color=TEXT2, lw=0.9, zorder=3)
    ax.text(hi + 1, st.nominalMu, f"nominal μ {st.nominalMu:.0f}/min\n{run.line.capacity} seats × "
            f"{60 / run.line.headway(route):g} cabins", color=TEXT2, fontsize=7.2, va="center")
    ax.text(hi + 1, started, f"most in one minute:\n{started} boardings", color=TEXT, fontsize=7.2, va="center")
    ax.set_ylabel("people per minute", fontsize=8)
    ax.set_ylim(0, max(m.queueEntries.max(), st.nominalMu) * 1.15)
    time_axis(ax, lo, hi, 15)
    fig.patches.append(Rectangle((0.07, 0.79), 0.012, 0.022, transform=fig.transFigure, facecolor=AMBER, lw=0))
    fig.text(0.087, 0.801, "queue entries λ", color=TEXT2, fontsize=7.5, va="center")
    fig.add_artist(plt_line(fig, 0.19, 0.789, CYAN, 1, 1.6))
    fig.text(0.227, 0.801, "boardings started μ", color=TEXT2, fontsize=7.5, va="center")
    neon.save(fig, out / "arrivals-capacity.png")


@figure("wait-heatmap")
def wait_heatmap(run: Run, out: Path):
    lo, hi = run.line.hours
    rows = []
    for station, route in run.boarding:
        m = minutes(run, station, route, lo, hi)
        rows.append(m.meanWait.values)
    data = np.array(rows, dtype=float)
    vmax = 300.0
    fig = neon.card(10, 3.8, "The pulse of the day",
                    f"Mean wait of the people who joined the queue in each minute, {hhmm(lo * 60)}–{hhmm(hi * 60)}. "
                    f"Darkest: nobody joined. The colour saturates at\n5 min, the bound between LOS A and B.",
                    run.footer)
    ax = fig.add_axes([0.14, 0.22, 0.79, 0.45])
    neon.style_axes(ax, grid_axis=None)
    ax.spines["bottom"].set_visible(False)
    cmap = neon.HEAT.copy()
    cmap.set_bad(neon.PANEL)
    img = ax.imshow(np.ma.masked_invalid(np.minimum(data, vmax)), aspect="auto", cmap=cmap, vmin=0, vmax=vmax,
                    interpolation="nearest", extent=(lo, hi + 1, len(run.boarding), 0))
    for k in range(1, len(run.boarding)):
        ax.axhline(k, color=BG, lw=3)
    ax.set_yticks(np.arange(len(run.boarding)) + 0.5)
    ax.set_yticklabels([facility_label(run, s, r) for s, r in run.boarding], fontsize=8.5, color=TEXT)
    time_axis(ax, lo, hi, 120)
    cax = fig.add_axes([0.72, 0.725, 0.21, 0.03])
    cb = fig.colorbar(img, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.set_ticks([0, 60, 120, 180, 240, 300])
    cb.set_ticklabels(["0", "1", "2", "3", "4", "5+ min"])
    cax.tick_params(labelsize=7, colors=TEXT2, length=0, pad=2)
    neon.save(fig, out / "wait-heatmap.png")


@figure("ridership-iterations")
def ridership_iterations(run: Run, out: Path):
    its = runio.analysed_iterations(run.dir)
    frames = []
    for it in its:
        s = runio.stations_csv(run.dir, it)
        s["iteration"] = it
        frames.append(s)
    data = pd.concat(frames)
    total = data.groupby("iteration").boardings.sum()
    # What the run says, not what an earlier run said: the course of the total, and the iteration at which innovation
    # stops (fractionOfIterationsToDisableInnovation of lastIteration, from the run's output config).
    peak = int(total.idxmax())
    course = (f"from {total.iloc[0]:,} in iteration {its[0]} to a maximum of {total.max():,} in iteration {peak} and "
              f"{total.iloc[-1]:,} in iteration {its[-1]}")
    last = int(run.dir.param("controller", "lastIteration"))
    innovation = int(float(run.dir.param("replanning", "fractionOfIterationsToDisableInnovation")) * last + 1e-9)
    fig = neon.card(10, 4.6, "Riders find the line",
                    "Cable car boardings per station over the MATSim iterations: agents re-plan routes and modes.\n"
                    f"All stations {course}.\nInnovation stops after iteration {innovation}; the last "
                    f"{last - innovation} iterations only select among the plans found so far.", run.footer)
    ax = fig.add_axes([0.07, 0.13, 0.76, 0.63])
    neon.style_axes(ax)
    neon.glow_line(ax, total.index, total.values, WHITE, lw=1.4, glow=5, layers=5, alpha=0.05)
    ax.scatter(total.index, total.values, s=14, color=WHITE, edgecolors=BG, linewidths=1.2, zorder=6)
    ymax = total.max() * 1.1
    labels = [(total.values[-1], f"all stations  {total.values[-1]:,}", TEXT)]
    for station, route in run.boarding:
        series = data[(data.station == station) & (data.route == route)].set_index("iteration").boardings
        colour = facility_colour(run, station, route)
        neon.glow_line(ax, series.index, series.values, colour, lw=1.4 if (station, route) in run.strong else 1.0,
                       glow=4, layers=4, alpha=0.05)
        labels.append((series.values[-1], f"{facility_label(run, station, route)}  {series.values[-1]:,}", TEXT2))
    # end labels with leader lines where they would collide
    gap = ymax * 0.055
    placed = []
    for y, text, colour in sorted(labels):
        ly = max(y, placed[-1] + gap) if placed else y
        placed.append(ly)
        x_end = its[-1]
        ax.plot([x_end + 0.6, x_end + 2.4, x_end + 3.6], [y, y, ly], color=MUTED, lw=0.6, clip_on=False)
        ax.text(x_end + 4.2, ly, text, color=colour, fontsize=7.8, va="center", clip_on=False)
    ax.set_xlim(-2, its[-1] + 2)
    ax.set_ylim(0, ymax)
    ax.set_xticks(its if len(its) <= 12 else [i for i in its if i % 50 == 0] or its[:1])
    ax.set_xlabel("iteration", fontsize=8, color=MUTED)
    ax.set_ylabel("boardings per day", fontsize=8)
    neon.save(fig, out / "ridership-iterations.png")


# ---------------------------------------------------------------------------------------------------------------
# Rules, scales and the architecture (no run data)
# ---------------------------------------------------------------------------------------------------------------

@figure("architecture")
def architecture(run: Run, out: Path):
    from matplotlib.patches import FancyBboxPatch
    fig = neon.card(10, 5.4, "How the pieces fit",
                    "The cable car is a normal transit line with one small vehicle per departure. Standard MATSim parts "
                    "route and move it;\nthe extension adds the station: queue, boarding windows and service times. "
                    "Everything it measures comes from the events.",
                    "matsim-cablecar  ·  CablecarModule installs the stop handler factory and the analysis")
    ax = fig.add_axes([0.02, 0.06, 0.96, 0.72])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 56)
    ax.axis("off")

    def box(x, y, w, h, title, lines, colour, core=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.6", facecolor=neon.PANEL,
                                    edgecolor=colour, lw=2.0 if core else 1.2, zorder=2))
        if core:
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.6", facecolor=colour,
                                        alpha=0.07, lw=0, zorder=2))
        ax.text(x + 1.6, y + h - 2.0, title, color=TEXT, fontsize=9.5 if core else 8.8, va="top", zorder=3)
        for k, line in enumerate(lines):
            ax.text(x + 1.6, y + h - 6.4 - k * 3.3, line, color=TEXT2, fontsize=7.2, va="top", zorder=3)

    def arrow(x0, y0, x1, y1, colour=MUTED, rad=0.0):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>,head_length=4,head_width=2.5",
                                     connectionstyle=f"arc3,rad={rad}", color=colour, lw=1.1, zorder=1))

    box(1, 30, 17, 22, "cablecar.xml", ["stations, sections", "routes, headway", "windows, profiles",
                                        "sharing rule, area", "geometry (optional)"], TEXT2)
    box(1, 5, 17, 21, "config", ["cablecar group", "SBBPt deterministic", "qsim 1 s, 1 thread",
                                 "100 % sample"], TEXT2)
    box(22, 17, 18, 26, "CablecarSupplyBuilder", ["validates everything,", "lists every problem",
                                                  "one transit route", "per direction,", "one cabin per departure"],
        VIOLET)
    box(44, 33, 19, 19, "SwissRailRaptor", ["routes passengers", "through the line", "like any other line"], VIOLET)
    box(44, 5, 19, 24, "SBB deterministic engine", ["runs every cabin", "exactly on schedule",
                                                     "cable car stop handler:", "queue, windows,", "service times"],
        CYAN, core=True)
    box(67, 33, 15, 19, "events", ["cablecarPassenger-", "Service", "cablecarStop-", "VisitClosed"], AMBER)
    box(85.5, 33, 13.5, 19, "analysis", ["stations CSV", "per-minute CSV", "passengers CSV", "Flesser LOS"],
        LOS_COLOURS["A"])
    box(67, 5, 32, 24, "geometry and trajectories", ["cablecar_geometry.geojson: stations, alignment,",
                                                     "towers in WGS84, from cablecar.xml",
                                                     "N.cablecar_trajectories.json: every cabin",
                                                     "run from the events, kepler.gl trip format"], MAGENTA)
    arrow(18, 41, 22, 34)
    arrow(18, 15, 22, 25)
    arrow(40, 34, 44, 41)
    arrow(40, 26, 44, 19)
    arrow(53.5, 33, 53.5, 29)
    arrow(63, 17, 67, 39)
    arrow(82, 42.5, 85.5, 42.5)
    arrow(74.5, 33, 74.5, 29)
    neon.save(fig, out / "architecture.png")


# ---------------------------------------------------------------------------------------------------------------
# Rules and scales (no run data)
# ---------------------------------------------------------------------------------------------------------------

@figure("sharing-rule")
def sharing_rule(run: Run, out: Path, capacity=6, party=2, alone_up_to=4, full_from=8):
    q = np.arange(0, 12)

    def limit(n):
        if n <= alone_up_to:
            return party
        if n >= full_from:
            return capacity
        return party + (capacity - party) * (n - alone_up_to) // (full_from - alone_up_to)

    lim = np.array([limit(n) for n in q])
    fig = neon.card(10, 4.6, "Sharing rule: how full does a cabin get?",
                    f"Fill limit L(q) of a {capacity}-seat cabin with partySize {party}, aloneUpToQueue {alone_up_to} "
                    f"and fullFromQueue {full_from}. While the queue is short a party keeps the cabin to\nitself; as "
                    f"the queue pressure q grows, people accept strangers. Off by default; the values are placeholders.",
                    "matsim-cablecar  ·  sharingRule in cablecar.xml, design section 5.7")
    ax = fig.add_axes([0.07, 0.14, 0.86, 0.6])
    neon.style_axes(ax)
    for (x0, x1, label) in ((-0.5, alone_up_to + 0.5, "party keeps the cabin"),
                            (alone_up_to + 0.5, full_from - 0.5, "sharing grows"),
                            (full_from - 0.5, q[-1] + 0.5, "fills up")):
        ax.text((x0 + x1) / 2, capacity + 0.75, label, color=MUTED, fontsize=8, ha="center")
        ax.axvline(x0, color=GRID, lw=0.8) if x0 > 0 else None
    ax.axhline(capacity, color=TEXT2, lw=0.8)
    ax.text(q[-1] + 0.6, capacity, f"capacity {capacity}", color=TEXT2, fontsize=7.5, va="center")
    neon.glow_line(ax, q, lim, CYAN, lw=1.8, glow=7, layers=7, drawstyle="steps-mid")
    ax.scatter(q, lim, s=26, color=CYAN, edgecolors=BG, linewidths=1.5, zorder=6)
    for n, txt in ((3, "3 waiting: 2 board,\n1 waits for the next cabin"), (6, "6 waiting: 4 board"),
                   (9, "9 waiting: the cabin fills")):
        ax.annotate(txt, xy=(n, limit(n)), xytext=(n + 0.25, limit(n) - 1.3), color=TEXT, fontsize=7.5,
                    arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6))
    ax.set_xlim(-0.5, q[-1] + 0.5)
    ax.set_ylim(0, capacity + 1.4)
    ax.set_xticks(q)
    ax.set_yticks(range(0, capacity + 1))
    ax.set_xlabel("queue pressure q (boarded this visit + seen waiting)", fontsize=8, color=MUTED)
    ax.set_ylabel("fill limit L(q)", fontsize=8)
    neon.save(fig, out / "sharing-rule.png")


@figure("los-scales")
def los_scales(run: Run, out: Path):
    fig = neon.card(10, 4.2, "Flesser level of service",
                    "Waiting time and waiting area per person, Flesser, Shalaby & Friedrich (2024), Table 3. The waiting "
                    "grades apply to trips under 60 min;\n20 min is the paper's benchmark. The required area is "
                    "0.30 m² per waiting person. On a bound the better grade applies.",
                    "matsim-cablecar  ·  FlesserLevelOfService.java")

    def ruler(ax, edges, grades, unit, xmax, marks):
        for k, grade in enumerate(grades):
            x0, x1 = edges[k], min(edges[k + 1], xmax)
            ax.barh(0, x1 - x0, left=x0, height=0.5, color=LOS_COLOURS[grade], edgecolor=BG, linewidth=2.5,
                    zorder=3)
            ax.text((x0 + x1) / 2, 0, grade, color=BG, fontsize=13, ha="center", va="center", zorder=4)
        ax.set_xticks([e for e in edges if e <= xmax])
        ax.set_xticklabels([f"{e:g}" for e in edges if e <= xmax], fontsize=7.5)
        ax.set_xlim(0, xmax)
        ax.set_ylim(-0.6, 0.75)
        ax.set_yticks([])
        neon.style_axes(ax, grid_axis=None)
        ax.spines["bottom"].set_visible(False)
        ax.set_xlabel(unit, fontsize=8, color=MUTED, labelpad=3)
        for x, label in marks:
            ax.plot([x, x], [-0.3, 0.42], color=WHITE, lw=1.2, zorder=5)
            ax.text(x, 0.47, label, color=TEXT, fontsize=7.5, ha="center", va="bottom")

    ax1 = fig.add_axes([0.07, 0.50, 0.86, 0.20])
    ruler(ax1, [0, 5, 10, 15, 20, 30, 40], LOS_GRADES, "wait (min)", 40, [(20, "benchmark 20 min")])
    ax1.text(40, -0.42, "F: 30 min and more", color=MUTED, fontsize=7, ha="right", va="top")
    ax2 = fig.add_axes([0.07, 0.15, 0.86, 0.20])
    edges = [0, 0.20, 0.30, 0.70, 0.90, 1.20, 1.60]
    ruler(ax2, edges, ["F", "E", "D", "C", "B", "A"], "area per waiting person (m²)", 1.6,
          [(0.30, "required 0.30 m²")])
    ax2.text(1.6, -0.42, "A: 1.20 m² and more", color=MUTED, fontsize=7, ha="right", va="top")
    neon.save(fig, out / "los-scales.png")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", type=Path, default=REPO / "output" / "siouxfalls-example")
    parser.add_argument("--iteration", type=int, help="default: the last iteration of the run with analysis files")
    parser.add_argument("--cache", type=Path, help="directory for the caches (events, activity coordinates); default: "
                        "the run directory")
    parser.add_argument("--scenario", type=Path, default=SCENARIO, help="the inputs of the base scenario")
    parser.add_argument("--spec", type=Path, help="the cablecar.xml of the run (default: its output_cablecar.xml, else "
                        "<run>/cablecar.xml, else scenarios/cablecar/cablecar.xml)")
    parser.add_argument("--out", type=Path, default=REPO / "docs" / "img")
    parser.add_argument("--only", action="append", choices=sorted(FIGURES))
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # the log lines name ids from the spec; a console must not stop on them
    neon.setup()
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        located = runio.locate_run(args.run)
        iteration = runio.choose_iteration([located], args.iteration)
        print(f"run: {located.path} (id {located.label}), iteration {iteration}"
              + ("" if args.iteration is not None else " (the last with analysis files)"))
        if args.cache:
            args.cache.mkdir(parents=True, exist_ok=True)
        run = Run(located, iteration, args.scenario, choose_spec(located, CABLECAR, args.spec), args.cache)
        for name in args.only or FIGURES:
            print("drawing", name)
            FIGURES[name](run, args.out)
    except (lineinfo.SpecError, runio.RunError) as e:
        raise SystemExit(f"error: {e}") from None


if __name__ == "__main__":
    main()
