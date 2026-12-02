"""Render the worked comparison from the latest retained source capture."""
from html import escape
import gzip
import json


def render_study(stage):
    index=json.loads((stage/"data/index.json").read_text())
    latest=index["captures"][0]
    with gzip.open(stage/"data"/latest["file"], "rt", encoding="utf-8") as stream:
        data=json.load(stream)
    study=json.loads((stage/"config.json").read_text())["study"]
    source=next((s for s in data["sources"] if s["id"]==study["source"]),None)
    if source is None:
        return "<p>This edition excludes the source for this worked comparison.</p>"
    month=study["month"]
    rows=[dict(zip(data["fields"],r)) for r in data["rows"] if r[0]==month and r[1]==source["id"]]
    if not rows:
        return "<p>No source rows are available for this observation month in the selected edition.</p>"
    parts=['<div class="table-scroll" tabindex="0" aria-label="Worked comparison"><table><caption>Monthly average throughput · thousand m³/day</caption><thead><tr><th scope="col">Reporting point</th>']
    parts.extend(f'<th scope="col">{escape(p.capitalize())}</th>' for p in source["products"])
    parts.append('</tr></thead><tbody>')
    for point in study["points"]:
        parts.append(f'<tr><th scope="row">{escape(point)}</th>')
        for product in source["products"]:
            values=[r["throughput"] for r in rows if r["point"]==point and r["product"]==product]
            value=f'{values[0]:,.2f}' if len(values)==1 and values[0] is not None else "—"
            parts.append(f'<td>{value}</td>')
        parts.append('</tr>')
    parts.append('</tbody></table></div>')
    capacity=[r["available"] for r in rows if r["point"]=="system" and r["product"] in ("total","") and r["available"] is not None]
    if len(capacity)==1:
        parts.append(f'<p>The separate system record reports available capacity of <strong>{capacity[0]:,.2f} thousand m³/day</strong> for {escape(month)}.</p>')
    stamp=latest["capturedAt"].replace("T"," ").replace("Z"," UTC")
    parts.append(f'<p>Observation month {escape(month)} · Source snapshot captured {escape(stamp)}. Values are rounded to two decimal places.</p>')
    return "".join(parts)
