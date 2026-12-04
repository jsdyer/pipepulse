"""Render selected CER national examples alongside one measured border crossing."""
from html import escape
import gzip
import json
from math import isfinite
from urllib.parse import urlencode, urlsplit

MODES = {"pipeline": "Pipeline", "marine": "Ship", "rail": "Rail"}
POINT = "International boundary at or near Haskett, Manitoba"
PRODUCTS = {"domestic heavy", "domestic light"}


def read_examples(stage):
    data = json.loads((stage / "export-examples.json").read_text())
    for name in ("shares", "septemberRail"):
        years = [row["year"] for row in data[name]]
        if not years or any(type(y) is not int or not 1900 <= y <= 9999 for y in years) or years != sorted(set(years)):
            raise ValueError("Expected distinct years in order")
    for row in data["shares"]:
        if any(type(row[m]) is not int or row[m] < 0 for m in MODES) or sum(row[m] for m in MODES) != 100:
            raise ValueError("The barrel chart needs published whole percentages that add to 100")
        if row["source"] not in data["sources"]:
            raise ValueError("Missing annual source")
    for row in data["septemberRail"]:
        if any(type(row[k]) is not int or row[k] < 0 for k in ("m3PerDay", "barrelsPerDay")):
            raise ValueError("Expected reported nonnegative rail rates")
    for source in data["sources"].values():
        url = urlsplit(source["url"])
        if url.scheme != "https" or url.hostname not in ("cer-rec.gc.ca", "www.cer-rec.gc.ca"):
            raise ValueError("Check CER source URL")
    return data


def haskett(rows, month):
    """Require both southbound export products. Capacity is never a flow."""
    matches = [r for r in rows if r["month"] == month and r["source"] == "keystone" and r["point"] == POINT]
    totals = [r for r in matches if r["product"] in ("", "total")]
    parts = [r for r in matches if r not in totals]
    if len(parts) != 2 or {r["product"] for r in parts} != PRODUCTS:
        return None
    for r in parts:
        value = r["throughput"]
        if (r["trade"], r["direction"]) != ("export", "south") or type(value) not in (int, float) or not isfinite(value) or value < 0:
            return None
    rate = round(sum(r["throughput"] for r in parts) * 1000)
    if any(r["throughput"] is not None and round(r["throughput"] * 1000) != rate for r in totals):
        return None
    return rate


def source_link(source, label=None):
    return f'<a href="{escape(source["url"])}">{escape(label or source["label"])}</a>'


def counts(row):
    return "".join(f'<span class="count"><i class="chip {mode}" aria-hidden="true"></i>{name} <b>{row[mode]}</b></span>'
                   for mode, name in MODES.items())


def teaser(stage):
    row = read_examples(stage)["shares"][-1]
    band = "".join(f'<span class="{mode}" style="width:{row[mode]}%"></span>' for mode in MODES)
    return f'''<aside class="rail-teaser">
      <div><strong>How much oil leaves Canada by train?</strong>
      <p>Out of every 100 barrels of Canadian crude exported in {row["year"]}, roughly {row["rail"]} went by rail.</p>
      <a href="./oil-by-rail/">Compare pipeline, ship and rail exports by year →</a></div>
      <div><b>{row["year"]} · Per 100 barrels exported</b>
      <div class="mode-band" aria-hidden="true">{band}</div><div class="counts">{counts(row)}</div></div>
    </aside>'''


def barrels(row, sources):
    # Each glyph is a single barrel. Shape patterns and text labels supplement colour.
    symbols = []
    for mode in MODES:
        for _ in range(row[mode]):
            n = len(symbols)
            symbols.append(f'<use href="#drum-{mode}" x="{(n % 10)*22}" y="{(n // 10)*25}"/>')
    return f'''<article class="year" id="year-{row["year"]}">
      <h3>{row["year"]}</h3>
      <svg viewBox="0 0 218 248" aria-hidden="true" focusable="false">{"".join(symbols)}</svg>
      <div class="counts">{counts(row)}</div>
      {source_link(sources[row["source"]], "CER figures for " + str(row["year"]))}
    </article>'''


def comparison(row, rate, scale, entry, sources, csv, latest):
    year = row["year"]
    month = f"{year}-09"
    rail = row["m3PerDay"]
    def bar(label, mode, number):
        if number is None:
            return f'<span class="rate">{label} <span></span><b>Missing</b></span>'
        return (f'<span class="rate">{label}<span class="track"><i class="{mode}" '
                f'style="width:{100*number/scale:.4f}%"></i></span><b>{number:,}</b></span>')
    links = source_link(sources["rail"], "CER rail table")
    note = "No complete, consistent Keystone figure is available for this month in the saved edition."
    if rate is not None:
        query = urlencode(dict(edition=entry["id"], left="keystone:"+POINT, right="trans-mountain:Westridge",
                               **{"from": month, "to": month}))
        links += (f' · <a href="../?{escape(query)}#compare">Inspect Keystone in the monthly explorer</a>'
                  f' · {source_link(csv, "Keystone CSV")}')
        note = f"At Haskett alone, Keystone carried {rate:,} m³ per day south."
        if rail:
            note += f" That was {rate/rail:.1f} times the national rail export rate."
    expanded = " open" if latest else ""
    return f'''<details class="month" id="sep-{year}"{expanded}>
      <summary>September {year}<span class="rates">{bar("Rail · Canada", "rail", rail)}
      {bar("Keystone · Haskett", "pipeline", rate)}</span></summary>
      <div class="explanation"><p>Canada exported {rail:,} m³ of crude per day by rail
      ({row["barrelsPerDay"]:,} barrels per day) in September {year}. {note}</p>
      <p>{links} · <a href="#sep-{year}">Link to September {year}</a></p></div>
    </details>'''


def render_exports(stage):
    data = read_examples(stage)
    sources = data["sources"]
    entry = json.loads((stage / "data/index.json").read_text())["captures"][0]
    with gzip.open(stage / "data" / entry["file"], "rt") as stream:
        capture = json.load(stream)
    csv = next((s for s in capture["sources"] if s["id"] == "keystone"), None)
    rows = [dict(zip(capture["fields"], values)) for values in capture["rows"]] if csv else []
    months = [(r, haskett(rows, f'{r["year"]}-09')) for r in reversed(data["septemberRail"])]
    scale = max([1] + [max(r["m3PerDay"], rate or 0) for r, rate in months])
    return {
        "barrels": "".join(barrels(r, sources) for r in data["shares"]),
        "months": "".join(comparison(r, rate, scale, entry, sources, csv, i == 0)
                          for i, (r, rate) in enumerate(months)),
        "first-month": str(months[-1][0]["year"]),
        "latest-month": str(months[0][0]["year"]),
        "sources": "".join("<li>" + source_link(s) + "</li>" for s in sources.values()),
        "checked": escape(data["reviewed"]),
        "snapshot": escape(entry["capturedAt"].replace("T", " ").replace("Z", " UTC")),
    }
