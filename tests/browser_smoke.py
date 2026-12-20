"""Browser regression checks on the real saved data and a project subpath."""
import csv
import gzip
import io
import json
import os
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import copytree
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def main():
    index=json.loads((ROOT/"dist/data/index.json").read_text())
    latest=index["captures"][0]
    with gzip.open(ROOT/"dist/data"/latest["file"],"rt") as stream:
        data=json.load(stream)
    rows=[dict(zip(data["fields"],r)) for r in data["rows"]]
    with tempfile.TemporaryDirectory() as temp:
        copytree(ROOT/"dist",Path(temp)/"example")
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=temp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base=f'http://127.0.0.1:{server.server_port}/example/'
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                page=browser.new_page(viewport={"width":375,"height":820})
                errors=[]
                page.on("pageerror",lambda err:errors.append(str(err)))
                page.goto(base)
                expect(page.locator("#records tr").first).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.locator('[data-length="60"]').click()
                expect(page.locator('#inspect option')).to_have_count(60)
                first_month=page.locator('#inspect').select_option(index=0)[0]
                expect(page.locator('#earlier')).to_be_disabled()
                expect(page.locator('#records tr.inspected')).to_have_count(2)
                page.locator('#later').click()
                expect(page.locator('#inspect')).not_to_have_value(first_month)
                page.locator('#chart button').first.click()
                share=page.locator('#share').get_attribute('href')
                assert 'month='+first_month in share
                page.goto(base+share[2:])
                expect(page.locator('#inspect')).to_have_value(first_month)
                page.locator('#show-rows').click()
                assert page.url.endswith('#rows-'+first_month)
                page.goto(base)
                expect(page.locator("#records tr").first).to_be_visible()
                for field,value in [("left","trans-mountain:Sumas"),("right","trans-mountain:Westridge"),("product","refined petroleum products")]:
                    page.locator("#"+field).select_option(value)
                for id in ["from","to"]:
                    page.locator("#"+id).fill("2026-09")
                page.get_by_role("button",name="Compare",exact=True).click()
                expect(page.locator("#records tr")).to_have_count(2)
                selected=[r for r in rows if r["month"]=="2026-09" and r["source"]=="trans-mountain" and r["point"] in ["Sumas","Westridge"] and r["product"]=="refined petroleum products"]
                for i,name in enumerate(["Sumas","Westridge"]):
                    matching=[r for r in selected if r["point"]==name]
                    cell=page.locator("#records tr").nth(i).locator("td").nth(2)
                    if not matching:expect(cell).to_have_text("—")
                    else:assert abs(float(cell.inner_text().replace(",",""))-matching[0]["throughput"])<.006
                with page.expect_download() as event:page.locator("#download").click()
                exported=list(csv.DictReader(io.StringIO(Path(event.value.path()).read_text())))
                assert len(exported)==len(selected)
                share=page.locator("#share").get_attribute("href")
                page.goto(base+share[2:])
                expect(page.locator("#product")).to_have_value("refined petroleum products")
                expect(page.locator("#records tr")).to_have_count(2)
                page.locator("#right").select_option("trans-mountain:Sumas")
                page.get_by_role("button",name="Compare",exact=True).click()
                expect(page.locator("#status")).to_contain_text("different reporting points")
                expect(page.locator("#result")).to_be_hidden()
                page.goto(base)
                expect(page.locator("#records tr").first).to_be_visible()
                pics=ROOT/"browser-checks";pics.mkdir(exist_ok=True)
                page.screenshot(path=str(pics/"mobile.png"))
                page.set_viewport_size({"width":1250,"height":900})
                page.screenshot(path=str(pics/"desktop.png"))
                for width in (320, 1250):
                    page.set_viewport_size({"width":width,"height":920})
                    page.goto(base)
                    page.locator(".rail-teaser a").click()
                    assert page.url == base+"oil-by-rail/"
                    page.get_by_role("button",name="Rail",exact=True).click()
                    expect(page.locator("#reading")).to_contain_text("4% in 2021")
                    expect(page.locator("#year-2025 svg > use:not(.dim)")).to_have_count(2)
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                    page.locator("#sep-2019 summary").click()
                    expect(page.locator("#sep-2019 .explanation")).to_contain_text("319,594 barrels")
                    page.locator("#sep-2019 a[href^='#']").click()
                    page.reload()
                    expect(page.locator("#sep-2019 .explanation")).to_be_visible()
                    page.locator("#sep-2019 a[href*='?edition=']").click()
                    expect(page.locator("#from")).to_have_value("2019-09")
                    expect(page.locator("#records tr").first).to_contain_text("Haskett")
                with browser.new_context(java_script_enabled=False,viewport={"width":360,"height":800}) as context:
                    plain=context.new_page()
                    plain.goto(base+"oil-by-rail/")
                    expect(plain.locator("#year-2025")).to_contain_text("Pipeline 85")
                    plain.locator("#sep-2019 summary").click()
                    expect(plain.locator("#sep-2019 .explanation")).to_be_visible()
                    assert plain.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    plain.goto(base+"trans-mountain-deliveries/")
                    expect(plain.locator("tbody tr")).to_have_count(3)
                    expect(plain.locator("body")).to_contain_text("Monthly average throughput")
                    assert latest["capturedAt"][:10] in plain.locator("body").inner_text()
                    assert plain.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert plain.locator('link[rel=canonical]').get_attribute("href")=="https://coolcode.ca/pipepulse/trans-mountain-deliveries/"
                assert not errors,errors
                browser.close()
            print("Browser checks passed: real retained rows, missing values, zero, export, shared link, mobile and no-JavaScript study.")
        finally:
            server.shutdown()


if __name__=="__main__":main()
