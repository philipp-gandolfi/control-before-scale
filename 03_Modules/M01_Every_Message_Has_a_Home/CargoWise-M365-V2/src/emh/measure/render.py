"""A `scorecard.v1` document as one self-contained HTML page (Design 6.4; C6 v1).

The page carries no script, no external font, no image and no link to anything outside it, so SharePoint shows it as
it is and a reader can save it. It shows only what the document holds: team codes, modes, counts and rates. Every
text is escaped. A suppressed cell says that it is not shown and why in general terms, never the count. A stale
document is never published (`emh.measure.publish`), but the page can still show one, with the rates withheld.
"""

import datetime as dt
import html
from collections.abc import Mapping
from typing import Any

from emh.domain import window
from emh.measure import weeks

TITLES = {
    "status_inquiries_per_shipment": "Status inquiries per open shipment",
    "share_linked_to_job": "Business mail V2 linked to a job by itself",
    "client_waits_closed_by_phone": "Client waits closed by phone (ENT25)",
    "client_waits_overdue": "Client waits past their deadline",
    "requests_escalated": "Our requests escalated after their deadline",
    "review_items_overdue": "Review items past the list's deadline",
}
AUDIENCES = {"branch_manager": "the branch manager", "operations": "operations", "it": "IT"}
MODES = {"ocean": "Ocean", "air": "Air", "road": "Road", "all": "All modes"}
COMPARISONS = (
    ("shadow_weeks", "Baseline weeks"),
    ("previous_week", "Previous week"),
    ("comparison_mailbox", "Comparison mailbox"),
)
HIDDEN = "not shown: the group or the cell is below the charter's minimum, or the data is stale"
STYLE = """
:root{--navy:#183650;--blue:#007DBA;--sky:#75CEF5;--ice:#DFEEFF;--ink:#15222E;--slate:#56677A;--line:#D3DCE5;--mist:#F2F6FA}
*{box-sizing:border-box}
body{margin:0;background:var(--mist);color:var(--ink);font:15px/1.5 Inter,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:1040px;margin:0 auto;padding:32px 28px 48px;background:#fff}
header{border-bottom:3px solid var(--navy);padding-bottom:18px;margin-bottom:22px}
.eyebrow{color:var(--blue);font-weight:700;letter-spacing:.12em;text-transform:uppercase;font-size:12px}
h1{font:700 30px/1.2 Poppins,"Segoe UI",Helvetica,Arial,sans-serif;color:var(--navy);margin:6px 0 4px}
h2{font:700 18px/1.3 Poppins,"Segoe UI",Helvetica,Arial,sans-serif;color:var(--navy);margin:28px 0 10px}
.sub{color:var(--slate);margin:0}
.badge{display:inline-block;margin-top:10px;padding:3px 10px;border-radius:12px;background:var(--ice);color:var(--navy);
font-size:12px;font-weight:600}
.badge.warn{background:#FCE8E6;color:#8A1C12}
.quality{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.tile{border:1px solid var(--line);border-radius:6px;padding:12px 14px;background:var(--mist)}
.tile b{display:block;font-size:22px;color:var(--navy)}
.tile span{color:var(--slate);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
table{width:100%;border-collapse:collapse;margin:6px 0 4px;font-variant-numeric:tabular-nums}
th{text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--slate);
border-bottom:2px solid var(--line);padding:8px 8px}
td{border-bottom:1px solid var(--line);padding:8px 8px;vertical-align:top}
td.n{text-align:right;white-space:nowrap}
td.rate{font-weight:700;color:var(--navy)}
td.muted,.muted{color:var(--slate)}
ul{margin:6px 0 0 18px;padding:0}
footer{margin-top:30px;padding-top:14px;border-top:1px solid var(--line);color:var(--slate);font-size:13px}
@media print{body{background:#fff}main{padding:0}}
"""


def _e(text: object) -> str:
    return html.escape(str(text), quote=True)


def _rate(value: float | None, unit: str) -> str:
    if value is None:
        return "–"
    return f"{value * 100:.1f}%" if unit == "share" else f"{value:.2f}"


def _when(at: str, zone_name: str) -> str:
    local = dt.datetime.fromisoformat(at).astimezone(window.zone(zone_name))
    return f"{local:%A, %B} {local.day}, {local.year}, {local:%H:%M} ({zone_name})"


def _table(rows: list[Mapping[str, Any]], unit: str, *, modes: bool) -> str:
    head = "<tr><th>Team</th>" + ("<th>Mode</th>" if modes else "") + "<th>Count</th><th>Of</th><th>Rate</th>"
    head += "".join(f"<th>{_e(label)}</th>" for _, label in COMPARISONS) + "</tr>"
    body = []
    for r in rows:
        cells = f"<td>{_e(r['team_code'])}</td>" + (f"<td>{_e(MODES[r['mode']])}</td>" if modes else "")
        if r["suppressed"]:
            cells += f'<td class="muted" colspan="{3 + len(COMPARISONS)}">{HIDDEN}</td>'
        else:
            rate = r["numerator"] / r["denominator"]  # an unsuppressed row has at least five cases (scorecard.v1)
            cells += f'<td class="n">{r["numerator"]:,}</td><td class="n">{r["denominator"]:,}</td>'
            cells += f'<td class="n rate">{_rate(rate, unit)}</td>'
            cells += "".join(f'<td class="n">{_rate(r["comparison"].get(key), unit)}</td>' for key, _ in COMPARISONS)
        body.append(f"<tr>{cells}</tr>")
    return f"<table><thead>{head}</thead><tbody>{''.join(body)}</tbody></table>"


def page(doc: Mapping[str, Any], *, branch: str, catalog: Mapping[str, Any], signed: bool) -> str:
    """The page for one scorecard document. `branch` is the read model's branch code, `signed` the charter's state."""
    zone_name = doc["window_id"].split("@", 1)[1]
    units = {m["name"]: m["unit"] for m in catalog["metrics"]}
    definitions = {m["name"]: m["definition"] for m in catalog["metrics"]}
    q = doc["quality"]
    year, number = doc["week"][:4], int(doc["week"][6:])
    first = weeks.monday(doc["week"])
    last = first + dt.timedelta(days=6)
    badges = []
    if not signed:
        badges.append('<span class="badge">MODEL charter: not signed by Kinward Freight yet</span>')
    if q["stale"]:
        badges.append('<span class="badge warn">Stale data: every rate is withheld</span>')
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en-US"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>Monday Scorecard {_e(branch)} {_e(doc['week'])} for {_e(AUDIENCES[doc['audience']])}</title>",
        f"<style>{STYLE}</style></head><body><main>",
        "<header>",
        '<div class="eyebrow">Every Message Has a Home · Monday Scorecard</div>',
        f"<h1>{_e(branch)} · Week {number}, {_e(year)}</h1>",
        f'<p class="sub">Monday, {first:%B} {first.day} to Sunday, {last:%B} {last.day}, {last.year} · for '
        f"{_e(AUDIENCES[doc['audience']])} · made {_e(_when(doc['generated_at'], zone_name))}</p>",
        *badges,
        "</header>",
        "<h2>Can these numbers be trusted?</h2>",
        '<div class="quality">',
        f'<div class="tile"><span>Capture coverage</span><b>{q["capture_coverage"] * 100:.0f}%</b></div>',
        f'<div class="tile"><span>Read model age</span><b>{q["readmodel_age_minutes"]:,} min</b></div>',
        f'<div class="tile"><span>Capture backlog</span><b>{q["backlog_minutes"]:,} min</b></div>',
        f'<div class="tile"><span>Status</span><b>{"stale" if q["stale"] else "fresh"}</b></div>',
        "</div>",
    ]
    for metric in dict.fromkeys(r["metric"] for r in doc["rows"]):
        rows = [r for r in doc["rows"] if r["metric"] == metric]
        parts.append(f"<h2>{_e(TITLES.get(metric, metric))}</h2>")
        parts.append(f'<p class="muted">{_e(definitions.get(metric, ""))}</p>')
        parts.append(_table(rows, units.get(metric, "ratio"), modes=any(r["mode"] != "all" for r in rows)))
    if not doc["rows"]:
        parts.append('<p class="muted">No team of the pilot had mail in this week.</p>')
    parts.append("<h2>Not measured here</h2><ul>")
    parts.extend(f"<li>{_e(item)}</li>" for item in doc["not_measured"])
    parts.append("</ul>")
    claim = (
        "A causal claim is allowed: the charter's bar was met in both comparisons."
        if doc["claims"]["causal_claim_allowed"]
        else "Descriptive only: no number here says that V2 caused a change."
    )
    parts += [
        "<footer>",
        f"<p>{_e(claim)} Teams and classes only; no person is named. Counts below the charter's minimum are withheld.</p>",
        f"<p>Charter {_e(doc['claims']['charter_version'])} · window {_e(doc['window_id'])} · scorecard.v1</p>",
        "</footer></main></body></html>",
    ]
    return "\n".join(parts) + "\n"
