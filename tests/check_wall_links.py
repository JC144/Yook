"""Check wall joins, cabinet detail and editor/cartridge parity on the Burger layout."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from build_roms import ROOT, build, compiler, copy_sources
from check_service import Pad
from restaurant_art import PALETTES, workshop_tools
from story_campaign import EDITOR, read
from wall_art import FRONT_Y, SOUTH, neighbor_mask


CENTERS = [(1,1), (4,1), (7,1), (1,4), (4,4)]
SKINS = ["original", "fast_food", "food_truck", "lighthouse", "market"]


def level(mask):
    rows = [list("..........") for _ in range(7)]
    overrides = {}
    for (x,y), skin in zip(CENTERS, SKINS):
        rows[y][x] = "#"
        overrides[str(y*10+x)] = skin
        for bit, dx, dy in [(1,0,-1), (2,1,0), (4,0,1), (8,-1,0)]:
            if mask & bit:
                rows[y+dy][x+dx] = "#"
    # Exercise the same 16 masks on the grill using mixed neighbors, including
    # both a skinned wall and a cabinet immediately below the firebox.
    rows[4][7] = "R"
    for bit, x, y, tile in [(1,7,3,"K"), (2,8,4,"#"), (4,7,5,"#" if mask & 1 else "T"), (8,6,4,"A")]:
        if mask & bit:
            rows[y][x] = tile
    rows[5][2] = "G"
    rows[6][1:4] = "P@H"
    return {"slot": mask, "seconds": 120, "threeStars": 60, "twoStars": 90,
            "orders": ["HOT_PANINI"], "layout": ["".join(row) for row in rows],
            "wallSkin": "food_truck", "wallSkins": overrides}


def check_art(sheet):
    tools = list(workshop_tools())
    # These details disappeared when the worktop renderer squeezed the sprites.
    # They must occupy the original pixel coordinates for every neighbor mask.
    details = {"N": (2,2,14,13), "R": (2,4,14,11), "M": (1,11,15,14),
               "U": (2,5,14,12), "K": (4,12,12,14), "D": (3,3,13,10)}
    for i, (code, source, palette) in enumerate(tools):
        if code.isalpha():
            for sides in (0,1,2,3,8,9,10,11):
                x, y = 16*sides, 16*i
                front = sheet.crop((x,y+11,x+16,y+16))
                x += 16*SOUTH
                assert front.tobytes() != sheet.crop((x,y+11,x+16,y+16)).tobytes(), (code,sides)
        if code not in details:
            continue
        original = source.copy()
        original.putpalette(bytes.fromhex("".join(PALETTES[palette][1])))
        rect = details[code]
        for mask in range(16):
            tile = sheet.crop((mask*16,i*16,mask*16+16,i*16+16))
            assert tile.crop(rect).tobytes() == original.convert("RGB").crop(rect).tobytes(), (code,mask)
            if code == "R":
                if mask & SOUTH:
                    grate = (1,11,15,16)
                    assert tile.crop(grate).tobytes() == original.convert("RGB").crop(grate).tobytes()
                else:
                    colors = [tuple(bytes.fromhex(c)) for c in PALETTES[palette][1]]
                    assert [tile.getpixel((x,13)) for x in (4,5,10,11)] == [colors[n] for n in (1,2,2,1)]

    # The lip of a work surface and its striped wall sit on one baseline.
    # Joining another station below replaces the lip and face with counter.
    for i, (code, _, palette) in enumerate(tools):
        if code not in "TCDGXIJS":
            continue
        colors = [tuple(bytes.fromhex(c)) for c in PALETTES[palette][1]]
        for mask in range(16):
            expected = (2,2,2,2) if mask & SOUTH else (3,1,1,0)
            for x in range(1,15):
                samples = [sheet.getpixel((mask*16+x,i*16+y)) for y in (FRONT_Y-1,FRONT_Y,14,15)]
                assert samples == [colors[shade] for shade in expected], (code,mask,x)


def check_cabinets(pad, sheet, rows):
    atlas_rows = {code: (i,palette) for i,(code,_,palette) in enumerate(workshop_tools())}
    memory = pad.gb.memory
    lcd = memory[0xff40]
    tilemap = 0x9c00 if lcd & 8 else 0x9800
    for y, row in enumerate(rows):
        for x, code in enumerate(row):
            if not code.isalpha():
                continue
            mask = neighbor_mask(rows, x, y)
            atlas_row, palette = atlas_rows[code]
            colors = [tuple(bytes.fromhex(c)) for c in reversed(PALETTES[palette][1])]
            for qx,qy in ((0,0),(1,0),(0,1),(1,1)):
                pos = tilemap + (y*2+qy)*32 + x*2+qx
                tile, attr = memory[0,pos], memory[1,pos]
                assert attr & 7 == palette
                address = (0x8000 if lcd & 16 or tile >= 128 else 0x9000) + tile*16
                data = memory[(attr >> 3) & 1,address:address+16]
                for py in range(8):
                    src_y = 7-py if attr & 64 else py
                    lo, hi = data[2*src_y:2*src_y+2]
                    for px in range(8):
                        bit = px if attr & 32 else 7-px
                        color = colors[((lo >> bit) & 1) + 2*((hi >> bit) & 1)]
                        pos = (mask*16+qx*8+px, atlas_row*16+qy*8+py)
                        assert color == sheet.getpixel(pos), (code,x,y,qx*8+px,qy*8+py)


def check(rom, sheet, worktops, burger):
    check_art(worktops)
    pad = Pad(rom)
    colors = [{} for _ in SKINS]
    try:
        pad.frames(240)
        pad.tap("start")
        pad.frames(40)
        pad.tap("a")
        pad.tap("a")
        for mask in range(16):
            # Resume the same level card after each kitchen inspection.
            card = BytesIO()
            pad.gb.save_state(card)
            pad.tap("a")
            pad.frames(60)
            rows = level(mask)["layout"]
            assert neighbor_mask(rows, 7, 4) == mask
            check_cabinets(pad, worktops, rows)
            if mask == 15:
                before = pad.snap((0,0,160,112))
                pad.book_key("select")
                pad.book_key("select")
                assert before == pad.snap((0,0,160,112)), "recipe book changed kitchen artwork"
            for style,(x,y) in enumerate(CENTERS):
                actual = pad.gb.screen.image.crop((16*x,16*y,16*x+16,16*y+16)).convert("RGB")
                expected = sheet.crop((mask*16,style*16,mask*16+16,style*16+16))
                # The emulator displays RGB555. Calibrate each skin from its
                # isolated swatch, then compare every pixel of its 15 joins.
                for py in range(16):
                    for px in range(16):
                        web = expected.getpixel((px,py))
                        game = actual.getpixel((px,py))
                        if mask == 0:
                            colors[style].setdefault(web, game)
                        assert colors[style][web] == game, (SKINS[style], mask, px, py)
                assert len(set(colors[style].values())) == len(colors[style]) >= 3
            card.seek(0)
            pad.gb.load_state(card)
            pad.tap("right")
        # This level was exported without wallSkin. Compare its entire wall
        # perimeter to the explicitly selected Fast-food skin from the fixture.
        pad.tap("a")
        pad.frames(60)
        rows = burger["layout"]
        check_cabinets(pad, worktops, rows)
        frame = pad.gb.screen.image.convert("RGB")
        for y, row in enumerate(rows):
            for x, tile in enumerate(row):
                if tile != "#":
                    continue
                mask = neighbor_mask(rows, x, y)
                expected = sheet.crop((mask*16, 16, mask*16+16, 32))
                for py in range(16):
                    for px in range(16):
                        assert frame.getpixel((16*x+px,16*y+py)) == colors[1][expected.getpixel((px,py))], (x,y,px,py)
        # Follow single stripes through the vertical run and across its lower elbow.
        outline = frame.getpixel((96,16))
        for y in range(16,48):
            assert frame.getpixel((96,y)) == frame.getpixel((111,y)) == outline, ("wall sides",y)
        for y in range(18,48):
            for x in range(97,110):
                assert frame.getpixel((x,y)) == frame.getpixel((x+1,y-2)), ("vertical seam",x,y)
        for y in range(49,59):
            for x in range(88,96):
                assert frame.getpixel((x,y)) == frame.getpixel((x+8,y)), ("horizontal seam",x,y)
    finally:
        pad.gb.stop(False)


if __name__ == "__main__":
    burger = dict(read(EDITOR / "story.json")["restaurants"][0]["levels"][0], slot=16)
    levels = [level(i) for i in range(16)] + [burger]
    story = {"version": 1, "restaurants": [{"theme": "fast_food", "levels": levels}]}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        campaign = work / "fixture.json"
        campaign.write_text(json.dumps(story), encoding="utf-8")
        copy_sources(work / "en", campaign)
        rom = build("en", work, compiler(None))
        with Image.open(EDITOR / "walls.png") as walls, Image.open(EDITOR / "worktops.png") as worktops:
            check(rom, walls.convert("RGB"), worktops.convert("RGB"), burger)
    print("All 16 wall and grill joins match the editor on the cartridge, including exposed drawers and full grates.")
