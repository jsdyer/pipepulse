#!/usr/bin/env python3
"""Retain coherent editions of historical CER oil pipeline CSVs, without map data."""
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from math import isfinite
import os
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.cer-rec.gc.ca/open/energy/throughput-capacity/"
NUMERIC = ["Throughput (1000 m3/d)", "Available Capacity (1000 m3/d)", "Nameplate Capacity (1000 m3/d)"]
FIELDS = ["month","source","point","direction","trade","product","throughput","available","nameplate"]


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "CoolCode Pipe Pulse historical CSV collector"}), timeout=45) as response:
        if response.status != 200:
            raise ValueError(f"Source returned HTTP {response.status}")
        data = response.read(12_000_001)
        if len(data) > 12_000_000:
            raise ValueError("Source exceeds the CSV size limit")
        return data


def number(value):
    if not value.strip():
        return None
    result = float(value)
    if not isfinite(result) or result < 0:
        raise ValueError("Invalid throughput or capacity")
    return result


def parse(raw, source):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required = ["Date","Pipeline","Key Point","Direction Of Flow","Trade Type","Product",*NUMERIC]
    if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
        raise ValueError("Unrecognized CER CSV columns")
    seen, rows = set(), []
    for row in reader:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])-01", row["Date"]) or not row["Key Point"].strip():
            raise ValueError("Expected a monthly date and key point")
        key = (row["Date"][:7], source, *(row[field].strip() for field in ["Key Point","Direction Of Flow","Trade Type","Product"]))
        if key in seen:
            raise ValueError("Duplicate month, point, direction, trade and product")
        values = [number(row[column]) for column in NUMERIC]
        if all(v is None for v in values):
            raise ValueError("Source row has no throughput or capacity measure")
        seen.add(key)
        rows.append([*key,*values])
    if not rows:
        raise ValueError("Empty CSV")
    return rows


def write_json(path, data, pretty=False):
    tmp = path.with_suffix(".tmp")
    content = (json.dumps(data, ensure_ascii=False, indent=2 if pretty else None,
                          separators=None if pretty else (",",":"))+"\n").encode("utf-8")
    tmp.write_bytes(gzip.compress(content, mtime=0) if path.suffix==".gz" else content)
    os.replace(tmp,path)


def refresh(root=ROOT, fetcher=fetch, now=None):
    config = json.loads((root/"web/config.json").read_text())
    data = root/"web/data"
    path = data/"index.json"
    previous = json.loads(path.read_text())["captures"] if path.exists() else []
    old_sources = {s["id"]: s for s in previous[0]["sources"]} if previous else {}
    checked = now or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    rows, sources, ids = [], [], set()
    for item in config["sources"]:
        if not all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item[x]) for x in ("id","slug")) or item["id"] in ids:
            raise ValueError("Invalid or duplicate source ID")
        ids.add(item["id"])
        url = BASE + item["slug"] + "-throughput-and-capacity.csv"
        raw = fetcher(url)
        parsed = parse(raw,item["id"])
        old = old_sources.get(item["id"])
        first, last = min(r[0] for r in parsed), max(r[0] for r in parsed)
        if old and (last < old["lastMonth"] or len(parsed) < old["rowCount"]*.85):
            raise ValueError(f"Source history shrank unexpectedly for {item['id']}")
        rows.extend(parsed)
        sources.append({**item,"url":url,"sha256":hashlib.sha256(raw).hexdigest(),
                        "firstMonth":first,"lastMonth":last,"rowCount":len(parsed)})
    if not sources:
        raise ValueError("At least one data source is required")
    key = hashlib.sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest()[:24]
    entry = {"id":key,"capturedAt":checked,"file":"captures/"+key+".json.gz","sources":sources,"rowCount":len(rows)}
    directory = data/"captures"
    directory.mkdir(parents=True,exist_ok=True)
    if not previous or previous[0]["id"] != key:
        # Monotonic retained history is keyed by data and scope. A reverted source
        # edition can be referenced again without rewriting its immutable file.
        if not (data/entry["file"]).exists():
            write_json(data/entry["file"],{"schema":1,"fields":FIELDS,"rows":sorted(rows),"sources":sources})
        previous = [entry, *(v for v in previous if v["id"] != key)]
    limit = config["historyLimit"]
    if not isinstance(limit,int) or not 2 <= limit <= 100:
        raise ValueError("historyLimit must be between 2 and 100")
    entries = previous[:limit]
    write_json(path,{"checkedAt":checked,"captures":entries},pretty=True)
    for obsolete in previous[limit:]:
        if re.fullmatch(r"captures/[0-9a-f]{24}\.json\.gz",obsolete["file"]):
            (data/obsolete["file"]).unlink(missing_ok=True)
    print(f"Checked {len(sources)} CER files and {len(rows):,} monthly records. Source check {checked}.")


if __name__ == "__main__":
    refresh()
