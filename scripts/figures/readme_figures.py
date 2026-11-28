"""Draw the README map from scenario inputs and the comparison from archived MATSim runs."""

import argparse
from html import escape
from io import StringIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
import numpy as np

import lineinfo
import pttimes
import runio
import v2runs


ROOT = Path(__file__).resolve().parents[2]
SCENARIO = ROOT / "scenarios/siouxfalls-2026/scenarios/siouxfalls-2026"
SPEC = ROOT / "scenarios/cablecar/cablecar.xml"
INK, MUTED, PAPER = "#122436", "#4c6274", "#f5f8fa"
CABLE = "#087e96"
BUS = {"2": "#ad4265", "3": "#4e52ab", "5": "#a45a19"}
CONNECTIONS = {"N": "2", "M": "3", "S": "5"}


def draw_map(scenario: Path, spec_path: Path):
    _, ends = runio.network(scenario / "network.xml.gz")
    schedule_path = scenario / "transitSchedule.xml.gz"
    routes = runio.bus_line_routes(schedule_path, ends)
    schedule = pttimes.Schedule.load(schedule_path)
    spec = runio.cablecar_spec(spec_path)
    line = lineinfo.Line(spec)
    points = {s: (spec["stations"][s]["x"], spec["stations"][s]["y"]) for s in line.stations}

    if line.id != "L1" or points.keys() != CONNECTIONS.keys():
        raise ValueError("Expected L1 with stations S, M and N")
    layers = {name: [path for route, path in routes if route == name] for name in BUS}
    if any(not paths for paths in layers.values()):
        raise ValueError("The schedule must include routes for bus lines 2, 3 and 5")
    table_rows = []
    for station, point in reversed(list(points.items())):
        bus = CONNECTIONS[station]
        nearby = [s for s in schedule.stops_near(point, radius=25) if bus in schedule.lines_at[s]]
        if not nearby:
            raise ValueError(f"No stop for bus {bus} within 25 m of L1 station {station}")
        stops = ", ".join(f"{s} ({np.hypot(*(np.array(point) - schedule.stops[s])):.0f} m)" for s in nearby)
        table_rows.append((spec["stations"][station]["name"], bus, stops))

    bounds = np.concatenate([path for paths in layers.values() for path in paths] + [list(points.values())])
    west, south = bounds.min(axis=0) - (650, 520)
    east, north = bounds.max(axis=0) + (520, 520)
    width, height = 8.2, 5.8
    extra = max(0, (north - south) * (width - 0.42) / (height - 1.15) - (east - west))
    west -= extra * 0.4
    east += extra * 0.6
    fig = plt.figure(figsize=(width, height), facecolor=PAPER)
    ax = fig.add_axes([0.21 / width, 0.44 / height, 1 - 0.42 / width, 1 - 1.15 / height])
    ax.set(xlim=(west, east), ylim=(south, north), aspect="equal")
    ax.set_axis_off()
    # Keep endpoint pairs intact; discard the duplicate reverse direction of two-way links.
    segments = np.array(list(ends.values())).reshape(-1, 2, 2)
    forward = (segments[:, 0, 0] < segments[:, 1, 0]) | (
        (segments[:, 0, 0] == segments[:, 1, 0]) & (segments[:, 0, 1] <= segments[:, 1, 1])
    )
    segments[~forward] = segments[~forward, ::-1]
    roads = np.unique(segments, axis=0)
    in_view = (
        (roads[:, :, 0].max(axis=1) >= west) & (roads[:, :, 0].min(axis=1) <= east)
        & (roads[:, :, 1].max(axis=1) >= south) & (roads[:, :, 1].min(axis=1) <= north)
    )
    ax.add_collection(LineCollection(roads[in_view], colors="#c4d2dc", linewidths=0.38, zorder=1))
    for name, paths in layers.items():
        ax.add_collection(LineCollection(paths, colors=BUS[name], linewidths=1.9, capstyle="round",
                                         zorder=2, gid=f"bus-{name}"))
    xs, ys = zip(*points.values())
    ax.plot(xs, ys, color=PAPER, linewidth=6, zorder=3)
    ax.plot(xs, ys, color=CABLE, linewidth=3.5, zorder=4)
    ax.scatter(xs, ys, s=57, facecolor=PAPER, edgecolor=CABLE, linewidth=2.3, zorder=5)
    for station, point in points.items():
        ax.annotate(f"{spec['stations'][station]['name']}  /  BUS {CONNECTIONS[station]}", point, xytext=(-10, 0), textcoords="offset points",
                    ha="right", va="center", fontsize=8, fontweight="bold", color=INK, zorder=6,
                    bbox=dict(facecolor=PAPER, edgecolor="none", pad=2))
    ax.annotate("N", (0.965, 0.94), xytext=(0.965, 0.89), xycoords="axes fraction",
                ha="center", va="top", color=INK, fontsize=9, arrowprops=dict(arrowstyle="->", color=INK))
    bar_x, bar_y = east - 1230, south + 175
    ax.plot([bar_x, bar_x + 1000], [bar_y, bar_y], color=INK, linewidth=1.4, solid_capstyle="butt")
    ax.text(bar_x + 500, bar_y + 85, "1 km", ha="center", fontsize=8.5, color=INK)

    fig.text(0.025, 0.947, "Sioux Falls  /  L1 and its bus connections", fontsize=18, weight="bold", color=INK)
    fig.text(0.025, 0.906, f"{line.length / 1000:.1f} km  ·  {len(points)} stations  ·  MATSim schedule  ·  © OpenStreetMap contributors",
             fontsize=10, color=MUTED)
    handles = [Line2D([], [], color=c, lw=3, label=label)
               for label, c in [("Cable car L1", CABLE), *((f"Bus {n}", c) for n, c in BUS.items()),
                                ("Modelled roads", "#a9bac7")]]
    fig.legend(handles=handles, loc="lower center", ncols=len(handles), frameon=False, labelcolor=INK, fontsize=8.8)
    return fig, table_rows


def write_viewer(fig, table_rows, path: Path):
    svg = StringIO()
    with matplotlib.rc_context({"svg.fonttype": "none", "svg.hashsalt": "siouxfalls-l1"}):
        fig.savefig(svg, format="svg", metadata={"Date": None})
    graphic = svg.getvalue()[svg.getvalue().index("<svg"):].replace(
        "<svg ", '<svg role="img" aria-label="L1 and bus lines in the Sioux Falls MATSim network" ', 1
    )
    controls = "\n".join(
        f'<label><input type="checkbox" checked value="{bus}"> Bus {bus}</label>' for bus in BUS
    )
    rows = "\n".join("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in table_rows)
    template = Path(__file__).with_name("readme-viewer.html").read_text(encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(template.replace("<!-- controls -->", controls).replace("<!-- map -->", graphic)
                    .replace("<!-- stops -->", rows), encoding="utf-8")


def draw_comparison(comparison):
    base = comparison.base
    l1 = comparison.variants[0].data
    if (base.seed, base.sample, base.run.param("plans", "inputPlansFile")) != (
        l1.seed, l1.sample, l1.run.param("plans", "inputPlansFile")
    ) or not base.cost_parameters or base.cost_parameters != l1.cost_parameters:
        raise ValueError("Comparison requires the same seed, sample, input plans path and cost parameters")
    if set(l1.cablecar.stats["line"]) != {"L1"}:
        raise ValueError("Expected a variant with just cable car line L1")
    modes = sorted(set(base.modes) | set(l1.modes), key=lambda name: -base.modes.get(name, 0))
    before = [base.modes.get(mode, 0.0) for mode in modes]
    after = [l1.modes.get(mode, 0.0) for mode in modes]
    delta = 100 * (np.array(after) - before)
    extent = max(0.1, max(abs(delta))) * 1.38
    stats = l1.cablecar.stats.iloc[0]

    fig = plt.figure(figsize=(9.6, 4.2), facecolor=PAPER)
    fig.text(0.045, 0.88, "Mode share with and without L1", color=INK, fontsize=20, weight="bold")
    fig.text(0.045, 0.80,
             f"Historical v2 study  ·  Without L1 → with L1  ·  Iteration {comparison.iteration}  ·  {base.sample:.0%} demand  ·  Seed {base.seed}",
             color=MUTED, fontsize=10)
    ax = fig.add_axes([0.29, 0.20, 0.47, 0.49], facecolor=PAPER)
    y = np.arange(len(modes))
    ax.barh(y, delta, color=[CABLE if n >= 0 else "#9d4c67" for n in delta], height=0.35, zorder=3)
    ax.axvline(0, color="#7e91a0", lw=0.8, zorder=2)
    ax.set(xlim=(-extent, extent), ylim=(len(modes) - 0.45, -0.6))
    ax.set_yticks([])
    ax.xaxis.set_major_locator(MultipleLocator(0.2))
    ax.tick_params(axis="x", labelcolor=MUTED, color="#aabac7", labelsize=8, length=2, pad=5)
    ax.grid(axis="x", color="#dce5ec", linewidth=0.7)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Change in percentage points", fontsize=9, color=MUTED, labelpad=8)
    for i, (mode, a, b, diff) in enumerate(zip(modes, before, after, delta)):
        name = {"car": "Car", "pt": "Public transport", "walk": "Walk"}.get(mode, mode)
        ax.text(-0.52, i - 0.10, name, transform=ax.get_yaxis_transform(), color=INK, weight="bold",
                fontsize=10, va="center")
        ax.text(-0.52, i + 0.17, f"{a:.2%} → {b:.2%}", transform=ax.get_yaxis_transform(), color=MUTED,
                fontsize=9, va="center")
        ax.annotate(f"{diff:+.2f}", (diff, i), xytext=(6 if diff >= 0 else -6, 0),
                    textcoords="offset points", ha="left" if diff >= 0 else "right", va="center",
                    fontsize=9, weight="bold", color=INK)
    fig.text(0.79, 0.62, f"{stats['rides']:,.0f}", color=INK, fontsize=21, weight="bold")
    fig.text(0.79, 0.56, "L1 rides per day", color=MUTED, fontsize=9)
    fig.text(0.79, 0.40, f"{stats['transferShare']:.1%}", color=INK, fontsize=21, weight="bold")
    fig.text(0.79, 0.34, "of L1 rides connect\nto another PT line", color=MUTED, fontsize=9, va="top")
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=SCENARIO)
    parser.add_argument("--spec", type=Path, default=SPEC)
    parser.add_argument("--viewer", type=Path, help="write a standalone offline HTML map")
    parser.add_argument("--out", type=Path, help="write the README PNGs to this directory")
    parser.add_argument("--base", type=Path, help="reference run without L1")
    parser.add_argument("--l1", type=Path, help="run with L1")
    parser.add_argument("--iteration", type=int, default=500)
    args = parser.parse_args()
    if not (args.out or args.viewer):
        parser.error("specify --out, --viewer or both")
    if (args.base or args.l1) and not (args.base and args.l1 and args.out):
        parser.error("--base and --l1 must be used together with --out")
    try:
        fig, rows = draw_map(args.scenario, args.spec)
        if args.viewer:
            write_viewer(fig, rows, args.viewer)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            fig.savefig(args.out / "readme-l1-map.png", dpi=160)
        plt.close(fig)
        if args.base:
            fig = draw_comparison(v2runs.compare(args.base, [args.l1], args.iteration))
            fig.savefig(args.out / "readme-l1-comparison.png", dpi=160)
            plt.close(fig)
    except (OSError, ValueError, runio.RunError) as e:
        parser.exit(1, f"error: {e}\n")


if __name__ == "__main__":
    main()
