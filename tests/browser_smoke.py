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
                with browser.new_context(java_script_enabled=False,viewport={"width":360,"height":800}) as context:
                    plain=context.new_page()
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
