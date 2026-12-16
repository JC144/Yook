"""Exercise a browser export, re-import it and compile its cartridge tables."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from localization import ROOT, load_catalog
from story_campaign import compile_story, read
from story_editor import EditorFiles


def storage_only(page, url):
    # No editor or artwork. An old v1 draft with no revision remains
    # recoverable even when a project reload races a new shared edit.
    page.goto(url + "story.json")
    page.evaluate("""async () => {
        const {DraftStore} = await import("./drafts.js");
        const key = "yook.story-editor.v1";
        const old = JSON.stringify({story:1, r:0, l:0});
        localStorage.setItem(key, old);
        const a = new DraftStore(), b = new DraftStore();
        await a.open();
        await b.open();
        b.select(4);
        if (localStorage.getItem(key) !== old) throw Error("Selection wrote a draft");
        await a.save({story:2});
        if (await b.save({story:3}, old)) throw Error("Stale save accepted");
        const copies = b.versions().map(v => b.read(v.id).story).sort();
        if (copies.join() !== "1,3" || (await a.open()).story !== 2)
            throw Error("Lost a version during project reload");
    }""")
    page.close()


def hold_draft_lock(page):
    page.evaluate("""() => new Promise(ready => {
        navigator.locks.request("yook.story-editor.v1", () => new Promise(release => {
            window.releaseDraft = release;
            ready();
        }));
    })""")


def interrupted_drafts(context, url):
    tab, other = context.new_page(), context.new_page()
    tab.on("dialog", lambda dialog: dialog.accept())  # Leave with an outstanding save.
    tab.goto(url)
    tab.locator("#seconds").fill("117")
    tab.locator("#saved").filter(has_text="Saved locally").wait_for()
    other.goto(url)
    other.locator("#workspace").wait_for()

    # Keep the lock in another document across navigation. The reloaded tab
    # must replay the queued edit before opening the shared draft.
    hold_draft_lock(other)
    tab.locator("#seconds").fill("119")
    queued = """async () => (await navigator.locks.query()).pending.some(
        lock => lock.name === "yook.story-editor.v1")"""
    tab.wait_for_function(queued)
    tab.reload()
    tab.wait_for_function(queued)
    other.evaluate("releaseDraft()")
    tab.locator("#workspace").wait_for()
    assert tab.locator("#seconds").input_value() == "119"
    assert tab.evaluate("sessionStorage.getItem('yook.story-editor.v1.pending')") is None

    # Fail the shared write in this document only. The stored revision stays
    # readable and another tab can edit it before this tab retries on reload.
    original = tab.evaluate("localStorage.getItem('yook.story-editor.v1')")
    tab.evaluate("""() => {
        const put = Storage.prototype.setItem;
        Storage.prototype.setItem = function(key, value) {
            if (this === localStorage && key === "yook.story-editor.v1")
                throw new DOMException("Storage full", "QuotaExceededError");
            return put.call(this, key, value);
        };
    }""")
    tab.locator("#seconds").fill("121")
    tab.locator("#saved").filter(has_text="Local save unavailable").wait_for()
    assert "Export" in tab.locator("#notice").inner_text()
    assert other.evaluate("localStorage.getItem('yook.story-editor.v1')") == original
    other.reload()
    other.locator("#workspace").wait_for()
    assert other.locator("#seconds").input_value() == "119"
    other.locator("#seconds").fill("123")
    other.locator("#saved").filter(has_text="Saved locally").wait_for()
    tab.reload()
    tab.locator("#restore-copy").wait_for()
    assert tab.locator("#seconds").input_value() == "123"
    assert tab.locator("#copy-list option").count() == 1
    tab.locator("#restore-copy").click()
    assert tab.locator("#seconds").input_value() == "121"
    tab.locator("#restore-draft").click()
    assert tab.locator("#seconds").input_value() == "123"
    context.close()


def two_tabs(context, url):
    a, b = context.new_page(), context.new_page()
    for tab in (a, b):
        tab.goto(url)
        tab.locator("#workspace").wait_for()
    response = a.request.get(url + "../assets/backgrounds/")
    assert response.status == 404
    a.locator("#seconds").fill("117")
    a.locator("#saved").filter(has_text="Saved locally").wait_for()
    b.locator(".level-row").nth(1).click()
    a.reload()
    a.locator("#workspace").wait_for()
    assert a.locator("#seconds").input_value() == "117"
    b.reload()
    b.locator("#workspace").wait_for()
    assert b.locator("#seconds").input_value() == "125"
    b.locator(".level-row").first.click()
    # Hold the origin lock so both tabs queue writes on the same revision.
    hold_draft_lock(a)
    a.locator("#seconds").fill("119")
    b.locator("#seconds").fill("121")
    a.evaluate("releaseDraft()")
    b.locator("#saved").filter(has_text="Separate copy saved").wait_for()
    b.locator("#open-latest").click()
    b.locator("#restore-copy").wait_for()
    assert b.locator("#seconds").input_value() == "119"
    b.locator("#restore-copy").click()
    b.locator("#restore-draft").wait_for()
    assert b.locator("#seconds").input_value() == "121"
    b.locator("#restore-draft").click()
    assert b.locator("#seconds").input_value() == "119"
    context.close()


def reorder(page, url, folder):
    page.goto(url)
    for selector, label in (('[title="Edit ticket 1"]', "Queue position"),
                            ("#edit-level", "Level position"), ("#restaurant-settings", "Campaign position")):
        page.locator(selector).click()
        page.get_by_label(label).select_option(index=1)
        page.locator("#confirm").click()
    export = folder / "reordered.json"
    for i in range(2):
        with page.expect_download() as downloaded:
            page.locator("#export").click()
        downloaded.value.save_as(export)
        story = read(export)
        levels = story["restaurants"][1]["levels"]
        assert [s["slot"] for s in levels] == [9, 8, 10]
        assert levels[1]["orders"][:2] == ["SIDE_SALAD", "BURGER"]
        if not i:
            original = story
            page.locator("#file").set_input_files(export)
            page.locator("#confirm").click()
    assert original == story


def defaults_and_drafts(page, url):
    page.goto(url)
    page.locator("#workspace").wait_for()
    cases = read(ROOT / "tests/plans.json")
    page.evaluate("""async cases => {
        const {checkStructure, issuesFor, expandStory} = await import("./model.js");
        const rules = await (await fetch("kitchens.json")).json();
        for (const test of cases) {
            const level = {slot:0, seconds:120, twoStars:5, threeStars:3, orders:test.orders ?? ["HOT_PANINI"], layout:test.rows};
            const place = {theme:"food_truck", levels:[level]};
            checkStructure({version:1, restaurants:[place]}, rules);
            if ((!issuesFor(place,level,rules).length) !== test.valid) throw Error(test.name);
        }
        const data = expandStory(await (await fetch("story.json")).json(), rules);
        const truck = data.restaurants[1];
        delete truck.levels[0].floorVariations[60];
        if (truck.layout || truck.levels[1].floorVariations[60] !== "road") throw Error("shared defaults");
    }""", cases)
    page.locator("#seconds").fill("117")
    page.reload()
    page.locator("#workspace").wait_for()
    assert page.locator("#source-change").is_hidden()
    assert page.locator("#seconds").input_value() == "117"
    page.evaluate("""() => {
        const key = "yook.story-editor.v1";
        const draft = JSON.parse(localStorage.getItem(key));
        delete draft.sourceId;
        localStorage.setItem(key, JSON.stringify(draft));
    }""")
    page.reload()
    page.locator("#reload-project").click()
    assert page.locator("#seconds").input_value() == "110"
    page.reload()
    page.locator("#restore-draft").click()
    assert page.locator("#seconds").input_value() == "117"
    page.locator("#keep").click()
    page.route("**/story.json", lambda route: route.fulfill(json={
        "version":1, "restaurants":[{"theme":"food_truck", "levels":[{
            "slot":12, "seconds":93, "threeStars":40, "twoStars":72, "orders":["HOT_PANINI"]}]}]}))
    page.reload()
    page.locator("#source-change").wait_for()
    assert page.locator("#seconds").input_value() == "117"
    page.locator("#keep").click()
    page.reload()
    page.locator("#workspace").wait_for()
    assert page.locator("#source-change").is_hidden()
    assert page.locator("#seconds").input_value() == "117"


def wall_skins(page, url, folder):
    page.goto(url)
    cells = page.locator(".cell")
    def tile(i):
        return cells.nth(i).evaluate("cell => cell.style.getPropertyValue('--tile')")

    page.locator("#workspace").wait_for()
    samples = page.evaluate("""async () => {
        const sheet = new Image();
        sheet.src = "walls.png";
        await sheet.decode();
        const canvas = document.createElement("canvas");
        canvas.width = canvas.height = 16;
        const ctx = canvas.getContext("2d");
        return Object.fromEntries(["Original","Fast-food","Food Truck","Lighthouse","Market Hall"].map(
            (name, row) => [name, Array.from({length: 16}, (_, mask) => {
                ctx.drawImage(sheet, mask*16, row*16, 16, 16, 0, 0, 16, 16);
                return 'url("' + canvas.toDataURL() + '")';
            })]));
    }""")
    # Import the Burger layout without an explicit skin. Its elbow, vertical
    # run and isolated tiles should all use the restaurant's striped walls.
    page.locator("#palette").get_by_role("button", name="Wall", exact=True).click()
    swatches = page.locator("#wall-swatches")
    swatches.get_by_role("button", name="Market Hall", exact=True).click()
    page.locator("#file").set_input_files(ROOT / "story-editor/story.json")
    page.locator("#confirm").click()
    assert swatches.get_by_role("button", name="Fast-food", exact=True).get_attribute("aria-pressed") == "true"
    # Removing a station exposes the drawer directly above it.
    before = [tile(i) for i in (10,20,30)]
    page.locator("#palette").get_by_role("button", name="Floor", exact=True).click()
    cells.nth(20).click()
    assert tile(10) != before[0] and tile(30) == before[2] and tile(20) != before[1]
    page.locator("#undo").click()
    assert [tile(i) for i in (10,20,30)] == before
    # Across the top row, removing the board changes both adjoining supplies.
    before = [tile(i) for i in (1,2,3)]
    cells.nth(2).click()
    assert tile(1) != before[0] and tile(3) != before[2]
    page.locator("#undo").click()
    assert [tile(i) for i in (1,2,3)] == before
    # A wall and a cabinet cover the front of the grill. Floor exposes it.
    backed = tile(20)
    cells.nth(30).click()
    exposed = tile(20)
    assert exposed != backed
    page.locator("#palette").get_by_role("button", name="Wall", exact=True).click()
    swatches.get_by_role("button", name="Lighthouse", exact=True).click()
    cells.nth(30).click()
    assert tile(20) == backed
    page.locator("#undo").click()
    assert tile(20) == exposed
    page.locator("#undo").click()
    burger_walls = {0:6, 5:10, 6:12, 16:5, 26:5, 34:10, 35:10, 36:9, 60:3, 62:10, 63:9}
    for cell, mask in burger_walls.items():
        assert tile(cell) == samples["Fast-food"][mask], (cell, mask)
    page.locator("#palette").get_by_role("button", name="Floor", exact=True).click()
    cells.nth(16).click()  # Erase the middle of the vertical run.
    assert tile(6) == samples["Fast-food"][8] and tile(26) == samples["Fast-food"][4]
    page.locator("#undo").click()
    assert tile(6) == samples["Fast-food"][12] and tile(26) == samples["Fast-food"][5]
    page.locator("#palette").get_by_role("button", name="Wall", exact=True).click()
    swatches.get_by_role("button", name="Original", exact=True).click()
    page.locator("#all-walls").click()
    assert tile(26) == samples["Original"][5]
    page.locator("#undo").click()
    assert tile(26) == samples["Fast-food"][5]

    # Test the native Fast-food board separately from the three Story kitchens.
    page.get_by_role("button", name="New level").click()
    page.get_by_label("Starting layout and service").select_option("theme")
    page.locator("#confirm").click()
    floor_before_skin_change = tile(11)
    floor = tile(11)
    page.locator("#palette").get_by_role("button", name="Wall", exact=True).click()
    def pick(name):
        page.locator("#wall-swatches").get_by_role("button", name=name, exact=True).click()

    for name in ("Fast-food", "Food Truck", "Lighthouse", "Market Hall"):
        pick(name)
        cells.first.click()
        assert tile(0) == samples[name][6] and tile(11) == floor
    page.locator("#all-walls").click()
    assert tile(1) == samples["Market Hall"][10] and tile(11) == floor
    pick("Food Truck")
    cells.first.focus()
    cells.first.press("Enter")
    assert tile(0) == samples["Food Truck"][6]
    page.locator("#undo").click()
    assert tile(0) == samples["Market Hall"][6]
    page.locator("#redo").click()
    page.locator("#palette").get_by_role("button", name="Floor", exact=True).click()
    cells.first.click()
    assert "Floor" in cells.first.get_attribute("aria-label")
    page.locator("#undo").click()
    page.reload()
    page.locator("#workspace").wait_for()
    assert tile(0) == samples["Food Truck"][6] and tile(1) == samples["Market Hall"][10]
    with page.expect_download() as downloaded:
        page.locator("#export").click()
    export = folder / "skinned.json"
    downloaded.value.save_as(export)
    story = read(export)
    level = story["restaurants"][0]["levels"][-1]
    assert level["wallSkin"] == "market" and level["wallSkins"] == {"0":"food_truck"}
    assert "layout" not in level
    header = compile_story(story, read(ROOT / "story-editor/kitchens.json"), load_catalog(), "en")
    assert '"24T4D4L444' in header
    page.locator("#file").set_input_files(export)
    page.locator("#confirm").click()
    page.locator(".level-row").last.click()
    assert tile(0) == samples["Food Truck"][6] and tile(11) == floor
    page.locator("#palette").get_by_role("button", name="Wall", exact=True).click()
    pick("Original")
    page.locator("#all-walls").click()
    assert tile(11) == floor_before_skin_change
    assert swatches.get_by_role("button", name="Original", exact=True).get_attribute("aria-pressed") == "true"
    level["wallSkins"]["11"] = "market"  # This is a floor tile.
    export.write_text(json.dumps(story), encoding="utf-8")
    page.locator("#file").set_input_files(export)
    page.locator("#notice").filter(has_text="Invalid wall skin").wait_for()
    try:
        compile_story(story, read(ROOT / "story-editor/kitchens.json"), load_catalog(), "fr")
    except ValueError as error:
        assert "wall skin at cell 11" in str(error)
    else:
        raise AssertionError("ROM compiler accepted a skin on a floor tile")

    page.get_by_role("button", name="New level").click()
    page.get_by_label("Starting layout and service").select_option("blank")
    page.locator("#confirm").click()
    def brush(name):
        page.locator("#palette").get_by_role("button", name=name, exact=True).click()
    def expect(indices, masks, skin="Fast-food"):
        assert [tile(i) for i in indices] == [samples[skin][m] for m in masks]

    brush("Wall")
    pick("Fast-food")
    for i in (0, 10, 20):
        cells.nth(i).click()
    expect([0,10,20], [4,5,1])
    brush("Floor")
    cells.nth(10).click()
    expect([0,20], [0,0])
    page.locator("#undo").click()
    expect([0,10,20], [4,5,1])
    brush("Wall")
    pick("Market Hall")
    cells.nth(10).click()
    for i in (1,11):
        cells.nth(i).click()
    expect([0,20], [6,1])
    expect([1,10,11], [12,7,9], "Market Hall")
    brush("Floor")
    cells.nth(20).click()
    expect([10], [3], "Market Hall")  # 2 x 2 square
    brush("Serving window")
    cells.nth(11).click()
    expect([0], [6])
    expect([1,10], [12,3], "Market Hall")  # The station fills the corner.
    brush("Wall")
    pick("Original")
    cells.nth(9).click()
    expect([9], [0], "Original")  # Never wrap to the next row.
    page.reload()
    page.locator("#workspace").wait_for()
    expect([0], [6])
    expect([9], [0], "Original")

    page.locator("#groups").get_by_role("button", name="Equipment").click()
    brush("Grill")
    cells.nth(58).click()
    isolated = tile(58)
    page.locator("#groups").get_by_role("button", name="Kitchen").click()
    brush("Chef start")
    cells.nth(68).click()
    assert tile(58) == isolated
    brush("Wall")
    cells.nth(69).click()  # A diagonal contact leaves the drawer exposed.
    assert tile(58) == isolated
    cells.nth(68).click()
    assert tile(58) != isolated
    page.locator("#groups").get_by_role("button", name="Equipment").click()
    brush("Grill")
    cells.nth(64).click()  # The bottom map edge also exposes the drawer.
    assert tile(64) == isolated


def appearance(page, url, folder):
    page.goto(url)
    page.locator("#workspace").wait_for()
    cells = page.locator(".cell")
    def tile(i):
        return cells.nth(i).evaluate("cell => cell.style.getPropertyValue('--tile')")
    def brush(name):
        page.locator("#palette").get_by_role("button", name=name, exact=True).click()

    grill, tomato, floor = (tile(i) for i in (20, 1, 11))
    # A wall below the salad counter hides the drawer but keeps the finish.
    brush("Wall")
    cells.nth(14).click()
    salad = tile(4)
    page.get_by_label("Cabinets", exact=True).select_option("lighthouse")
    assert tile(20) == grill and tile(1) != tomato and tile(11) == floor
    assert tile(4) != salad
    brush("Floor")
    cells.nth(14).click()
    page.get_by_label("Floor", exact=True).select_option("lighthouse")
    assert tile(11) != floor
    brush("Floor")
    page.locator("#detail-brush").select_option("repair")
    cells.nth(11).click()
    repaired = tile(11)
    assert tile(12) != repaired
    page.locator("#detail-brush").select_option("road")
    cells.nth(13).click()
    road = tile(13)
    assert road not in (repaired, tile(12))
    brush("Chef start")
    cells.nth(11).click()
    assert tile(11) == repaired
    cells.nth(23).click()
    assert tile(11) == repaired
    brush("Wall")
    page.locator("#detail-brush").select_option("porthole")
    cells.nth(0).click()
    decorated = tile(0)
    page.locator("#undo").click()
    assert tile(0) != decorated
    page.locator("#redo").click()
    with page.expect_download() as downloaded:
        page.locator("#export").click()
    export = folder / "appearance.json"
    downloaded.value.save_as(export)
    story = read(export)
    level = story["restaurants"][0]["levels"][0]
    assert level["floorVariations"] == {"11": "repair", "13": "road"} and level["wallVariations"] == {"0": "porthole"}
    assert level["cabinetSkin"] == level["floorSkin"] == "lighthouse"
    compile_story(story, read(ROOT / "story-editor/kitchens.json"), load_catalog(), "fr")
    page.locator("#file").set_input_files(export)
    page.locator("#confirm").click()
    assert tile(0) == decorated and tile(11) == repaired and tile(13) == road
    # Fixtures clear scenery when painted over it.
    brush("Trash bin")
    cells.nth(11).click()
    brush("Floor")
    page.locator("#detail-brush").select_option("")
    cells.nth(11).click()
    assert tile(11) == tile(12)


def round_trip(page, url, folder):
    page.goto(url)
    page.locator("#new-restaurant").click()
    page.get_by_label("English name").fill("Dock cafe")
    page.get_by_label("French name").fill("Café du quai")
    page.get_by_label("Kitchen template").select_option("food_truck")
    page.locator("#confirm").click()
    page.locator(".cell").first.click()  # Replace the north-west wall with floor.
    page.get_by_role("button", name="New level").click()
    page.get_by_label("Starting layout and service").select_option("copy")
    page.locator("#confirm").click()
    page.locator("#seconds").fill("143")
    page.reload()
    page.locator("#workspace").wait_for()
    assert page.locator("#seconds").input_value() == "143"

    with page.expect_download() as downloaded:
        page.locator("#export").click()
    export = folder / "story.json"
    downloaded.value.save_as(export)
    story = read(export)
    restaurant = story["restaurants"][-1]
    original, copied = restaurant["levels"]
    assert restaurant["name"]["fr"] == "Café du quai"
    assert original["slot"] != copied["slot"]
    assert original["layout"] == copied["layout"] and copied["layout"][0] == ".#########"
    assert copied["seconds"] == 143 and original["seconds"] == 120
    for lang in ("fr", "en"):
        tables = compile_story(story, read(ROOT / "story-editor/kitchens.json"), load_catalog(), lang)
        assert "#define STORY_LEVELS 14" in tables and "story_plan_0" in tables

    page.locator("#file").set_input_files(export)
    page.locator("#confirm").click()
    page.get_by_role("button", name="Dock cafe").click()
    page.locator(".level-row").nth(1).click()
    assert page.locator("#seconds").input_value() == "143"
    page.locator(".cell").nth(21).click()  # Remove the panini supply.
    page.locator("#export").click()
    assert "Cold paninis" in page.locator("#notice").inner_text()
    page.locator("#undo").click()
    assert page.locator("#problems").is_hidden()

    page.get_by_role("button", name="New level").click()
    page.get_by_label("Starting layout and service").select_option("blank")
    page.locator("#confirm").click()
    assert "Add at least one ticket" in page.locator("#problems").inner_text()
    for group, brush, cell in [("Kitchen", "Serving window", 24), ("Equipment", "Panini press", 33),
                               ("Supplies", "Cold paninis", 35)]:
        page.locator("#groups").get_by_role("button", name=group, exact=True).click()
        page.locator("#palette").get_by_role("button", name=brush, exact=True).click()
        page.locator(".cell").nth(cell).click()
    page.locator("#add-ticket").click()
    page.get_by_label("Dish", exact=True).select_option("HOT_PANINI")
    page.locator("#confirm").click()
    assert page.locator("#problems").is_hidden()
    with page.expect_download() as downloaded:
        page.locator("#export").click()
    downloaded.value.save_as(export)
    compile_story(read(export), read(ROOT / "story-editor/kitchens.json"), load_catalog(), "en")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="installed Chromium browser channel, e.g. msedge")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(EditorFiles, directory=ROOT)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
                browser = pw.chromium.launch(channel=args.channel)
                url = f"http://127.0.0.1:{server.server_port}/story-editor/"
                storage_only(browser.new_page(), url)
                interrupted_drafts(browser.new_context(), url)
                two_tabs(browser.new_context(), url)
                reorder(browser.new_page(), url, Path(tmp))
                round_trip(browser.new_page(), url, Path(tmp))
                wall_skins(browser.new_page(), url, Path(tmp))
                appearance(browser.new_page(), url, Path(tmp))
                defaults_and_drafts(browser.new_page(), url)
                browser.close()
        finally:
            server.shutdown()
    print("Story editor export, re-import, validation and bilingual campaign tables verified.")
