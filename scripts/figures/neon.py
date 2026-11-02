"""Dark neon style shared by all matsim-cablecar figures.

Every figure is a rounded black card on a transparent page, so it reads as a card in GitHub's light and dark themes.
Colours: two direction hues (cyan for the first route of the line, magenta for the second) and an ordinal
level-of-service ramp A to F.
The LOS ramp was checked with the dataviz palette validator against the card colour: adjacent pairs have a CVD
distance of at least 8.8 and a normal-vision distance of at least 15.1. Its lightness lies above the usual dark-mode
band on purpose (neon); every LOS mark therefore carries its letter as well.
"""

from __future__ import annotations

import colorsys

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, to_rgb  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

# Surfaces and text
BG = "#07080D"
PANEL = "#0C0F18"
GRID = "#1A1F2C"
AXIS = "#2A3142"
TEXT = "#ECF0F8"
TEXT2 = "#AAB3C5"
MUTED = "#6C7589"

# Identity
CYAN = "#00E5FF"  # first route of the line
MAGENTA = "#FF2BD6"  # second route of the line
AMBER = "#FFB020"  # alighting
VIOLET = "#9B7BFF"
WHITE = "#FFFFFF"

LIME, ORANGE, SKY = "#C0EE22", "#F16C07", "#5FD4FF"
ROUTE_PALETTE = (CYAN, MAGENTA, LIME, ORANGE, SKY, VIOLET)
COLOUR_NAMES = {CYAN: "cyan", MAGENTA: "magenta", LIME: "lime", ORANGE: "orange", SKY: "sky blue", VIOLET: "violet"}


def route_colours(routes) -> dict:
    """The colour of every route id, in file order: the first route cyan, the second magenta, then lime, orange, sky blue
    and violet. Beyond six routes the palette starts again (two routes then share a colour)."""
    return {route: ROUTE_PALETTE[k % len(ROUTE_PALETTE)] for k, route in enumerate(routes)}


LOS_COLOURS = {
    "A": "#37FFD3",
    "B": "#C0EE22",
    "C": "#E7B401",
    "D": "#F16C07",
    "E": "#F41961",
    "F": "#DB05C1",
}
LOS_GRADES = list(LOS_COLOURS)

def wait_bounds_min(settings) -> list:
    """The waits in minutes at which the grades A to F begin, from 0: the wait bounds of a run's analysis settings
    (runio.AnalysisSettings, from cablecar.evaluation.waitBoundsMinutes; by default those of Flesser, Shalaby & Friedrich
    (2024), Table 3)."""
    return [0, *settings.wait_bounds_min]


def area_bounds_m2(settings) -> list:
    """The m² per waiting person down to which the area grades A to F reach, ending at 0 (areaBoundsSquareMeters)."""
    return [*settings.area_bounds_m2, 0.0]


def wait_bound_labels(settings) -> list:
    """The wait classes A to F as the legends write them: "< 5 min", "< 10", ..., "≥ 30" with the default settings."""
    bounds = wait_bounds_min(settings)
    return [f"< {bounds[1]} min"] + [f"< {bound}" for bound in bounds[2:]] + [f"≥ {bounds[-1]}"]


def _default_settings():
    import runio  # the defaults live with the reader of the output config
    return runio.AnalysisSettings()


# the bounds of the default analysis settings, for a figure without a run
WAIT_BOUNDS_MIN = wait_bounds_min(_default_settings())
AREA_BOUNDS_M2 = area_bounds_m2(_default_settings())
WAIT_BOUND_LABELS = wait_bound_labels(_default_settings())

# Sequential heat for magnitudes (waits): surface -> violet -> magenta -> amber -> pale yellow
HEAT = LinearSegmentedColormap.from_list(
    "neon_heat", ["#141A2E", "#3B1C7A", "#8E1FC7", "#FF2BD6", "#FF7A3D", "#FFD23F", "#FFF6C8"])

DPI = 200


def _pick_font() -> str:
    names = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Bahnschrift", "DIN Alternate", "Barlow", "Segoe UI", "DejaVu Sans"):
        if name in names:
            return name
    return "DejaVu Sans"


FONT = _pick_font()


def setup() -> None:
    """Global matplotlib defaults for the neon cards."""
    mpl.rcParams.update({
        "font.family": [FONT, "Segoe UI Symbol", "DejaVu Sans"],
        "font.size": 9,
        "text.color": TEXT,
        "axes.facecolor": "none",
        "axes.edgecolor": AXIS,
        "axes.labelcolor": TEXT2,
        "axes.linewidth": 0.6,
        "axes.titlecolor": TEXT,
        "axes.grid": False,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": TEXT2,
        "ytick.labelcolor": TEXT2,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "xtick.major.pad": 5,
        "ytick.major.pad": 5,
        "legend.frameon": False,
        "legend.labelcolor": TEXT2,
        "savefig.dpi": DPI,
        "figure.dpi": DPI,
        "svg.fonttype": "path",
        "path.simplify": True,
    })


def card(width: float, height: float, title: str | None = None, subtitle: str | None = None,
         footer: str | None = None):
    """A transparent figure with a rounded black card, a left-aligned title block and a footer line."""
    fig = plt.figure(figsize=(width, height), facecolor="none")
    fig.patch.set_alpha(0)
    pad = 0.006
    fig.add_artist(FancyBboxPatch(
        (pad, pad * width / height), 1 - 2 * pad, 1 - 2 * pad * width / height,
        boxstyle="round,pad=0,rounding_size=0.018", transform=fig.transFigure,
        facecolor=BG, edgecolor=GRID, linewidth=1.0, zorder=-10))
    left = 0.045 * 8 / width
    if title:
        fig.text(left, 1 - 0.30 / height, title, fontsize=15, color=TEXT, va="top", ha="left")
    if subtitle:
        fig.text(left, 1 - 0.62 / height, subtitle, fontsize=9, color=TEXT2, va="top", ha="left")
    if footer:
        fig.text(left, 0.16 / height, footer, fontsize=6.8, color=MUTED, va="bottom", ha="left")
    return fig


def style_axes(ax, grid_axis: str | None = "y") -> None:
    """Hairline grid, no box, muted ticks."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(0.8)
    if grid_axis:
        ax.grid(True, axis=grid_axis, color=GRID, linewidth=0.6, linestyle="-")
        ax.set_axisbelow(True)


def lighten(colour: str, amount: float) -> tuple[float, float, float]:
    """Blend a colour towards white (amount 0 = unchanged, 1 = white)."""
    r, g, b = to_rgb(colour)
    return (r + (1 - r) * amount, g + (1 - g) * amount, b + (1 - b) * amount)


def dim(colour: str, factor: float) -> tuple[float, float, float]:
    """Darken a colour in HLS lightness."""
    h, l, s = colorsys.rgb_to_hls(*to_rgb(colour))
    return colorsys.hls_to_rgb(h, l * factor, s)


def glow_line(ax, x, y, colour: str, lw: float = 1.6, glow: float = 7.0, layers: int = 8, alpha: float = 0.05,
              core: bool = True, zorder: float = 3, **kwargs):
    """A neon tube: wide transparent halos, the coloured line and a pale core."""
    for i in range(layers, 0, -1):
        ax.plot(x, y, color=colour, lw=lw + glow * i / layers, alpha=alpha, solid_capstyle="round",
                solid_joinstyle="round", zorder=zorder, **kwargs)
    line, = ax.plot(x, y, color=colour, lw=lw, solid_capstyle="round", solid_joinstyle="round",
                    zorder=zorder + 0.1, **kwargs)
    if core:
        ax.plot(x, y, color=lighten(colour, 0.65), lw=max(lw * 0.35, 0.4), solid_capstyle="round",
                solid_joinstyle="round", zorder=zorder + 0.2, **kwargs)
    return line


def glow_dot(ax, x, y, colour: str, size: float = 30, glow: float = 6.0, layers: int = 6, alpha: float = 0.08,
             zorder: float = 5, ring: bool = True):
    """A glowing marker with a ring in the card colour."""
    for i in range(layers, 0, -1):
        ax.scatter(x, y, s=size * (1 + glow * i / layers), color=colour, alpha=alpha, linewidths=0,
                   zorder=zorder)
    ax.scatter(x, y, s=size, color=colour, edgecolors=BG if ring else "none", linewidths=1.2 if ring else 0,
               zorder=zorder + 0.1)
    ax.scatter(x, y, s=size * 0.25, color=lighten(colour, 0.7), linewidths=0, zorder=zorder + 0.2)


def los_text_colour(grade: str) -> str:
    """Label colour inside a LOS fill: near-black on every grade (all fills are light)."""
    return BG


def los_bar(ax, y, shares, height, label_min=0.06, decimals=0):
    """One stacked horizontal bar of LOS shares ({grade: share of 1}, grade A at the left). Every part of at least
    label_min carries its grade and its share in %, with the given number of decimals. A share of zero or a missing
    one (NaN) takes no room."""
    left = 0.0
    for grade in LOS_GRADES:
        share = shares.get(grade, 0.0)
        if not share > 0:
            continue
        ax.barh(y, share, left=left, height=height, color=LOS_COLOURS[grade], edgecolor=BG, linewidth=1.5, zorder=3)
        if share >= label_min:
            ax.text(left + 0.012, y, f"{grade}  {share * 100:.{decimals}f} %", color=los_text_colour(grade),
                    fontsize=7.5, va="center", ha="left", zorder=4)
        left += share


def bloom(rgba: np.ndarray, sigma: float = 4.0, strength: float = 0.85, threshold: float = 0.28) -> np.ndarray:
    """Neon bloom: blur the saturated pixels and screen them back onto the image. Grey text does not glow."""
    from scipy.ndimage import gaussian_filter
    img = rgba.astype(np.float32) / 255
    rgb, alpha = img[..., :3], img[..., 3:4]
    chroma = rgb.max(axis=-1) - rgb.min(axis=-1)
    weight = np.clip((chroma - threshold) / (1 - threshold), 0, 1)[..., None] * alpha
    src = rgb * weight
    glow = (gaussian_filter(src, sigma=(sigma, sigma, 0))
            + 0.45 * gaussian_filter(src, sigma=(sigma * 3.5, sigma * 3.5, 0)))
    out = 1 - (1 - rgb) * (1 - np.clip(glow * strength, 0, 1))
    img[..., :3] = np.where(alpha > 0, out, rgb)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def save(fig, path, glow: bool = True) -> None:
    """Render, add the bloom and write an optimised PNG."""
    from PIL import Image
    fig.set_dpi(DPI)
    fig.canvas.draw()
    rgba = np.asarray(fig.canvas.buffer_rgba()).copy()
    plt.close(fig)
    if glow:
        rgba = bloom(rgba)
    Image.fromarray(rgba).save(path, optimize=True)
