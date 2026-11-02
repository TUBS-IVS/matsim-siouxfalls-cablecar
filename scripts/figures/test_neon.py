"""Tests for the LOS helpers that make_figures.py and samples.py share through neon.py.

The reference below is the los_bar that make_figures.py had before the helper moved to neon.py: the shared helper has to
draw exactly what it drew.
"""

import math

import neon  # selects the Agg backend before pyplot is imported
import matplotlib.pyplot as plt
from neon import BG, LOS_COLOURS, LOS_GRADES


def reference_los_bar(ax, y, shares, height, label_min=0.06):
    left = 0.0
    for grade in LOS_GRADES:
        w = shares.get(grade, 0.0)
        if w <= 0:
            continue
        ax.barh(y, w, left=left, height=height, color=LOS_COLOURS[grade], edgecolor=BG, linewidth=1.5, zorder=3)
        if w >= label_min:
            ax.text(left + 0.012, y, f"{grade}  {w * 100:.0f} %", color=BG, fontsize=7.5, va="center", ha="left",
                    zorder=4)
        left += w


def artists(ax):
    bars = [(p.get_x(), p.get_y(), p.get_width(), p.get_height(), p.get_facecolor(), p.get_edgecolor(),
             p.get_linewidth(), p.get_zorder()) for p in ax.patches]
    texts = [(t.get_text(), t.get_position(), t.get_color(), t.get_fontsize(), t.get_va(), t.get_ha(), t.get_zorder())
             for t in ax.texts]
    return bars, texts


def drawn(draw, shares, **kwargs):
    fig, ax = plt.subplots()
    draw(ax, 1.0, shares, 0.22, **kwargs)
    result = artists(ax)
    plt.close(fig)
    return result


SHARES = {"A": 0.62, "B": 0.25, "C": 0.04, "F": 0.09}


def test_the_wait_bounds_and_labels_follow_the_settings_of_a_run():
    import runio
    settings = runio.AnalysisSettings(wait_bounds_min=(4, 8, 12.5, 16, 24))
    assert neon.wait_bounds_min(settings) == [0, 4, 8, 12.5, 16, 24]
    assert neon.wait_bound_labels(settings) == ["< 4 min", "< 8", "< 12.5", "< 16", "< 24", "≥ 24"]
    assert neon.wait_bounds_min(runio.AnalysisSettings()) == neon.WAIT_BOUNDS_MIN
    assert neon.wait_bound_labels(runio.AnalysisSettings()) == neon.WAIT_BOUND_LABELS
    assert neon.area_bounds_m2(runio.AnalysisSettings()) == neon.AREA_BOUNDS_M2


def test_the_wait_bound_labels_are_the_ones_the_legends_always_had():
    assert neon.WAIT_BOUND_LABELS == ["< 5 min", "< 10", "< 15", "< 20", "< 30", "≥ 30"]
    assert len(neon.WAIT_BOUND_LABELS) == len(LOS_GRADES)


def test_the_shared_los_bar_draws_what_make_figures_drew():
    assert drawn(neon.los_bar, SHARES) == drawn(reference_los_bar, SHARES)
    assert drawn(neon.los_bar, SHARES, label_min=0.5) == drawn(reference_los_bar, SHARES, label_min=0.5)
    bars, texts = drawn(neon.los_bar, SHARES)
    assert [t[0] for t in texts] == ["A  62 %", "B  25 %", "F  9 %"]  # whole percent, C is too narrow for a label
    assert len(bars) == 4


def test_the_shares_of_the_bar_are_stacked_from_the_left():
    bars, _ = drawn(neon.los_bar, {"A": 0.5, "B": 0.25})
    assert [(x, w) for x, _, w, *_ in bars] == [(0.0, 0.5), (0.5, 0.25)]


def test_a_share_of_zero_or_a_missing_share_draws_nothing_not_a_broken_bar():
    bars, texts = drawn(neon.los_bar, {"A": 0.0, "B": math.nan, "C": 0.5})
    assert [(x, w) for x, _, w, *_ in bars] == [(0.0, 0.5)]  # C starts at the left: B took no room
    assert [t[0] for t in texts] == ["C  50 %"]
    assert drawn(neon.los_bar, {}) == ([], [])


def test_the_label_can_show_decimals():
    _, texts = drawn(neon.los_bar, {"A": 0.998, "F": 0.002}, decimals=1)
    assert [t[0] for t in texts] == ["A  99.8 %"]  # F is too narrow for a label
