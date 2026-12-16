"""Paint in the browser, save to a temporary project and verify the generated atlas."""
import argparse
from base64 import b64decode
from functools import partial
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
import story_editor
from build_roms import ROOT, build, compiler, copy_sources
from fixture_art import OVERRIDES


def history_and_fill(page, url, project):
    page.goto(url)
    page.locator("#workspace").wait_for()
    drawing = page.locator("#drawing")
    # Exercise many changes in two frames, including a retained redo.
    for index in (0, 1):
        page.locator("#frames button").nth(index).click()
        drawing.evaluate("""canvas => {
            const shades = document.querySelectorAll('#swatches button');
            for (let i = 0; i < 160; i++) {
                shades[i % 2].click();
                canvas.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter'}));
            }
        }""")
        page.locator("#undo").click()
    page.locator("#frames button").first.click()
    steps = page.evaluate("""() => {
        const undo = document.querySelector('#undo');
        let count = 0;
        while (!undo.disabled && count < 201) { undo.click(); count++; }
        return count;
    }""")
    assert 38 <= steps <= 41, steps
    page.locator("#frames button").nth(1).click()
    page.locator("#restore").click()
    page.locator("#frames button").first.click()
    page.locator("#restore").evaluate("b => b.click()")
    page.locator('[data-tool="fill"]').click()
    rows = page.request.get(url + "../../../api/fixtures").json()["fixtures"]["R"]["frames"][0]["compact"]
    for x, y in ((0, 0), (15, len(rows)-1)):
        target = rows[y][x]
        color = (int(target) + 1) % 4
        page.locator("#swatches button").nth(color).click()
        box = drawing.bounding_box()
        drawing.click(position={"x": (x+.5)*box["width"]/16, "y": (y+.5)*box["height"]/len(rows)})
        page.locator("#undo").click()
        assert page.locator("#save").is_disabled()
        page.locator("#redo").click()
        page.locator("#save").click()
        page.locator("#save-state").filter(has_text="All changes saved").wait_for()
        filled = json.loads((project / OVERRIDES).read_text())["R.0.compact"]
        expected = [list(row) for row in rows]
        todo = [(x, y)]
        while todo:
            i, j = todo.pop()
            if 0 <= i < 16 and 0 <= j < len(rows) and expected[j][i] == target:
                expected[j][i] = str(color)
                todo.extend([(i-1,j), (i+1,j), (i,j-1), (i,j+1)])
        assert filled == ["".join(row) for row in expected]
        page.locator("#undo").click()
        page.locator("#save").click()
        page.locator("#save-state").filter(has_text="All changes saved").wait_for()
    page.close()


def round_trip(page, url, project):
    page.goto(url)
    page.locator("#workspace").wait_for()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    assert page.locator(".asset").count() == 21
    expected = {}

    # The cabinet color is editable and visible even without a drawer.
    page.locator('.asset[data-code="S"]').click()
    page.locator('[data-view="full"]').click()
    for stage in (0, 1):
        page.locator("#frames button").nth(stage).click()
        assert page.locator("#swatches button").nth(2).is_enabled()
        for skin, rgb in (("fast_food", [255,232,177]), ("market", [181,204,129])):
            page.locator("#skin").select_option(skin)
            color = page.locator("#preview").evaluate(
                "c => [...c.getContext('2d').getImageData(1, 0, 1, 1).data].slice(0, 3)")
            assert color == rgb, (stage, skin, color)

    def paint(c, stage, view, x, y):
        page.locator(f'.asset[data-code="{c}"]').click()
        page.locator(f'[data-view="{view}"]').click()
        page.locator("#frames button").nth(stage).click()
        art = page.request.get(url + "../../../api/fixtures").json()["fixtures"][c]["frames"][stage]
        rows = list(art[view])
        color = (int(rows[y][x]) + 1) % 4
        page.locator("#swatches button").nth(color).click()
        drawing = page.locator("#drawing")
        box = drawing.bounding_box()
        drawing.click(position={"x": (x + .5) * box["width"] / 16, "y": (y + .5) * box["height"] / len(rows)})
        rows[y] = rows[y][:x] + str(color) + rows[y][x+1:]
        expected[f"{c}.{stage}.{view}"] = rows
        return art["palette"][color]

    # Two perspectives and a non-idle frame exercise both cartridge banks.
    tomato = paint("T", 0, "compact", 6, 10)
    page.locator("#undo").click()
    assert page.locator("#save").is_disabled()
    page.locator("#redo").click()
    shelf = paint("J", 0, "full", 6, 3)  # Leave I intact in the same Fast-food kitchen.
    grill = paint("R", 0, "full", 6, 3)
    hot = paint("R", 3, "full", 6, 3)
    page.locator("#save").click()
    page.wait_for_function("document.querySelector('#save-state').textContent === 'All changes saved'")
    assert json.loads((project / OVERRIDES).read_text()) == expected

    page.reload()
    page.locator("#workspace").wait_for()
    page.locator('[data-view="full"]').click()
    page.locator("#frames button").nth(3).click()
    assert page.locator("#restore").is_enabled()
    page.locator("#restore").click()
    # Fail the final rename after the complete replacement has been staged.
    path = project / OVERRIDES
    before = path.read_bytes()
    with patch.object(Path, "replace", autospec=True, side_effect=PermissionError("File locked")) as replace:
        page.locator("#save").click()
        page.locator("#error").filter(has_text="File locked").wait_for()
        replace.assert_called_once_with(path.with_suffix(".pending"), path)
    assert path.read_bytes() == before
    assert not path.with_suffix(".pending").exists()
    assert page.locator("#save").is_enabled()
    page.locator("#save").click()
    page.wait_for_function("document.querySelector('#save-state').textContent === 'All changes saved'")
    assert json.loads(path.read_text()) == {key: value for key, value in expected.items() if key != "R.3.full"}
    page.locator("#undo").click()
    page.locator("#save").click()
    page.wait_for_function("document.querySelector('#save-state').textContent === 'All changes saved'")
    assert json.loads((project / OVERRIDES).read_text()) == expected

    # A stale tab and an invalid row must both leave the previous batch intact.
    stale = {"R.3.full": {"before": None, "after": expected["R.0.full"]}}
    api = url.split("/story-editor/")[0]
    headers = {"Origin": api}
    response = page.request.post(api + "/api/fixtures", headers=headers, data=stale)
    assert response.status == 409
    stale["R.3.full"]["after"] = ["0" * 17] * 16
    response = page.request.post(api + "/api/fixtures", headers=headers, data=stale)
    assert response.status == 400
    assert json.loads((project / OVERRIDES).read_text()) == expected
    assert not errors, errors
    return [("J", 0, 4, 3, shelf), ("T", 0, 0, 10, tomato), ("R", 0, 4, 3, grill), ("R", 3, 4, 3, hot)]


def check_atlas(project, samples):
    frames = json.loads((project / "story-editor/fixture-frames.json").read_text())["frames"]
    with Image.open(project / "story-editor/worktops.png") as atlas:
        for code, stage, south, y, color in samples:
            for sides in (0, 2, 8, 10):
                xy = ((sides + south) * 16 + 6, (frames[code][0] + stage) * 16 + y)
                assert atlas.getpixel(xy) == tuple(bytes.fromhex(color)), (code, stage, xy)


def native_previews(page, url, project):
    # Use the same undecorated quay in both scenes. Market Hall replaces
    # three portholes with a tile from below the visible background.
    path = project / "story-editor/story.json"
    story = json.loads(path.read_text(encoding="utf-8"))
    lighthouse, market = story["restaurants"][2:]
    lighthouse.update(wallSkin="original", wallVariations={})
    market.pop("layout")
    market.update(wallSkin="original", levels=[dict(lighthouse["levels"][0], slot=4)])
    path.write_text(json.dumps(story), encoding="utf-8")
    rules = json.loads((project / "story-editor/kitchens.json").read_text(encoding="utf-8"))
    plan = "".join(rules["plans"]["quay"])
    page.goto(url)
    previews = {}
    for index in (2, 3):
        page.locator(".restaurant-row").nth(index).click()
        tiles = page.locator(".cell").evaluate_all("""cells => cells.map(cell =>
            cell.style.getPropertyValue("--tile").match(/base64,([A-Za-z0-9+/=]+)/)[1])""")
        walls = {}
        for i, code in enumerate(plan):
            if code == "#":
                with Image.open(BytesIO(b64decode(tiles[i]))) as tile:
                    # PyBoy displays five bits per channel.
                    walls[i] = tile.convert("RGB").point(lambda c: c & 248).tobytes()
        previews[index] = walls
    assert {i for i in previews[2] if previews[2][i] != previews[3][i]} == {62, 65, 68}
    return previews


def check_rom(rom, project, previews):
    from rom_support import LEGACY_SAVE, Pad, main_menu
    from story_campaign import expanded_levels
    from check_wall_links import check_cabinets
    story = json.loads((project / "story-editor/story.json").read_text())
    rows = expanded_levels(story["restaurants"][0])[0]["layout"]
    for index in (0, *previews):
        pad = Pad(rom, save=BytesIO(LEGACY_SAVE) if index else None)
        try:
            main_menu(pad)
            pad.tap("a")
            for _ in range(index):
                pad.tap("right")
            pad.tap("a")
            pad.tap("a")
            pad.frames(60)
            if index == 0:
                with Image.open(project / "story-editor/worktops.png") as sheet:
                    check_cabinets(pad, sheet, rows, "fast_food")
                continue
            for i, expected in previews[index].items():
                x, y = i % 10 * 16, i // 10 * 16
                assert pad.snap((x, y, x+16, y+16)) == expected, (rom, index, i)
        finally:
            pad.gb.stop(False)
    print(f"{rom.name}: original Lighthouse and Market Hall walls match the browser preview.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", action="store_true", help="also compile and inspect both cartridges in PyBoy")
    parser.add_argument("--channel", help="installed Chromium browser channel")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        project = work / "en"
        copy_sources(project, ROOT / "story-editor/story.json")
        shutil.copytree(ROOT / "story-editor", project / "story-editor", dirs_exist_ok=True)
        (project / OVERRIDES).write_text("{}\n")
        handler = partial(story_editor.EditorFiles, directory=project)
        with patch.object(story_editor, "ROOT", project), story_editor.EditorServer(("127.0.0.1", 0), handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel=args.channel)
                    url = f"http://127.0.0.1:{server.server_port}/story-editor/sprites/"
                    history_and_fill(browser.new_page(), url, project)
                    samples = round_trip(browser.new_page(), url, project)
                    if args.rom:
                        previews = native_previews(browser.new_page(), url + "../", project)
                    browser.close()
            finally:
                server.shutdown()
        if args.rom:
            shutil.copytree(project, work / "fr")
            for lang in ("en", "fr"):
                rom = build(lang, work, compiler(None), previews=True)
                check_atlas(work / lang, samples)
                check_rom(rom, work / lang, previews)
        else:
            subprocess.run([sys.executable, project / ".tools/draw_art.py", "--graphics-only"], check=True)
            check_atlas(project, samples)
    print("Fixture sprite edits verified.")
