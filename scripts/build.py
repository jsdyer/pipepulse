#!/usr/bin/env python3
"""Build a browser tool using Python's standard library; no network required."""
from html import escape
import json
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit

from search_metadata import add_search_metadata
from study import render_study
from oil_exports import render_exports, teaser

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


# Only attach the catalogue licence to CSV resources verified in that record.
CER_RECORD = "https://open.canada.ca/data/en/dataset/dc343c43-a592-4a27-8ee7-c77df56afb34"
CER_LICENSE = "https://open.canada.ca/en/open-government-licence-canada"
CER_CSV = "https://www.cer-rec.gc.ca/open/energy/throughput-capacity/"
VERIFIED_RESOURCES = {
    CER_CSV + "trans-mountain-throughput-and-capacity.csv":
        "Monthly Trans Mountain deliveries by product and reporting point. "
        "The Canada Energy Regulator reports available capacity separately for the system.",
    CER_CSV + "keystone-throughput-and-capacity.csv":
        "Monthly Keystone oil throughput by product and reporting point. "
        "The Canada Energy Regulator reports available capacity for the combined flow at Haskett.",
}


def dataset(source):
    url = source["url"]
    name = source["name"]
    first, last = source["firstMonth"], source["lastMonth"]
    description = VERIFIED_RESOURCES.get(url, f"Monthly oil throughput and reported capacity for {name}.")
    item = {
        "@type": "Dataset", "@id": url, "name": name + " monthly oil throughput and capacity",
        "description": f"{description} The saved data cover {first} through {last}.",
        "creator": {"@type": "Organization", "name": "Canada Energy Regulator"},
        "temporalCoverage": first + "/" + last,
        "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": url},
    }
    if url in VERIFIED_RESOURCES:
        item.update(license=CER_LICENSE, isPartOf={"@id": CER_RECORD})
    return item


def metadata(root=ROOT):
    tool = json.loads((root / "tool.json").read_text(encoding="utf-8"))
    required = {"id", "title", "description", "category", "tags", "icon", "url", "source", "hosting", "access", "data_info"}
    if not isinstance(tool, dict) or not required <= set(tool) <= required | {"use_cases"}:
        raise ValueError("tool.json has missing or unknown fields")
    for key in required - {"tags", "data_info"}:
        if not isinstance(tool[key], str) or not tool[key].strip():
            raise ValueError(f"tool.json: {key} must be a nonempty string")
    if not SLUG.fullmatch(tool["id"]) or tool["url"] != f'/{tool["id"]}/' or tool["hosting"] != "project":
        raise ValueError("Use a lowercase tool ID, matching /id/ URL and project hosting")
    if not isinstance(tool["tags"], list) or not all(isinstance(t, str) and t.strip() for t in tool["tags"]):
        raise ValueError("tags must be an array of nonempty strings")
    if tool["access"] != "browser":
        raise ValueError("This starter produces an immediately usable browser tool; use access: browser")
    info = tool["data_info"]
    if (not isinstance(info, dict) or info.get("mode") not in ("snapshot", "live", "local", "reference", "mixed")
            or not isinstance(info.get("detail"), str) or not info["detail"].strip()):
        raise ValueError("Describe the tool's inputs for its homepage card in data_info")
    guide = (root / "README.md").read_text(encoding="utf-8")
    begin, end = "<!-- coolcode:guide -->", "<!-- /coolcode:guide -->"
    if guide.count(begin) != 1 or guide.count(end) != 1 or not guide.partition(begin)[2].partition(end)[0].strip() or guide.index(begin) > guide.index(end):
        raise ValueError("Include a practical README note between the coolcode:guide markers")
    source = urlsplit(tool["source"])
    if source.scheme != "https" or not source.hostname or source.username is not None or any(c.isspace() for c in tool["source"]) or "\\" in tool["source"]:
        raise ValueError("source must be an HTTPS URL without credentials or whitespace")
    return tool


def read_common_pages(root):
    directory = root / "common-pages"
    path = directory / "manifest.json"
    if not path.exists():
        return []
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Common-use definitions must not be symlinks")
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Expected a list of common-use pages")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"slug", "title", "description"}:
            raise ValueError("Each common-use page needs a slug, title and description")
        if not all(isinstance(v, str) and v.strip() for v in entry.values()):
            raise ValueError("Empty or invalid common-use page field")
        slug = entry["slug"]
        if not SLUG.fullmatch(slug) or slug in seen:
            raise ValueError("Common-use slugs must be safe, unique directory names")
        seen.add(slug)
    return entries


def render_page(page, tool, asset_prefix, datasets=()):
    page = page.replace("{{ASSET_PREFIX}}", asset_prefix)
    for token, key in {"TITLE": "title", "DESCRIPTION": "description", "TOOL_ID": "id", "SOURCE_URL": "source"}.items():
        placeholder = "{{" + token + "}}"
        if placeholder not in page:
            raise ValueError(f"Missing template placeholder: {placeholder}")
        page = page.replace(placeholder, escape(tool[key], quote=True))
    slug = tool["id"]
    on_coolcode = (
        slug != "coolcode-tool-template"
        and tool["source"].rstrip("/") == f"https://github.com/jsdyer/{slug}"
    )
    site_markup = {
        "{{COMMITMENTS}}": ('<p data-coolcode-commitments><small>No CoolCode account · No ads · '
                            '<a href="/about/#our-commitments">How CoolCode works</a></small></p>'),
        "{{VISIT_COUNTER}}": '<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script>',
        "{{ISSUE_LINK}}": f'<a href="https://coolcode.ca/report/?tool={slug}" referrerpolicy="no-referrer">Report an issue</a>',
    }
    for placeholder, markup in site_markup.items():
        if placeholder not in page:
            raise ValueError(f"Missing template placeholder: {placeholder}")
        page = page.replace(placeholder, markup if on_coolcode else "")
    if re.search(r"\{\{[A-Z_]+\}\}", page):
        raise ValueError("Unresolved template placeholder in web/index.html")
    return add_search_metadata(page, tool, category="EducationalApplication", datasets=datasets)


def build(root=ROOT):
    tool = metadata(root)
    output = root / "dist"
    if output.is_symlink():
        raise ValueError("dist must not be a symlink")
    web = root / "web"
    if web.is_symlink() or any(p.is_symlink() for p in web.rglob("*")):
        raise ValueError("web/ must not contain symlinks")
    with tempfile.TemporaryDirectory(prefix="coolcode-tool-") as temporary:
        stage = Path(temporary) / "site"
        shutil.copytree(web, stage)
        index = stage / "index.html"
        page = index.read_text(encoding="utf-8")
        common = read_common_pages(root)
        links = ' · '.join(f'<a href="./{entry["slug"]}/">{escape(entry["title"])}</a>' for entry in common)
        marker = "<!-- common-use-links -->"
        if common and marker not in page:
            raise ValueError("Add the common-use-links marker to the main page")
        page = page.replace(marker, f'<nav aria-label="Common uses">{links}</nav>' if common else "")
        rail = any(item["slug"] == "oil-by-rail" for item in common)
        page = page.replace("<!-- rail-teaser -->", teaser(stage) if rail else "")
        entry = json.loads((stage / "data/index.json").read_text())["captures"][0]
        datasets = [dataset(source) for source in entry["sources"]]
        # Keep the latest source links available before the snapshot selector loads.
        files = "".join(
            f'<li><a href="{escape(item["@id"])}">{escape(item["name"])} (CSV)</a> '
            f'{escape(item["description"])}</li>' for item in datasets
        )
        page = page.replace("<!-- latest-source-files -->", files)
        index.write_text(render_page(page, tool, "./", datasets), encoding="utf-8")
        for entry in common:
            directory = stage / entry["slug"]
            if directory.exists():
                raise ValueError(f"Common-use route collides with web content: {entry['slug']}")
            directory.mkdir()
            definition = root / "common-pages" / (entry["slug"] + ".html")
            if definition.is_symlink():
                raise ValueError("Common-use HTML must not be a symlink")
            preset = dict(tool, title=entry["title"], description=entry["description"],
                          url=f'{tool["url"]}{entry["slug"]}/')
            template = definition.read_text(encoding="utf-8")
            if "<!-- study-table -->" in template:
                template = template.replace("<!-- study-table -->", render_study(stage))
            about = datasets
            if entry["slug"] == "trans-mountain-deliveries":
                about = [d for d in datasets if "/trans-mountain-" in d["@id"]]
            elif entry["slug"] == "oil-by-rail":
                for name, markup in render_exports(stage).items():
                    template = template.replace(f"<!-- {name} -->", markup)
                about = [d for d in datasets if "/keystone-" in d["@id"]]
            body = render_page(template, preset, "../", about)
            (directory / "index.html").write_text(body, encoding="utf-8")
        root_url = "https://coolcode.ca" + tool["url"]
        routes = [root_url, *(root_url + entry["slug"] + "/" for entry in common)]
        (stage / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
            "".join("<url><loc>" + escape(url) + "</loc></url>" for url in routes) + "</urlset>\n")
        (stage / ".nojekyll").touch()
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(stage, output)
    print(f'Built dist/ for {tool["id"]}')


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Build failed: {exc}")
