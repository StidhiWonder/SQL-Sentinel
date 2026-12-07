import html
import json
import logging
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from sql_sentinel.dashboard import metrics
from sql_sentinel.models import Snapshot

LOG = logging.getLogger(__name__)


def display(value):
    return "—" if value is None else str(value)


def to_json(snapshot: Snapshot) -> str:
    return json.dumps(asdict(snapshot), default=str, ensure_ascii=False, indent=2)


def to_text(snapshot: Snapshot) -> str:
    lines = [f"SQL Sentinel | {snapshot.source} | {snapshot.captured_at}",
             f"Status: {'PARTIAL' if snapshot.partial else 'COMPLETE'}"]
    for section in snapshot.sections:
        lines.extend(["", section.title, " | ".join(section.columns)])
        if section.error:
            lines.append(section.error)
        elif not section.rows:
            lines.append("No rows returned (not proof of absence).")
        else:
            lines.extend(" | ".join(map(display, row)) for row in section.rows)
    return "\n".join(lines)


def to_html(snapshot: Snapshot) -> str:
    def esc(value):
        return html.escape(display(value))

    cards = "".join(
        f'<div class="metric {m.tone}"><span>{esc(m.label)}</span>'
        f'<strong>{esc(f"{m.value:,}" if m.value is not None else "N/A")}</strong>'
        f'<small>{esc(m.note if m.value is not None else "Unavailable")}</small></div>'
        for m in metrics(snapshot)
    )
    blocks = []
    for section in snapshot.sections:
        headings = "".join(f"<th>{esc(col)}</th>" for col in section.columns)
        rows = "".join("<tr>" + "".join(f"<td>{esc(value)}</td>" for value in row)
                       + "</tr>" for row in section.rows)
        content = (f"<p>{esc(section.error)}</p>" if section.error else
                   f"<table><thead><tr>{headings}</tr></thead><tbody>{rows}</tbody></table>"
                   if rows else "<p>No rows returned (not proof of absence).</p>")
        blocks.append(f"<section><h2>{esc(section.title)}</h2>{content}</section>")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SQL Sentinel report</title><style>
body{{font:15px system-ui;background:#edf2f8;color:#17233a;max-width:1120px;margin:32px auto;padding:16px}}
header{{border-top:5px solid #2563eb!important}}
.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:16px 0}}
.metric{{background:#f1f5f9;padding:14px;border-radius:10px;border-left:3px solid #2563eb;display:grid;gap:4px}}
.metric strong{{font-size:26px}} .metric small{{color:#475569}} .metric.warning{{border-color:#b45309}}
.metric.warning strong{{color:#92400e}} tbody tr:nth-child(even){{background:#f8fafc}}
@media print{{body{{background:white;margin:0}} section{{break-inside:avoid}}}}
header,section{{background:white;border:1px solid #dce4ee;border-radius:12px;padding:20px;margin-bottom:16px;overflow:auto}}
h1{{margin:0}} h2{{font-size:18px}} table{{width:100%;border-collapse:collapse;text-align:left}}
th,td{{padding:10px;border-bottom:1px solid #e2e8f0}} th{{background:#e8eff8}}
</style></head><body><header><h1>SQL Sentinel</h1><p>{esc(snapshot.source)} · {esc(snapshot.captured_at)}</p>
<p>Status: {'PARTIAL' if snapshot.partial else 'COMPLETE'} · {'Synthetic data' if snapshot.demo else 'Restricted diagnostic data'}</p>
<p>Point-in-time diagnostics; cached statistics and backup history are not health guarantees.</p>
<div class="metrics">{cards}</div></header>
{''.join(blocks)}</body></html>'''


def export(snapshot: Snapshot, destination: Path) -> None:
    suffix = destination.suffix.lower()
    if suffix not in (".json", ".html"):
        raise ValueError("Report extension must be .json or .html.")
    content = to_json(snapshot) if suffix == ".json" else to_html(snapshot)
    # Η ατομική αντικατάσταση αποτρέπει τη δημιουργία ημιτελών αναφορών.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent,
                                         delete=False) as handle:
            temp = Path(handle.name)
            handle.write(content)
        os.replace(temp, destination)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    LOG.info("Report exported: %s", suffix)
