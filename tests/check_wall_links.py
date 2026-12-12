"""Check wall joins, cabinet detail and editor/cartridge parity on the Burger layout."""
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from build_roms import ROOT, build, compiler, copy_sources
from check_service import Pad
from restaurant_art import PALETTES, workshop_tools
from story_campaign import EDITOR, read
from wall_art import CABINET_SLOT, cabinet_colors, kitchen_palette, neighbor_mask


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
    rows[1][9] = "#"
    rows[2][9] = "S"
    rows[5][2] = "G"
    rows[6][1:4] = "P@H"
    rows[6][7] = "D"
    if mask & 4:
        rows[6][8] = "#"
    if mask & 8:
        rows[6][6] = "#"
    return {"slot": mask, "seconds": 120, "threeStars": 60, "twoStars": 90,
            "cabinetSkin": SKINS[1+mask%4], "floorSkin": "lighthouse",
            "floorVariations": {"69": "repair"}, "wallVariations": {"19":"porthole"},
            "orders": ["HOT_PANINI"], "layout": ["".join(row) for row in rows],
            "wallSkin": "food_truck", "wallSkins": overrides}


def check_art(sheet):
    frames = read(EDITOR / "fixture-frames.json")
    assert frames["symbolHeight"] == 12
    for code,(start,count) in frames["frames"].items():
        compact, full = set(), set()
        for frame in range(start,start+count):
            y = frame*16
            for mask in range(0,16,2):
                # The north neighbor has no effect in either perspective.
                x = mask*16
                assert sheet.crop((x,y,x+16,y+16)).tobytes() == sheet.crop((x+16,y,x+32,y+16)).tobytes()
            compact.add(sheet.crop((0,y,16,y+12)).tobytes())
            full.add(sheet.crop((64,y,80,y+16)).tobytes())
            assert sheet.crop((0,y,16,y+12)).tobytes() != sheet.crop((64,y,80,y+12)).tobytes(), code
            assert len(sheet.crop((66,y+12,78,y+16)).getcolors()) >= 2, (code,frame)
        assert len(compact) == len(full) == count, code
        # The identifying drawing extends into the lower hardware tile.
        assert len(sheet.crop((2,start*16+8,14,start*16+12)).getcolors()) >= 2, code
    for code in ("I", "J"):
        y = frames["frames"][code][0] * 16
        # The 12 px square sits on a clear counter with no metal band above the drawer.
        top = sheet.crop((10*16, y, 11*16, y + frames["symbolHeight"]))
        counter = top.crop((0, 0, 1, top.height)).resize(top.size, Image.Resampling.NEAREST)
        assert ImageChops.difference(top, counter).getbbox() == (2, 0, 14, 12), code
        metal = sheet.getpixel((1, frames["drawers"]["lighthouse"] * 16))
        assert all(color != metal for _, color in top.getcolors()), code
    board, count = frames["frames"]["D"]
    for stage in range(count):
        palette = PALETTES[2 if not stage else 3 if stage < 5 else 4][1]
        wood = tuple(bytes.fromhex(palette[2]))
        for mask in (0, 2, 8, 10):
            x, y = mask*16, (board+stage)*16
            assert sheet.getpixel((x+12,y+6)) == sheet.getpixel((x+12,y+8)) == wood
    salad = frames["frames"]["S"][0]
    for frame in (salad, salad + 1):
        for mask in (0, 2, 8, 10):
            x, y = mask*16, frame*16
            assert sheet.getpixel((x+1,y)) == sheet.getpixel((x+1,y+11))
    pot, count = frames["frames"]["M"]
    for frame in range(pot, pot + count):
        tile = sheet.crop((0, frame*16, 16, frame*16 + 12))
        # A sliver of counter shows under the pot, between the two grate teeth.
        surface = tile.getpixel((1,8))
        assert tile.getpixel((7,9)) == surface
        assert all(tile.getpixel(pos) != surface for pos in ((7,8), (4,9), (10,9), (7,10)))
    idle = sheet.crop((0, pot*16, 16, pot*16 + 16))
    drawer = frames["drawers"]["lighthouse"] * 16
    idle.paste(sheet.crop((0, drawer, 16, drawer+4)), (0,12))
    burger, count = frames["frames"]["U"]
    paper = sheet.getpixel((7, drawer + 1))
    ink = sheet.getpixel((7, drawer + 3))
    for frame in range(burger, burger + count):
        # Only the tip of the knife interrupts the pale board just above the drawer.
        edge = [sheet.getpixel((x, frame*16 + frames["symbolHeight"] - 1)) for x in range(1, 15)]
        assert ink in edge and edge.count(paper) >= 10, ("burger knife", frame)
    with Image.open(EDITOR / "kitchen-asset-board.png") as board:
        swatch = board.crop((571,397,667,493)).convert("RGB")
        assert swatch.tobytes() == idle.resize(swatch.size, Image.Resampling.NEAREST).tobytes()
    for row in frames["drawers"].values():
        for mask in range(16):
            x, y = mask*16, row*16
            # The middle of a joined worktop is flush. An exposed cabinet has
            # a light handle, a dark shadow underneath it and a lower border.
            surface = sheet.getpixel((x+4,y+1))
            handle = sheet.getpixel((x+7,y+1))
            shadow = sheet.getpixel((x+7,y+2))
            bottom = sheet.getpixel((x+7,y+3))
            if mask & 4:
                assert surface == handle == shadow == bottom
            else:
                assert len({surface, handle, shadow}) == 3 and shadow == bottom
    drawers = [sheet.crop((0,row*16,16,row*16+4)).tobytes() for row in frames["drawers"].values()]
    assert len(set(drawers)) == len(drawers)


def check_cabinets(pad, sheet, rows, skin):
    frames = read(EDITOR / "fixture-frames.json")
    rules = read(EDITOR / "kitchens.json")
    palettes = {code: p for code,_,p in workshop_tools()}
    memory = pad.gb.memory
    # Check the cabinet palette loaded into the CGB as well as the tile indices.
    index_reg = memory[0xff68]
    for i, hex_rgb in enumerate(reversed(cabinet_colors(PALETTES,rules["cabinetPalettes"][skin]))):
        r,g,b = bytes.fromhex(hex_rgb)
        memory[0xff68] = CABINET_SLOT*8 + i*2
        lo = memory[0xff69]
        memory[0xff68] = CABINET_SLOT*8 + i*2+1
        hi = memory[0xff69]
        assert lo + (hi<<8) == (r>>3) + ((g>>3)<<5) + ((b>>3)<<10), (skin,i,lo,hi)
    memory[0xff68] = index_reg
    lcd = memory[0xff40]
    tilemap = 0x9c00 if lcd & 8 else 0x9800
    for y, row in enumerate(rows):
        for x, code in enumerate(row):
            if not code.isalpha():
                continue
            mask = neighbor_mask(rows, x, y)
            if code == "D" and not mask & 4:
                # The board is a background, with the cabinet front drawn over
                # it. Check the visible composite in the CGB's RGB555 colors.
                col = mask*16
                top = frames["frames"][code][0]*16
                drawer = frames["drawers"][skin]*16
                expected = sheet.crop((col,top,col+16,top+16))
                expected.paste(sheet.crop((col,drawer,col+16,drawer+4)),(0,12))
                screen = pad.gb.screen.image.crop((16*x,16*y,16*x+16,16*y+16)).convert("RGB")
                assert screen.tobytes() == expected.point(lambda c: c & 248).tobytes(), (code,skin,mask)
                continue
            for qx,qy in ((0,0),(1,0),(0,1),(1,1)):
                has_drawer = not (mask & 4)
                palette = CABINET_SLOT if has_drawer and (qy or code == "S") else kitchen_palette(palettes[code])
                rgb = cabinet_colors(PALETTES, rules["cabinetPalettes"][skin]) if palette == CABINET_SLOT else PALETTES[palette][1]
                colors = [tuple(bytes.fromhex(c)) for c in reversed(rgb)]
                pos = tilemap + (y*2+qy)*32 + x*2+qx
                tile, attr = memory[0,pos], memory[1,pos]
                assert attr & 7 == palette, (code,x,y,qx,qy,attr,palette)
                address = (0x8000 if lcd & 16 or tile >= 128 else 0x9000) + tile*16
                data = memory[(attr >> 3) & 1,address:address+16]
                for py in range(8):
                    lo, hi = data[2*py:2*py+2]
                    for px in range(8):
                        bit = 7-px
                        color = colors[((lo >> bit) & 1) + 2*((hi >> bit) & 1)]
                        local_y = qy*8 + py
                        atlas_y = (frames["frames"][code][0]*16 + local_y if not has_drawer or local_y < 12 else
                                   frames["drawers"][skin]*16 + local_y - 12)
                        pos = (mask*16+qx*8+px, atlas_y)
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
            check_cabinets(pad, worktops, rows, level(mask)["cabinetSkin"])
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
            # Compare the selected wall decoration with the editor's exact atlas
            # colors using the calibrated truck palette. Cell 69 uses a repaired
            # plank independently of the custom floor plan and cabinet choice.
            frame = pad.gb.screen.image.convert("RGB")
            x = neighbor_mask(rows,9,1)*16
            wall = sheet.crop((x,7*16,x+16,8*16))
            for py in range(16):
                for px in range(16):
                    assert frame.getpixel((144+px,16+py)) == colors[2][wall.getpixel((px,py))]
            for theme_row, x in ((17,0), (21,144)):
                expected = sheet.crop((0,theme_row*16,16,(theme_row+1)*16))
                actual = frame.crop((x,96,x+16,112))
                known = colors[0]  # Lighthouse wood uses the original wall palette.
                for py in range(16):
                    for px in range(16):
                        assert known[expected.getpixel((px,py))] == actual.getpixel((px,py))
            card.seek(0)
            pad.gb.load_state(card)
            pad.tap("right")
        # This level was exported without wallSkin. Compare its entire wall
        # perimeter to the explicitly selected Fast-food skin from the fixture.
        pad.tap("a")
        pad.frames(60)
        rows = burger["layout"]
        check_cabinets(pad, worktops, rows, "fast_food")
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
    print("All 16 wall and grill joins match the editor on the cartridge, with both cabinet fronts, four cabinet palettes and painted terrain.")
