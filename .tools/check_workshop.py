"""Exercise the cartridge editor, its shared campaign records and mixed services with the D-pad."""
import argparse
import json
from io import BytesIO
from pathlib import Path

from PIL import Image
from menu_art import TOOLS
from restaurant_art import layout
from rom_support import (CARD_STARS_Y, COMPLETE_SAVE, HUD_TEXT_Y, POSTS, RESULT_PLATES_Y, ROOT,
                         Editor, Pad, arrows, battery_after, kitchen, main_menu, medals, play,
                         prepare_order, preview_recipes, revision, transition_frames, truck_data, workshop_save)


def test_plan_previews(rom):
    p = Editor(rom)
    tool, cell = (8,120,24,136), (88,120,104,136)
    try:
        p.boot()
        p.expect_title(p.text("editor.create"))
        p.keys("a","a","a")
        p.expect_plan_label(1,"tool.chef")
        # Tile uploads should be hidden by the same paper as menu transitions.
        for button in ("select","a"):
            before = p.gb.screen.image.convert("RGB").tobytes()
            frames = transition_frames(p,button,32)
            after = frames[-1].tobytes()
            assert before != after
            for frame in frames:
                assert frame.getcolors(1) or frame.tobytes() in (before,after)

        # Compare both previews with the actual uncovered 16 x 16 tile.
        for i, (_, key) in enumerate(TOOLS):
            if i:
                p.keys("select","down","a")
            p.expect_plan_label(0,"tool."+key)
            preview = p.snap(tool)
            p.keys("a")
            p.expect_plan_label(1,"tool."+key)
            assert preview == p.snap(cell), (key,"selected cell")
            p.keys("right")
            p.expect_plan_label(1,"tool.floor")
            assert preview == p.snap((64,80,80,96)), (key,"placed artwork")
            p.keys("left")

        # Moving the iron one cell north removes the cabinet below it.
        # The tool must already show the drawer before placement.
        p.keys("up")
        before = p.snap(cell)
        p.keys("a")
        assert p.snap(cell) == p.snap(tool) == preview
        p.keys("select","select")
        assert p.snap(cell) == before and p.snap(tool) == preview
        p.expect_plan_label(1,"tool.floor")

        # A floor pattern can change without changing the tool or cell name.
        p.keys("select","left","left","left","start","down","down","down","down","right","a","a")
        patterned = p.snap(tool)
        assert patterned != before == p.snap(cell)
        p.keys("a")
        assert p.snap(cell) == patterned
        p.keys("select","select")
        assert p.snap(cell) == before
    finally:
        p.gb.stop(False)
    print("Both plan columns match all 24 tools, placement, movement, undo and painted floors.")


def test_soup_animation(rom):
    lighthouse = Pad(rom, save=BytesIO(COMPLETE_SAVE.read_bytes()))
    editor = Editor(rom)
    try:
        lighthouse.start()
        editor.boot()
        editor.keys("a","down","a","a")  # Open the lighthouse template's plan.
        editor.cx, editor.cy, editor.brush = 4, 5, 0
        editor.paint("M",7,2)
        editor.keys("start")
        editor.frames(45)
        editor.posts = dict(POSTS, pot=((6,2),"right"))
        editor.floor = list(editor.floor)
        editor.floor[2] = ".......M.G"

        original, moved = (0,32,16,48), (112,32,128,48)
        idle = editor.snap(moved)
        # The lighthouse pot is backed by a wall. The relocated pot has a
        # drawer. Compare each perspective to its own art at the same stage.
        index = json.loads((ROOT / "story-editor/fixture-frames.json").read_text())
        first, count = index["frames"]["M"]
        expected = set()
        with Image.open(ROOT / "story-editor/worktops.png") as atlas:
            row = index["drawers"]["lighthouse"] * 16
            drawer = atlas.crop((0, row, 16, row+4))
            for stage in range(count):
                top = (first+stage)*16
                compact = atlas.crop((0, top, 16, top+16))
                compact.paste(drawer, (0, 12))
                full = atlas.crop((64, top, 80, top+16))
                expected.add(tuple(image.point(lambda c: c & 248).tobytes() for image in (full, compact)))
        seen = set()
        def compare_pots():
            pair = lighthouse.snap(original), editor.snap(moved)
            assert pair in expected, "Pot colors or cooking stage differ from the fixture atlas"
            seen.add(pair)
        compare_pots()
        for pad in (lighthouse, editor):
            pad.start_soup()
        # Compare the pot through bubbling, both steam speeds and burning.
        for frame in range(1200):
            compare_pots()
            lighthouse.frames(1)
            editor.frames(1)
        assert seen == expected
        assert editor.snap(moved) != idle
        editor.tap("a")  # Clean the burnt pot, then cook and collect a fresh batch.
        assert editor.snap(moved) == idle
        editor.start_soup()
        editor.frames(480)
        editor.collect_soup()
        assert editor.snap(moved) == idle
    finally:
        editor.gb.stop(False)
        lighthouse.gb.stop(False)
    print("Relocated workshop pot matches the lighthouse throughout cooking and cleanup.")


def test_grill_animation(rom):
    # Compare all three Story kitchens with the exposed grill in the editor template.
    grill = (0,32,16,48)
    cycles = []
    for level in (1, 2, 3, None):
        p = Editor(rom) if level is None else Pad(rom)
        try:
            if level is None:
                p.boot()
                p.keys("a","down","down","a","a")  # Fast-food template's plan.
                p.cx, p.cy, p.brush = 4, 5, 0
                backed = p.snap(grill)
                p.paint(".",0,3)
                exposed = p.snap(grill)
                assert exposed != backed
                p.keys("select","select")  # Undo the floor, then paint it again.
                assert p.snap(grill) == backed
                p.keys("a")
                assert p.snap(grill) == exposed
                p.keys("start")
                p.floor = layout("fast_food")
                p.floor[3] = "." + p.floor[3][1:]
                p.posts = dict(POSTS, steak=((1,1),"left"))
            else:
                main_menu(p)
                p.tap("a")
                p.tap("a")
                for _ in range(level-1): p.tap("right")
                p.tap("a")
                kitchen(p, "B")
            p.frames(45)
            if level == 1:
                kitchen_view = p.snap((0,0,160,112))
            elif level is not None:
                assert p.snap((0,0,160,112)) == kitchen_view, ("Fast-food", level)
            idle = p.snap(grill)
            p.take("steak")
            p.take("pot")
            frames = [idle]
            elapsed = 0
            # Two searing frames, two ready frames, two smoke frames, then charcoal.
            for tick in (10,26,380,396,915,923,1090):
                p.frames(tick - elapsed)
                frames.append(p.snap(grill))
                elapsed = tick
            assert len(set(frames)) == 8
            cycles.append([Image.frombytes("RGB",(16,16),f) for f in frames])
            p.tap("a")
            assert p.snap(grill) == idle
            p.take("steak")
            p.take("pot")
            p.frames(365)
            p.tap("a")
            assert p.snap(grill) == idle
        finally:
            p.gb.stop(False)
    symbol, base = (0,0,16,12), (0,12,16,16)
    for first, second, third, exposed in zip(*cycles):
        assert first.tobytes() == second.tobytes() == third.tobytes()
        assert first.crop(symbol).tobytes() != exposed.crop(symbol).tobytes()
        assert exposed.crop(base).tobytes() == cycles[-1][0].crop(base).tobytes()
        assert first.crop(base).tobytes() != exposed.crop(base).tobytes()
    print("All eight grill frames play in both the full-tile and drawer views.")


def test_workshop(rom):
    p = Editor(rom)
    p.boot()
    p.keys("a","down","a")  # New kitchen, lighthouse template
    default_name = p.text("editor.default_name", n=1)
    p.expect(None,1,default_name)
    p.expect(2,16,p.text("editor.publish"))
    p.keys("a")
    p.cx,p.cy,p.brush = 4,5,0
    original = p.snap((0,0,160,112))
    p.paint("#",8,2)  # Seal the only face of the pass.
    p.keys("start")
    p.expect(None,13,p.text("editor.blocked"))
    p.keys("a")
    p.expect_plan_label(0,"tool.pass")
    p.keys("select","select")  # Undo the wall, including the validation cursor jump.
    p.cx,p.cy,p.brush = 8,2,3
    p.keys("left","left","left","left","down","down","down")
    p.cx,p.cy = 4,5
    assert original == p.snap((0,0,160,112))

    # One physical kitchen with all six recipes and four independent appliances.
    for code,x,y in [("N",3,0),("R",5,0),("K",7,0),("U",8,0),("L",9,1),
                     ("P",1,6),("H",2,6),("F",3,6),("V",4,6),("W",5,6)]:
        p.paint(code,x,y)
    p.keys("b","down","a")  # Recipes
    p.keys("select")
    p.expect(16,5,p.text("answer.yes"))
    p.keys("b","down","down","a","down","a","down","a","down","a","b")
    p.keys("down","a","down","down")
    for i in range(2,6):
        p.keys("a",*(["down"]*i),"a","down")
    p.keys("up","left","right")  # Move a ticket both ways.
    p.expect(4,12,p.text("recipe.waffle.name").upper())
    p.keys("down","a","a","select")  # Add and remove a duplicate.
    p.keys("b","down","a",*(["right"]*12),"b")
    p.keys("down","a","down","a")  # Rename CUISINE 1 to DUISINE 1.
    alphabet = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    edited_name = alphabet[(alphabet.index(default_name[0])+1) % len(alphabet)] + default_name[1:]
    p.expect(None,1,edited_name)
    p.keys("down","a")  # Test the draft.
    p.frames(45)
    assert p.clock() in (179,180)
    floor = ["##TNDRCKU#","B........L","M........G","#...IJ...#",
             "S........X","A...@....#","#PHFVW####"]
    p.floor,p.position = floor,(4,5)
    p.posts = dict(POSTS, bun=((3,1),"up"),steak=((7,1),"up"),burger=((8,1),"up"),
                   lettuce=((8,1),"right"),cold=((1,5),"down"),press=((2,5),"down"),
                   mix=((3,5),"down"),iron=((5,5),"down"))
    for i,dish in enumerate("SLBVPW"):
        if dish=="B": p.posts["pot"]=((5,1),"up")
        if dish=="W": p.posts["board"]=((4,5),"down")
        prepare_order(p,dish)
        p.take("pass")
        p.frames(35)
        if i<5: assert p.number(64,HUD_TEXT_Y)==i+1
    assert p.number(112,RESULT_PLATES_Y)==6
    assert p.gb.screen.image.crop((0,128,160,144)).getcolors(1)
    p.keys("a")
    p.frames(35)
    p.expect(1,15,p.text("editor.last_test"))
    p.keys("b","down","down","down","a")  # Publish.
    p.expect(None,2,p.text("editor.published"))
    medals(p,CARD_STARS_Y,0)

    # A shorter published service earns a record reachable from both entry points.
    p.keys("a","down","a","down","down","a")
    for _ in range(4): p.keys("select")
    p.keys("down","select","b")  # Only panini remains.
    p.keys("down","down","down","down","a")
    p.keys("b","left","left","a",*(["right"]*4))
    p.expect_title(p.text("restaurant.mine"))
    arrows(p,True,False)
    restaurant_card = p.gb.screen.image.tobytes()
    p.keys("a")
    p.expect(None,1,p.text("restaurant.mine"))
    p.expect_title(edited_name)
    p.expect(None,15,p.text("stats.dish", n=1)+"  3:00")
    medals(p,CARD_STARS_Y,0)
    p.keys("select","b")
    p.expect_title(edited_name)
    p.keys("b")
    assert p.gb.screen.image.tobytes() == restaurant_card
    p.keys("a")
    p.keys("a")
    p.frames(40)
    p.position=(4,5)
    prepare_order(p,"P")
    p.take("pass")
    p.frames(35)
    assert p.number(112,RESULT_PLATES_Y)==1
    p.keys("b")
    p.frames(30)
    medals(p,CARD_STARS_Y,3)
    p=Editor(rom, save=battery_after(p))
    p.boot()
    medals(p,CARD_STARS_Y,3)
    p.keys("a","down","down","a","b")  # Duplicate into a separate draft.
    p.expect(None,2,p.text("editor.draft"))
    medals(p,CARD_STARS_Y,0)
    p.keys("a","down","down","down","a","left","b","b","right")
    medals(p,CARD_STARS_Y,3)
    # Reset built-in medals. Custom levels and their stars survive.
    p.keys("b","right")
    p.expect_title(p.text("menu.settings"))
    p.keys("a")
    p.expect(None,1,p.text("menu.settings"))
    p.expect_title(p.text("settings.music"))
    p.keys("right")
    p.expect(None,13,p.text("settings.all_data"))
    p.keys("a","right","a","b","left","a","right")
    medals(p,CARD_STARS_Y,3)
    p.keys("left","a","down","a",*(["down"]*6),"a")  # Publish the reordered copy.
    p.keys("b","left","left","a",*(["right"]*4),"a")
    medals(p,CARD_STARS_Y,0)
    arrows(p,False,True)
    p.keys("right")
    medals(p,CARD_STARS_Y,3)
    arrows(p,True,False)
    p.keys("b","b","right","right","a","right","a","down","a","a","a")
    p.keys("select","select","b","b")  # Undo restoring a rated, published plan.
    p.expect(None,2,p.text("editor.published"))
    medals(p,CARD_STARS_Y,3)
    p.keys("a","down","a","down","down","down","a","left","b","b")
    p.expect(None,2,p.text("editor.draft"))
    medals(p,CARD_STARS_Y,0)
    p.gb.stop(False)
    print("Editor, validation, undo, six mixed recipes, test timing, publication, shared stars, copy, order and cold boot verified.")


def test_ticket_swap(rom):
    for orders, expected in (((16,16), 3), ((16,19), 0)):
        original = workshop_save(revision(truck_data(orders=orders, stars=3), 9))
        p = Editor(rom, save=original)
        p.boot()
        medals(p, CARD_STARS_Y, 3)
        p.keys("a","down","a","down","down","a")
        arrow = p.snap((8,56,16,64))
        p.keys("right")
        assert p.snap((8,64,16,72)) == arrow
        p.keys("b","b")
        medals(p, CARD_STARS_Y, expected)
        battery = battery_after(p)
        assert (battery.getvalue() == original.getvalue()) == bool(expected)
        p = Editor(rom, save=battery)
        try:
            p.boot()
            p.expect(None, 2, p.text("editor.published" if expected else "editor.draft"))
            medals(p, CARD_STARS_Y, expected)
        finally:
            p.gb.stop(False)
    print("Moving identical tickets preserves publication, stars and battery. Different tickets reset them.")


def test_plans(rom):
    dishes = {"SOUP": 5, "SALAD": 6, "BURGER": 13, "SIDE_SALAD": 14, "HOT_PANINI": 16, "WAFFLE": 19}
    for case in json.loads((ROOT / "tests/plans.json").read_text()):
        orders = [dishes[dish] for dish in case.get("orders", ["HOT_PANINI"])]
        data = truck_data(rows=case["rows"], orders=orders, stars=3)
        data[9+95] = 63
        p = Editor(rom, save=workshop_save(revision(data, 1)))
        try:
            p.boot()
            if len(set(orders)) == 6:
                p.keys("b", "left", "left", "a", *(["right"]*4), "a")
                p.expect_title("TRUCK")
                preview_recipes(p, "SLBVPW")
                p.keys("b", "b", "right", "right", "a")
            p.keys("a","a")
            p.frames(45)
            if case["valid"]:
                assert p.clock() == 120, case
            else:
                p.expect(None, 1, p.text("editor.incomplete"))
        finally:
            p.gb.stop(False)
    print("Shared valid and unfinished kitchen corpus verified on cartridge.")


def legacy_quay(name):
    # Frozen v1 library with one published, rated kitchen in physical slot 3.
    data = bytearray(9 + 8*98)
    data[:2] = bytes([1, 3])
    start = 9+3*98
    data[start:start+98] = (name.encode().ljust(13,b"\0") + "".join(layout("quay")).encode() +
                            bytes([120,80,100,2,5,6,0,0,0,0,0,0,3,1,3]))
    return data


def test_revision_times(rom):
    for version, base, slot in ((1, 0x100, 9+3*98), (2, 0x900, 9)):
        def library(name):
            return legacy_quay(name) if version == 1 else truck_data(name=name, stars=3)

        old = revision(library("OLD"), 3, version)
        for times, expected in [
                ((120, 0, 100), "OLD"), ((120, 80, 0), "OLD"),
                ((120, 81, 80), "OLD"), ((120, 80, 121), "OLD"),
                ((120, 121, 121), "OLD"), ((120, 90, 90), "NEW"),
                ((1, 1, 1), "NEW"), ((255, 251, 255), "NEW")]:
            data = library("NEW")
            data[slot+83:slot+86] = bytes(times)
            pair = old + revision(data, 4, version)
            save = bytearray(32768)
            save[base:base+len(pair)] = pair
            p = Editor(rom, save=BytesIO(save))
            try:
                p.boot()
                p.expect_title(expected)
            except AssertionError as error:
                raise AssertionError((version, times, expected)) from error
            finally:
                p.gb.stop(False)
    print("Both workshop formats reject invalid thresholds and accept equal and off-slider times.")


def test_revisions(rom):
    old = revision(truck_data(name="OLD", stars=2), 255)
    new = revision(truck_data(name="NEW", stars=3), 0)
    for records, expected in (((old, new), "NEW"), ((new, old), "NEW"),
                              ((old, b"\0" + new[1:]), "OLD"), ((old, new[:80]), "OLD")):
        p = Editor(rom, save=workshop_save(*records))
        try:
            p.boot()
            p.expect_title(expected)
            medals(p, CARD_STARS_Y, 3 if expected == "NEW" else 2)
        finally:
            p.gb.stop(False)
    print("Interrupted writes and generation rollover verified.")

    for offset, value in [(0,9), (0,2), (1,8), (9+12,65), (9,33), (9+13,0),
                          (9+86,9), (9+87,255), (9+95,0), (9+96,2), (9+97,4),
                          (9+98,4), (9+99,4), (9+100,5), (9+101,3)]:
        bad = truck_data(name="TWELVE CHARS", stars=3)
        bad[offset] = value
        p = Editor(rom, save=workshop_save(old, revision(bad, 0)))
        try:
            p.boot()
            p.expect_title("OLD")
        finally:
            p.gb.stop(False)
    print("Checksum-valid invalid libraries fall back to the older revision.")


def test_published_selection(rom):
    p = Editor(rom)
    try:
        p.boot()
        # Publish two different kitchens with a draft between them.
        p.keys("a","down","down","down","a",*(["down"]*6),"a")
        p.keys("right","a","a","b")
        p.keys("right","a","down","a",*(["down"]*6),"a")
        p.keys("b","left","left","a",*(["right"]*4),"a")
        p.expect_title(p.text("editor.default_name",n=1))
        play(p,"PW",120,dismiss="a")
        p.expect_title(p.text("editor.default_name",n=3))
        medals(p,CARD_STARS_Y,0)
        play(p,"SL",120,dismiss=None)
        p.expect_title(p.text("editor.default_name",n=3))
        medals(p,CARD_STARS_Y,3)
    finally:
        p.gb.stop(False)
    print("Story selects the next published kitchen and stays on the last one when all are complete.")


def test_legacy_appearance(rom):
    data = legacy_quay("OLD QUAY")
    record = revision(data, 17, version=1)
    save = bytearray(32768)
    save[256:256+len(record)] = record
    data[1] = 8  # Checksum-valid v1 revision with an out-of-range slot.
    save[256+len(record):256+2*len(record)] = revision(data, 18, version=1)
    p = Editor(rom,save=BytesIO(save))
    p.boot()
    p.expect_title("OLD QUAY")
    medals(p,CARD_STARS_Y,3)
    p.keys("a","down","a","a")
    cabinet = (32,0,48,16)  # tomato supply
    before = p.gb.screen.image.crop(cabinet)
    p.keys("select","start")
    p.expect(None,1,p.text("style.title"))
    p.keys("left","down","right","down","right","down","right","down","right","a","a")
    after = p.gb.screen.image.crop(cabinet)
    assert before.crop((0,0,16,12)).tobytes() == after.crop((0,0,16,12)).tobytes()
    assert before.crop((0,12,16,16)).tobytes() != after.crop((0,12,16,16)).tobytes()
    p.cx,p.cy,p.brush = 4,5,0
    p.paint(".",5,5)
    p.paint("#",4,6)
    p.keys("right")
    styled = p.gb.screen.image.crop((64,80,96,112)).tobytes()
    battery = BytesIO()
    p.gb.stop(ram_file=battery)
    assert battery.getvalue()[256:256+len(record)] == record
    battery.seek(0)
    p = Editor(rom,save=battery)
    p.boot()
    p.keys("a","down","a","a","right","down")
    assert p.gb.screen.image.crop(cabinet).tobytes() == after.tobytes()
    assert p.gb.screen.image.crop((64,80,96,112)).tobytes() == styled
    p.gb.stop(False)
    print("A v1 published kitchen migrates with its stars, and its new cabinet and terrain survive a cold boot.")


def test_empty_and_capacity(rom):
    p = Editor(rom)
    p.boot()
    p.keys("a","a","a","start")
    p.expect(None,9,p.text("editor.no_orders"))
    p.keys("a","a")
    p.expect(None,16,p.text("editor.choose_recipes"))
    p.keys("b","down","a",*(["down"]*4),"a","b","down","a","a","a","b")
    p.keys("up","up","a","start")
    p.expect(None,9,p.text("tool.pass"))
    p.keys("a")
    p.cx,p.cy,p.brush = 4,5,3
    for code,x,y in [("G",8,5),("P",0,0),("#",1,0),("#",0,1),("P",5,3),("H",7,5),("@",9,6)]:
        p.paint(code,x,y)
    original_plan = p.snap((0,0,160,144))
    # One reserve is walled in, but the second supplies the same ingredient.
    p.keys("b","down","down","down","a",*(["left"]*23))
    for y in (8,10,12): p.expect(14,y,"0:05")
    p.keys("b","down","down","a")
    p.frames(45)
    for key in ("right","down"):
        p.frames(12,key)
        p.tap("a")  # Face outwards at the corner of the actual map.
        sprites=[p.gb.get_sprite(i) for i in range(2)]
        assert (min(s.x for s in sprites),min(s.y for s in sprites))==(144,96)
    p.frames(360)
    assert p.number(112,120)==0 and p.number(136,120)==5
    assert p.gb.screen.image.crop((0,128,160,144)).getcolors(1)
    p.keys("b")
    p.frames(30)
    p.expect_plan_label(1,"tool.chef")
    assert p.snap((0,0,160,144)) == original_plan, "Plan colours changed on return from a test"
    p.keys("b","down","a")  # Publish from the test row.
    for _ in range(7):
        p.keys("a","down","down","a","b")
    p.expect(None,3,p.text("editor.slots", n=8))
    p.keys("right","a","down","down","a")
    p.expect(None,16,p.text("editor.full"))
    p.keys("down","down","a","a")  # Default confirmation cancels.
    p.keys("b")
    p.expect(None,3,p.text("editor.slots", n=8))
    p.keys("a","down","down","down","down","a","down","a")
    p.expect(None,15,p.text("editor.slots", n=7))
    p.expect_title(p.text("editor.create"))
    p.expect(None,13,p.text("editor.new"))
    p.keys("a","down","down","down","a","a","start")
    p.frames(35)
    assert p.clock() in (119,120)
    p.gb.stop(False)
    print("Blank plan, missing tools, repeated reserves, border collisions, timeout, full library and slot reuse verified.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom",type=Path)
    rom=parser.parse_args().rom
    test_ticket_swap(rom)
    test_revisions(rom)
    test_revision_times(rom)
    test_plans(rom)
    test_plan_previews(rom)
    test_soup_animation(rom)
    test_grill_animation(rom)
    test_workshop(rom)
    test_published_selection(rom)
    test_legacy_appearance(rom)
    test_empty_and_capacity(rom)
