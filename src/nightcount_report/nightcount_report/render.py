"""
Write a night's report as one self-contained HTML file (the map and photos are embedded).

Read top to bottom by a warehouse manager: what was covered, what differs from the ERP and the
photo behind each difference, where the differences are, and what could not be checked. Prints
to PDF from any browser (the print stylesheet keeps rows and sections whole).
"""
import base64
from datetime import datetime
from html import escape
import os


IN_TILE = {'missing': 'missing', 'extra': 'not in the ERP', 'wrong_sku': 'wrong SKU',
           'misplaced': 'misplaced'}
CSS = """
body{font:14px/1.45 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;color:#191919;
  max-width:1060px;margin:32px auto;padding:0 24px;background:#fff}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:36px 0 8px}
.meta,.note{color:#666}.meta{margin:0 0 20px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.tile{border:1px solid #e3e3e3;border-radius:8px;padding:12px 14px}
.tile b{display:block;font-size:28px;font-weight:600}.tile span{color:#666;font-size:13px}
table{border-collapse:collapse;width:100%;margin-top:6px}
th{text-align:left;font-weight:600;color:#666;font-size:12px;border-bottom:1px solid #ccc;
  padding:6px 8px}
td{border-bottom:1px solid #eee;padding:8px;vertical-align:top}td.stock{white-space:nowrap}
tr{break-inside:avoid}td.photo{width:150px}td.photo img{max-width:140px;max-height:140px;
  border-radius:4px;display:block}
.kind{font-weight:600}.badge{display:inline-block;font-size:12px;border-radius:4px;
  padding:1px 6px;margin-left:4px;border:1px solid #191919}
.low{border-style:dashed}.alert td:first-child{box-shadow:inset 3px 0 #ec4647}
.unknown td:first-child{box-shadow:inset 3px 0 #9c9c9c}
img.map{width:100%;border:1px solid #eee;border-radius:8px}
section{break-inside:avoid-page}code{font-size:12px}
"""


def data_uri(path, mime):
    if not path or not os.path.isfile(path):
        return None
    with open(path, 'rb') as f:
        return f'data:{mime};base64,' + base64.b64encode(f.read()).decode()


def photo(evidence, crops_dir):
    if not evidence:
        return '<span class="note">no photo</span>'
    uri = data_uri(os.path.join(crops_dir, os.path.basename(evidence['crop'] or '')),
                   'image/jpeg') if crops_dir else None
    image = f'<img src="{uri}" alt="{escape(evidence["what"])}">' if uri else \
        '<span class="note">photo not kept</span>'
    return (f'{image}<div class="note">{escape(evidence["what"])}; seen '
            f'{evidence["sightings"]} times, closest {evidence["closest_m"]:.1f} m</div>')


def stock(text):
    return '<td class="stock">' + '<br>'.join(escape(t) for t in text.split(', ')) + '</td>'


def when(started, finished):
    try:
        a, b = datetime.fromisoformat(started), datetime.fromisoformat(finished)
    except (TypeError, ValueError):
        return f'{escape(str(started))} to {escape(str(finished))}'
    minutes = round((b - a).total_seconds() / 60)
    return f'{a:%d %b %Y}, {a:%H:%M} to {b:%H:%M} ({minutes} min)'


def what(row):
    sku, kind = escape(row['sku']), row['kind']
    if kind == 'missing':
        return f'{sku}: fewer on the shelf than the ERP holds'
    if kind == 'extra':
        return f'{sku} on the shelf, not in the ERP here'
    if kind == 'wrong_sku':
        return f'{escape(row["found_sku"])} found where the ERP holds {sku}'
    return (f'{sku} expected here, found at <b>{escape(row["target"])}</b> '
            f'(there: ERP {escape(row["target_expected"])}, counted '
            f'{escape(row["target_counted"])})')


def finding_rows(rows, crops_dir):
    out = []
    for r in rows:
        low = ' <span class="badge low">low confidence</span>' if r['low_confidence'] else ''
        out.append(
            f'<tr class="alert"><td><b>{escape(r["address"])}</b></td>'
            f'<td><span class="kind">{escape(r["kind_text"])}</span>{low}<br>{what(r)}</td>'
            f'{stock(r["expected"])}{stock(r["counted"])}'
            f'<td>{r["confidence"]:.2f}</td><td class="photo">{photo(r["evidence"], crops_dir)}'
            f'</td></tr>')
    head = ('<tr><th>Location</th><th>Difference</th><th>ERP</th><th>Counted</th>'
            '<th>Confidence</th><th>Evidence</th></tr>')
    return f'<table>{head}{"".join(out)}</table>'


def not_surveyed_rows(items):
    out = []
    for n in items:
        slots = '; '.join(f'slot {k}: {escape(v)}' for k, v in n['slots'].items())
        out.append(f'<tr class="unknown"><td><b>{escape(n["address"])}</b></td><td>{slots}</td>'
                   f'{stock(n["expected"])}{stock(n["counted"])}'
                   f'<td>{n["unconfirmed"]}</td></tr>')
    head = ('<tr><th>Location</th><th>Slots not seen, and why</th><th>ERP</th><th>Counted</th>'
            '<th>Units not confirmed</th></tr>')
    return f'<table>{head}{"".join(out)}</table>'


def tile(value, label):
    return f'<div class="tile"><b>{value}</b><span>{label}</span></div>'


def html(report, map_png, crops_dir=None):
    """Return the report page; report from data.night, map_png from warehouse_map.draw."""
    s = report['summary']
    kinds = ', '.join(f'{n} {IN_TILE[k]}' for k, n in sorted(s['by_kind'].items()))
    sure = [r for r in report['rows'] if not r['low_confidence']]
    low = [r for r in report['rows'] if r['low_confidence']]
    map_uri = 'data:image/png;base64,' + base64.b64encode(map_png).decode()
    git = report.get('git') or {}
    parts = [
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
        f'<title>Night count {escape(report["night"])}</title><style>{CSS}</style></head><body>',
        f'<h1>Night count report</h1><p class="meta">Night {escape(report["night"])}: '
        f'{when(report["started"], report["finished"])}'
        f'{"" if report["completed"] else " (survey did not complete)"}</p>',
        '<div class="tiles">',
        tile(f'{s["coverage"]:.0%}', f'coverage: {s["surveyed"]} of {s["locations"]} locations '
             f'fully seen ({s["slots_covered"]} of {s["slots"]} slots)'),
        tile(s['pallets_counted'], 'pallets counted'),
        tile(s['findings'], f'differences from the ERP{": " + kinds if kinds else ""}'),
        tile(len(report['not_surveyed']), 'locations not surveyed: see below'),
        '</div>',
        f'<section><h2>Differences ({len(sure)})</h2>',
        finding_rows(sure, crops_dir) if sure else '<p>None.</p>', '</section>']
    if low:
        parts += [f'<section><h2>Low confidence: check before acting ({len(low)})</h2>',
                  '<p class="note">Seen too few times, or the absence rests on few views.</p>',
                  finding_rows(low, crops_dir), '</section>']
    parts += [
        '<section><h2>Where the differences are</h2>',
        f'<img class="map" src="{map_uri}" alt="Warehouse map of location statuses"></section>',
        f'<section><h2>Not surveyed ({len(report["not_surveyed"])} locations)</h2>',
        '<p class="note">Part of each location below was not seen. Pallets counted there are '
        'reported; units the ERP holds beyond them are neither confirmed nor reported missing.'
        '</p>', not_surveyed_rows(report['not_surveyed']) if report['not_surveyed']
        else '<p>None: every location was seen.</p>', '</section>',
        '<p class="note">Confidence: for a counted pallet, how often and how cleanly its label '
        'was read; for a shortage, how often the empty place was seen. Below '
        f'{report["parameters"]["confidence"]["LOW"]} is low. Commit '
        f'<code>{escape(str(git.get("commit", "unknown"))[:7])}</code>.</p></body></html>']
    return '\n'.join(parts)
