"""
Draw where a night's findings are: every location of the warehouse, by its status.

A schematic, not a floor plan: each rack is a band of bays (columns) by levels (rows, level 1 at
the bottom), and the bands are stacked in the order the racks stand along the y axis, with
their aisles between them. A location is a match (plain), a discrepancy (tinted, with what kind
written in it) or not surveyed (hatched). Text carries the meaning; colour only repeats it.
"""
import io

import matplotlib
matplotlib.use('Agg')
from matplotlib.patches import FancyArrowPatch, Patch, Rectangle  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

TEXT, SECONDARY, SURFACE = '#191919', '#666666', '#ffffff'
MATCH, ALERT_FILL, ALERT_EDGE, UNKNOWN = '#efefef', '#fbd6d6', '#ec4647', '#9c9c9c'
SHORT = {'missing': 'missing', 'extra': 'not in ERP', 'wrong_sku': 'wrong SKU',
         'misplaced': 'moved out'}
CELL_W, CELL_H, GAP = 1.0, 0.5, 0.45
X_IN, Y_IN = 1.55, 0.8   # inches per unit along x and y


def parse(address):
    rack, rest = address[0], address[1:]
    bay, level = rest.split('-')
    return rack, int(bay), int(level)


def draw(status, rows, aisles=(('A', 'B'), ('C', 'D'), ('E', 'F'))):
    """Return the map as PNG bytes; status: address -> status, rows: the report's findings."""
    places = [parse(a) for a in status]
    bays, levels = max(p[1] for p in places), max(p[2] for p in places)
    racks = [r for pair in aisles for r in pair]
    labels = {}
    for r in rows:
        labels.setdefault(r['address'], []).append(SHORT[r['kind']])
        if r.get('target'):
            labels.setdefault(r['target'], []).append('moved in')
    low = {a for r in rows if r['low_confidence'] for a in (r['address'], r.get('target')) if a}
    origin, y = {}, 0.0
    for i, (south, north) in enumerate(aisles):
        origin[south] = y
        origin[north] = y + levels * CELL_H + GAP
        y = origin[north] + levels * CELL_H + 1.4 * GAP   # the racks' backs
    top = origin[racks[-1]] + levels * CELL_H
    width, height = bays * CELL_W + 0.95, top + 0.45
    fig, ax = plt.subplots(figsize=(X_IN * width, Y_IN * height + 0.5), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    centre = {}
    for address, state in status.items():
        rack, bay, level = parse(address)
        x0, y0 = (bay - 1) * CELL_W, origin[rack] + (level - 1) * CELL_H
        centre[address] = (x0 + CELL_W / 2, y0 + CELL_H / 2)
        style = {'match': dict(facecolor=MATCH, edgecolor=SURFACE),
                 'discrepancy': dict(facecolor=ALERT_FILL, edgecolor=ALERT_EDGE),
                 'not_surveyed': dict(facecolor=SURFACE, edgecolor=UNKNOWN, hatch='////')}[state]
        ax.add_patch(Rectangle((x0 + 0.02, y0 + 0.02), CELL_W - 0.04, CELL_H - 0.04,
                               linewidth=1.6 if state != 'match' else 1.0,
                               linestyle='--' if address in low else '-', **style))
        ax.text(x0 + 0.07, y0 + CELL_H - 0.06, address, fontsize=6, color=SECONDARY,
                va='top', ha='left')
        note = ', '.join(labels.get(address, [])) or ('not surveyed' if state == 'not_surveyed'
                                                      else '')
        if note:
            ax.text(x0 + CELL_W / 2, y0 + 0.07, note, fontsize=6.5, color=TEXT, ha='center',
                    va='bottom', bbox=dict(boxstyle='square,pad=0.1', facecolor=SURFACE,
                                           edgecolor='none', alpha=0.85)
                    if state == 'not_surveyed' else None)
    for r in rows:
        if r.get('target'):
            ax.add_patch(FancyArrowPatch(centre[r['address']], centre[r['target']],
                                         arrowstyle='-|>', mutation_scale=9, color=TEXT,
                                         linewidth=0.9, alpha=0.7,
                                         connectionstyle='arc3,rad=0.15', zorder=4))
    for rack in racks:
        ax.text(-0.12, origin[rack] + levels * CELL_H / 2, f'rack {rack}', ha='right',
                va='center', fontsize=8, color=TEXT)
    for i, (south, north) in enumerate(aisles):
        ax.text(bays * CELL_W / 2, origin[south] + levels * CELL_H + GAP / 2, f'aisle {i + 1}',
                ha='center', va='center', fontsize=7, color=SECONDARY, style='italic')
    for bay in range(1, bays + 1):
        ax.text((bay - 0.5) * CELL_W, top + 0.08, f'bay {bay}', ha='center', fontsize=7,
                color=SECONDARY)
    ax.legend(handles=[Patch(facecolor=MATCH, edgecolor=SECONDARY, label='match'),
                       Patch(facecolor=ALERT_FILL, edgecolor=ALERT_EDGE, label='discrepancy'),
                       Patch(facecolor=SURFACE, edgecolor=UNKNOWN, hatch='////',
                             label='not surveyed'),
                       Patch(facecolor=SURFACE, edgecolor=TEXT, linestyle='--',
                             label='low confidence')],
              loc='upper center', bbox_to_anchor=(0.5, -0.01), ncol=4, frameon=False,
              fontsize=7, labelcolor=TEXT)
    ax.set_xlim(-0.9, bays * CELL_W + 0.05)
    ax.set_ylim(-0.1, top + 0.35)
    ax.axis('off')
    fig.tight_layout()
    out = io.BytesIO()
    fig.savefig(out, format='png', facecolor=SURFACE)
    plt.close(fig)
    return out.getvalue()
