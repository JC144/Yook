"""Exercise the Pages build below /Yook/ with a plain static file server."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Thread

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "site"))
from build import build
from fixture_art import validate_rows


class StaticFiles(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def download(page, selector, name, folder):
    with page.expect_download() as result:
        page.locator(selector).click()
    assert result.value.suggested_filename == name
    result.value.save_as(folder / name)
    return json.loads((folder / name).read_text(encoding="utf-8"))


def booklet(page, url):
    page.goto(url + "?lang=fr#controls")
    page.locator("html[lang=fr] #controls.open").wait_for()
    page.goto(url)
    page.get_by_role("link", name="Français").click()
    page.get_by_role("link", name="Notice de jeu").click()
    page.locator("html[lang=fr] .cover.open").wait_for()
    page.locator(".cover a").click()
    page.locator('.index a[href="#recipes"]').click()
    assert page.url == url + "docs/?lang=fr#recipes"
    page.set_viewport_size({"width": 375, "height": 740})
    page.locator(".single #recipes.open").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#music").click()
    page.wait_for_function("document.querySelector('audio').currentTime > 0")
    page.locator("#music").click()
    page.locator("#print").click()
    page.locator("dialog button[value=cancel]").click()
    page.emulate_media(media="print")
    assert page.locator(".site-nav").is_hidden()
    assert page.locator(".page:visible").count() == 12
    page.emulate_media(media="screen")
    page.locator("#en").click()
    page.locator(".wordmark").click()
    assert page.url == url
    page.set_viewport_size({"width": 1280, "height": 800})


def story(page, folder):
    page.get_by_role("link", name="Story editor").click()
    page.locator("#workspace").wait_for()
    assert page.locator("#board .cell").count() == 70
    page.locator("#seconds").fill("117")
    page.locator("#saved").filter(has_text="Saved locally").wait_for()
    page.reload()
    page.locator("#workspace").wait_for()
    assert page.locator("#seconds").input_value() == "117"
    exported = download(page, "#export", "story.json", folder)
    assert exported["restaurants"][0]["levels"][0]["seconds"] == 117
    page.locator("#seconds").fill("120")
    page.locator("#saved").filter(has_text="Saved locally").wait_for()
    page.locator("#file").set_input_files(folder / "story.json")
    page.locator("#confirm").click()
    assert page.locator("#seconds").input_value() == "117"
    page.locator("#saved").filter(has_text="Saved locally").wait_for()


def sprites(page, folder):
    page.get_by_role("link", name="Sprite editor").click()
    page.locator("#workspace").wait_for()
    assert page.locator("#save").inner_text() == "Export JSON"
    for view in ("compact", "full"):
        page.locator(f'[data-view="{view}"]').click()
        page.locator("#swatches button").first.click()
        page.locator("#drawing").press("Enter")
    drawings = download(page, "#save", "fixture-overrides.json", folder)
    for view in ("compact", "full"):
        key = "R.0." + view
        validate_rows(key, drawings[key])
        assert drawings[key][0][0] == "0"
    page.reload()
    page.locator("#workspace").wait_for()
    page.locator("#file").set_input_files(folder / "fixture-overrides.json")
    page.locator("#save-state").filter(has_text="Imported artwork").wait_for()
    page.locator("#file").set_input_files(folder / "story.json")
    page.locator("#error").filter(has_text="Import failed").wait_for()
    assert download(page, "#save", "fixture-overrides.json", folder) == drawings
    page.get_by_role("link", name="Manual").click()
    page.locator(".cover.open").wait_for()


def check(site, folder):
    errors = []
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticFiles, directory=site.parent)) as server:
        url = f"http://127.0.0.1:{server.server_port}/{site.name}/"
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(reduced_motion="reduce")
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
                page.on("request", lambda r: errors.append(f"{r.method} {r.url}")
                        if r.method != "GET" or not r.url.startswith(url) else None)
                booklet(page, url)
                story(page, folder)
                sprites(page, folder)
                browser.close()
        finally:
            server.shutdown()
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, help="check an existing site instead of building one")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp) / "public/Yook"
        if args.site:
            shutil.copytree(args.site, site)
        else:
            build(site)
        check(site, Path(tmp))
    print("Static site, bilingual booklet and both editor exports verified under /Yook/.")
