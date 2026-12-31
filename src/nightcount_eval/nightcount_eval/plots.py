"""
Draw the suite's two tradeoff curves from score_suite's sweeps (docs/05-reconcile.md 1.5).

    ros2 run nightcount_eval plot_suite results/phase5/suite

Writes sweep_tolerance.png and sweep_confidence.png beside the sweep files: precision and
recall, pooled over the nights, against the dedup tolerance and against a confidence threshold
below which findings are dropped. Static images for the documents; the numbers are in the
JSON files beside them. Colors: the first two slots of the reference categorical palette
(blue, orange), each line labelled at its end as well as in the legend.
"""
import argparse
import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

SERIES = {'precision': '#257de0', 'recall': '#f47230'}
TEXT, SECONDARY, GRID, SURFACE = '#191919', '#666666', '#e6e6e6', '#ffffff'


def curve(sweep, path, xlabel, title, frozen=None, frozen_label=None):
    items = sorted((float(k), v) for k, v in sweep.items())
    xs = [x for x, _ in items]
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ends = {}
    for metric, color in SERIES.items():
        points = [(x, v['overall'][metric]) for x, v in items
                  if v['overall'][metric] is not None]
        ax.plot(*zip(*points), color=color, linewidth=1.0, marker='o', markersize=4.5,
                markeredgecolor=SURFACE, markeredgewidth=0.8, label=metric, zorder=3)
        ends[metric] = points[-1]
    (low, (xl, yl)), (high, (xh, yh)) = sorted(ends.items(), key=lambda e: e[1][1])
    apart = 6 if yh - yl < 0.06 else 0   # end labels closer than this would overlap
    for metric, (x, y), dy in ((low, (xl, yl), -apart), (high, (xh, yh), apart)):
        ax.annotate(metric, (x, y), xytext=(6, dy), textcoords='offset points', va='center',
                    color=TEXT, fontsize=9)
    if frozen is not None:
        ax.axvline(frozen, color=SECONDARY, linewidth=0.8, linestyle=(0, (3, 3)), zorder=1)
        ax.annotate(frozen_label, (frozen, 0.04), xytext=(4, 0), textcoords='offset points',
                    color=SECONDARY, fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_xlim(min(xs) - 0.02 * (max(xs) - min(xs)), max(xs) * 1.12)
    ax.set_xlabel(xlabel, color=TEXT, fontsize=9)
    ax.set_title(title, color=TEXT, fontsize=10, loc='left')
    ax.grid(axis='y', color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    for side in ('left', 'bottom'):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=SECONDARY, labelsize=8)
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT, loc='lower left')
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument('suite', help="score_suite's output folder")
    args = parser.parse_args(argv)
    with open(os.path.join(args.suite, 'summary.json')) as f:
        summary = json.load(f)
    nights = summary['nights']
    for name, xlabel, title, frozen, label in (
            ('tolerance', 'dedup tolerance [m]',
             f'Discrepancies found against dedup tolerance ({nights} nights pooled)',
             summary['tolerance_m'], f"frozen {summary['tolerance_m']} m"),
            ('confidence', 'confidence threshold (findings below it dropped)',
             f'Discrepancies found against confidence threshold ({nights} nights pooled)',
             None, None)):
        with open(os.path.join(args.suite, f'sweep_{name}.json')) as f:
            sweep = json.load(f)
        path = os.path.join(args.suite, f'sweep_{name}.png')
        curve(sweep, path, xlabel, title, frozen, label)
        print(f'written {path}')
    return 0
