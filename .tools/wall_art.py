"""Connected 16 px kitchen artwork. N/E/S/W are bits 1/2/4/8 of the atlas index."""
from PIL import Image, ImageDraw, ImageOps
from full_worktops import full_worktop
from story_campaign import theme_names, variations

NORTH, EAST, SOUTH, WEST = 1, 2, 4, 8
FRONT_Y = 12  # The last four rows face the player on an exposed counter.


def neighbor_mask(rows, x, y):
    return ((NORTH if y > 0 and rows[y - 1][x] not in ".@" else 0)
            | (EAST if x + 1 < len(rows[y]) and rows[y][x + 1] not in ".@" else 0)
            | (SOUTH if y + 1 < len(rows) and rows[y + 1][x] not in ".@" else 0)
            | (WEST if x > 0 and rows[y][x - 1] not in ".@" else 0))


def striped_wall(mask):
    wall = Image.new("L", (16, 16))
    surface = 16 if mask & SOUTH else FRONT_Y - 1
    for y in range(surface):
        for x in range(16):
            # The diagonal repeat divides 16 in both directions.
            wall.putpixel((x, y), 2 if (x + y // 2) % 8 < 2 else 3)
    pen = ImageDraw.Draw(wall)
    if not mask & SOUTH:
        pen.line((0, FRONT_Y - 1, 15, FRONT_Y - 1), fill=3)
        pen.rectangle((0, FRONT_Y, 15, 14), fill=1)
        pen.line((0, 15, 15, 15), fill=0)
    if not mask & NORTH:
        pen.line((0, 0, 15, 0), fill=0)
    if not mask & WEST:
        pen.line((0, 0, 0, 15), fill=0)
    if not mask & EAST:
        pen.line((15, 0, 15, 15), fill=0)
    return wall


def connected_wall(tile, material, mask):
    if material == "stripes":
        return striped_wall(mask)
    if not mask:
        return tile
    result = tile.copy()
    pen = ImageDraw.Draw(result)
    # First extend the existing front face sideways, including its bottom trim.
    # The upper surface then runs through any edge shared with another wall.
    face = {"metal": 10, "market": 7}.get(material, 11)
    if material == "porthole":
        glass = Image.new("1", (16, 16))
        ImageDraw.Draw(glass).ellipse((2, 0, 13, 11), fill=1)
    if not (mask & SOUTH):
        for y in range(face, 16):
            if mask & WEST:
                pen.line((0, y, 2, y), fill=tile.getpixel((3, y)))
            if mask & EAST:
                pen.line((13, y, 15, y), fill=tile.getpixel((12, y)))
    surface_height = 16 if mask & SOUTH else face
    for y in range(surface_height):
        for x in range(16):
            left = x == 0 and mask & WEST
            right = x == 15 and mask & EAST
            top = y < (4 if material == "metal" else 2) and mask & NORTH
            bottom = y >= face and mask & SOUTH
            if not (left or right or top or bottom):
                continue
            shade = 2
            if material == "market":
                shade = 3 if (x - 1) % 4 < 2 else 2
            elif material == "porthole" and glass.getpixel((x, y)):
                shade = tile.getpixel((x, y))
            if (x == 0 and not mask & WEST) or (x == 15 and not mask & EAST):
                shade = 0
            elif y == 0 and not mask & NORTH:
                shade = tile.getpixel((min(12, max(3, x)), 0))
            elif y == 1 and not mask & NORTH and material in ("plain", "porthole"):
                shade = 3
            elif y == 3 and not mask & NORTH and material == "metal":
                shade = 3
            result.putpixel((x, y), shade)
    return result


def link_native_walls(canvas, rows, scene):
    """Bake the fixed geometry into the native board, retaining its local decorations."""
    for y, row in enumerate(rows):
        for x, code in enumerate(row):
            if code != "#":
                continue
            if scene == "food_truck" and y in (0, 6):
                continue  # These strips already form a continuous skyline and chassis.
            material = "plain"
            if scene == "fast_food" and y in (0, 6):
                material = "stripes"
            elif scene == "food_truck" and y in (1, 5):
                material = "metal"
            elif scene == "quay" and y == 6 and x in (2, 5, 8):
                material = "porthole"
            px, py = x * 16, y * 16
            tile = canvas.im.crop((px, py, px + 16, py + 16))
            canvas.im.paste(connected_wall(tile, material, neighbor_mask(rows, x, y)), (px, py))


def gb_tile_bytes(tile):
    # Game Boy tiles have two bitplanes per row; the darkest palette entry is 3.
    pixels = [3 - shade for shade in tile.tobytes()]
    return [sum(((pixels[y * 8 + x] >> bit) & 1) << (7 - x) for x in range(8))
            for y in range(8) for bit in (0, 1)]


def cabinet_pixel(mask, x, y):
    left = not mask & WEST
    right = not mask & EAST
    if (left and x == 0) or (right and x == 15):
        return 0
    if not mask & SOUTH:
        if y == FRONT_Y - 1:
            return 3
        if y >= FRONT_Y:
            if y == 15:
                return 0
            return 2 if y == FRONT_Y + 1 and 5 <= x <= 10 else 1
    if not mask & NORTH:
        if y == 0:
            return 0
        if y == 1:
            return 3
    return 2


def cabinet_tile():
    tile = Image.new("L", (16, 16))
    tile.putdata([cabinet_pixel(0, x, y) for y in range(16) for x in range(16)])
    return tile


def fixture_footprints():
    """Keep these parts of the original 16 px drawings above the cabinetry."""
    masks = {}

    def shape(codes):
        bitmap = Image.new("1", (16,16))
        for code in codes:
            masks[code] = bitmap
        return ImageDraw.Draw(bitmap)

    shape("TCLPF").rectangle((1,0,14,11), fill=1)  # produce tray and its rim
    shape("K").rounded_rectangle((0,0,15,14), radius=2, fill=1)
    shape("N").rectangle((1,1,14,13), fill=1)  # both bun halves and the bin lip
    shape("D").rounded_rectangle((1,2,14,10), radius=2, fill=1)
    shape("R").rounded_rectangle((0,1,15,11), radius=2, fill=1)
    shape("MGX").rectangle((0,0,15,FRONT_Y-1), fill=1)  # fixtures drawn on their own work surface
    hotplate = shape("HW")
    hotplate.rounded_rectangle((0,3,15,14), radius=2, fill=1)
    hotplate.rectangle((3,1,12,3), fill=1)
    # Stacked crockery overhangs its cabinet. Use its actual contour so that
    # the rail continues under the plates and around the feet of the bowls.
    from draw_art import object_art
    for code, dish in (("A","plate"), ("B","bowl")):
        shape(code)
        ink = object_art(dish).point(lambda v: 255 if v else 0).convert("1")
        for offset in (2,0,-2):
            masks[code].paste(1, (0,offset,16,offset+16), ink)
    shape("V").rectangle((1,0,14,FRONT_Y-1), fill=1)
    shape("IJ").rectangle((0,0,15,FRONT_Y-1), fill=1)
    shape("S").rectangle((2,2,13,10), fill=1)
    return masks


def c_rows(rows):
    return ["    {" + ",".join(map(str, row)) + "}," for row in rows]


CORNERS = ((0, 0), (8, 0), (0, 8), (8, 8))


def colorize(tile, colors):
    colored = tile.copy()
    colored.putpalette(bytes.fromhex("".join(colors)))
    return colored.convert("RGB")


def pattern_id(tile, patterns):
    data = bytes(gb_tile_bytes(tile))
    return patterns.setdefault(data, len(patterns))


# Slot 6 supplies the drawers and the salad counter. Other blue artwork
# tagged with the original palette 6 is remapped to the quay palette.
CABINET_SLOT = 6
CABINET_MARKER = 8
BUN_PALETTE = 5


def kitchen_palette(index):
    if index == CABINET_MARKER:
        return CABINET_SLOT
    return 0 if index == CABINET_SLOT else index


def cabinet_colors(palettes, theme_palette):
    # Soften the tomato and garden paints toward their highlights, leaving
    # enough contrast for the ivory guide at Game Boy color depth.
    paint = {3: "f4a87d", 4: "b5cc81"}.get(theme_palette, palettes[theme_palette][1][2])
    return ["172d40", "586c72", paint, "fff0cf"]


def bun_counter_shades(stage):
    # Cream surface, golden guide. The plate has a dark rim and a cream center.
    return (0, 1, 3, 2 if stage == 0 else 3)


def bun_counter(image, stage):
    return image.point(list(bun_counter_shades(stage)) + [0]*252)


def cabinet_base(mask):
    image = Image.new("L", (16, 4), 2)
    d = ImageDraw.Draw(image)
    if not mask & SOUTH:
        d.line((0,0,15,0),fill=1)
        d.line((5,1,10,1),fill=3)
        d.line((5,2,10,2),fill=0)
        d.line((0,3,15,3),fill=0)
    if not mask & WEST:
        d.line((0,0,0,3),fill=0)
    if not mask & EAST:
        d.line((15,0,15,3),fill=0)
    return image


def symbol(code, stage, source, footprints):
    from draw_art import fixture
    from PIL import ImageChops
    if code == "U":
        from restaurant_art import burger_drawer_top
        return burger_drawer_top(stage)
    if code == "S" and stage < 2:
        image = Image.new("L", (16, FRONT_Y), 2)
        d = ImageDraw.Draw(image)
        if stage == 0:
            d.ellipse((3,1,12,10), outline=3)
        else:
            d.ellipse((1,1,14,10), fill=3, outline=0)
            d.arc((3,2,12,8), 0, 170, fill=1)
        return image
    # Keep the original pixel grid for shallow drawings. Taller objects are
    # fitted once at the same scale for every frame, including moving steam.
    mask = footprints[code].convert("L")
    if code in "RHW":
        for y in range(5):
            for x in range(16):
                if source.getpixel((x,y)):
                    mask.putpixel((x,y),255)
    if code in "SD" and stage:
        mask = ImageChops.lighter(mask, ImageChops.difference(source, fixture("S")).point(
            lambda v: 255 if v else 0))
    height = {"M":12, "R":12, "T":12, "C":12, "L":12, "P":12, "F":12, "V":FRONT_Y, "I":FRONT_Y, "J":FRONT_Y, "G":FRONT_Y, "X":FRONT_Y, "D":11}.get(code,14)
    image = Image.new("L", (16,12), 3)
    box = (0,0,16,height)
    image.paste(source.crop(box).resize(image.size,Image.Resampling.NEAREST), (0,0),
                mask.crop(box).resize(image.size,Image.Resampling.NEAREST))
    return image


def worktop_tile(compact, full, mask):
    if mask & SOUTH:
        tile = full.copy()
    else:
        tile = Image.new("L", (16, 16))
        tile.paste(compact, (0, 0))
        tile.paste(cabinet_base(mask), (0, FRONT_Y))
    pen = ImageDraw.Draw(tile)
    if not mask & WEST:
        pen.line((0,0,0,15),fill=0)
    if not mask & EAST:
        pen.line((15,0,15,15),fill=0)
    return tile


def bake_stations(canvas, rows, frames, theme=None):
    art = {code: (compact, full, palette)
           for code, stage, compact, full, palette in frames if stage == 0}
    if theme == "fast_food":
        compact, full, _ = art["S"]
        art["S"] = bun_counter(compact, 0), bun_counter(full, 0), BUN_PALETTE
    for y,row in enumerate(rows):
        for x,code in enumerate(row):
            if code not in art:
                continue
            compact, full, palette = art[code]
            mask = neighbor_mask(rows,x,y)
            px,py = x*16,y*16
            canvas.paste(worktop_tile(compact,full,mask),px,py,palette)


def fixture_drawings(tools):
    from restaurant_art import appliance, burger_post, charcoal_grill, food, mixing, salad_post, stocked_shelf
    from draw_art import fixture, object_art
    foods = [(object_art("soup"), 3), (object_art("salad"), 4), (food("burger"), 5),
             (food("side"), 4), (food("panini"), 5), (food("waffle"), 5)]
    shelves = [(stocked_shelf(item), color) for item, color in foods]
    footprints = fixture_footprints()
    for code, idle, pal in tools:
        if not code.isalpha():
            continue
        states = [(idle, pal)]
        if code == "R":
            states = [(charcoal_grill(i), [5,3,3,5,5,6,5,5][i]) for i in range(8)]
        elif code == "M":
            states = [(fixture("M", i), pal) for i in range(6)]
        elif code in "HW":
            kind = "press" if code == "H" else "iron"
            states = [(appliance(kind, i), pal) for i in range(6)]
        elif code == "D":
            states += [(fixture("D", i), 3 if i < 5 else 4) for i in range(1, 9)]
        elif code == "V":
            states += [(mixing(i), pal) for i in range(1, 5)]
        elif code == "U":
            states += [(burger_post(i), pal) for i in range(1, 5)]
        elif code == "S":
            states += [(fixture("S", i), [2,3,4,4][i-1]) for i in range(1, 5)]
            states += [(salad_post(i), 4) for i in (3, 4)]
        elif code in "IJ":
            states += shelves
        for stage, (art, color) in enumerate(states):
            compact = symbol(code, stage, art, footprints)
            if code == "S" and stage < 2:
                color = CABINET_MARKER
            yield code, stage, compact, full_worktop(code, stage, art, compact), color


def compact_series(offsets, banks, palettes):
    shared, compact, keep = {}, {}, []
    for code, (first, count) in offsets.items():
        rows = range(first, first + count)
        key = tuple((palettes[i], *(tuple(parts[i]) for _, parts in banks.values())) for i in rows)
        if key not in shared:
            shared[key] = len(keep)
            keep.extend(rows)
        compact[code] = (shared[key], count)
    bun = len(keep)
    keep.extend(range(len(palettes)-2, len(palettes)))
    for _, parts in banks.values():
        parts[:] = [parts[i] for i in keep]
    return compact, [palettes[i] for i in keep], bun


def write_worktop_assets(root, frames, palettes, previews=True):
    import json
    rules = json.loads((root / "story-editor/kitchens.json").read_text())
    offsets = {}
    for row, (code, stage, *_art) in enumerate(frames):
        offsets.setdefault(code, [row, 0])[1] += 1
    themes = theme_names(rules)
    finishes = {theme: cabinet_colors(palettes, rules["cabinetPalettes"][theme]) for theme in themes}
    drawers = {theme: len(frames) + i for i, theme in enumerate(themes)}
    # The editor needs each finish in RGB.
    next_row = len(frames) + len(drawers)
    cabinet_frames = {}
    for row, (*_, palette) in enumerate(frames):
        if palette == CABINET_MARKER:
            variants = {"lighthouse": row}
            for theme in themes:
                if theme not in variants:
                    variants[theme] = next_row
                    next_row += 1
            cabinet_frames[row] = variants
    sheet = Image.new("RGB", (256, 16 * next_row)) if previews else None
    # Each perspective has its own 16 KiB cartridge bank. Only the two
    # horizontal joins vary within a perspective, in E/W mask order.
    banks = {south: ({}, []) for south in (0, SOUTH)}
    symbol_palettes = []
    def record(compact, full, palette, colors):
        symbol_palettes.append(kitchen_palette(palette))
        for south, (patterns, parts) in banks.items():
            height = full.height if south else compact.height
            lookup = []
            for sides in (0, EAST, WEST, EAST | WEST):
                mask = sides | south
                tile = worktop_tile(compact,full,mask)
                lookup.extend(pattern_id(tile.crop((x,y,x+8,y+8)),patterns) for x,y in CORNERS)
                if not previews:
                    continue
                for index, shades in colors:
                    colored = colorize(tile.crop((0,0,16,height)), shades)
                    for col in (mask,mask+1):
                        sheet.paste(colored,(16*col,16*index))
            parts.append(lookup)

    for row, (_, _, compact, full, palette) in enumerate(frames):
        if row in cabinet_frames:
            colors = [(index, finishes[theme]) for theme, index in cabinet_frames[row].items()
                      if theme != "fast_food"]
        else:
            colors = [(row, palettes[kitchen_palette(palette)][1])]
        record(compact, full, palette, colors)

    # Append only the two remapped surfaces. The drawer keeps its own palette.
    for stage in (0, 1):
        row = offsets["S"][0] + stage
        _, _, compact, full, _ = frames[row]
        record(bun_counter(compact, stage), bun_counter(full, stage), BUN_PALETTE,
               [(cabinet_frames[row]["fast_food"], palettes[BUN_PALETTE][1])])
    if previews:
        from kitchen_asset_board import draw_asset_board
        for theme, row in drawers.items():
            for mask in range(16):
                sheet.paste(colorize(cabinet_base(mask),finishes[theme]),(16*mask,16*row))
        editor = root / "story-editor"
        sheet.save(editor / "worktops.png")
        (editor / "fixture-frames.json").write_text(json.dumps(
            {"symbolHeight": FRONT_Y, "frames": offsets, "drawers": drawers,
             "cabinetFrames": cabinet_frames,
             "icons": {k: v["sprite"] for k, v in rules["themes"].items()},
             "dishes": {k: v["sprite"] for k, v in rules["recipes"].items()}}, indent=2)+"\n")
        draw_asset_board(sheet, offsets, drawers, FRONT_Y, rules["tiles"]).save(editor / "kitchen-asset-board.png")

    # Web rows remain independently editable. Share a ROM offset only when
    # every frame, palette and perspective matches after applying overrides.
    offsets, symbol_palettes, bun_counter_start = compact_series(offsets, banks, symbol_palettes)
    def rgb(colors):
        return ",".join(f"RGB({int(c[:2],16)>>3},{int(c[2:4],16)>>3},{int(c[4:],16)>>3})"
                        for c in reversed(colors))
    from draw_art import ident, write_json
    for theme, colors in finishes.items():
        # Only the three baked boards need a GB Studio resource. The cartridge
        # can select any of the four finishes on any board at service start.
        if theme in ("fast_food","food_truck","lighthouse"):
            write_json(root / f"project/palettes/cabinet_{theme}.gbsres",
                       dict(_resourceType="palette",id=ident("cabinet/"+theme),
                            name="Cabinet / "+theme.replace("_"," ").title(),colors=colors[::-1]))
    (root / "plugins/phare/engine/include/kitchen_palettes.h").write_text(
        "// Generated by .tools/wall_art.py.\nstatic const palette_color_t kitchen_palettes[] = {" +
        ",".join(rgb(colors) for _,colors in palettes) + "};\n" +
        "static const palette_color_t cabinet_colors[][4] = {\n" +
        "".join("    {" + rgb(colors) + "},\n" for colors in finishes.values()) + "};\n")
    for south, (patterns, parts) in banks.items():
        header = ["// Generated by .tools/wall_art.py."]
        if not south:
            header += [f"#define FAST_FOOD_CABINET {themes.index('fast_food')}u",
                       f"#define BUN_COUNTER_START {bun_counter_start}u",
                       "static const UBYTE idle_frame[] = {" + ",".join(str(offsets.get(chr(c), [0])[0]) for c in range(65,91)) + "};",
                       "static const UBYTE symbol_palette[] = {" + ",".join(map(str, symbol_palettes)) + "};"]
        header += ["static const UBYTE patterns[][16] = {", *c_rows(patterns), "};",
                   "static const UWORD fixture_parts[][16] = {", *c_rows(parts), "};"]
        name = "full_worktop_tiles.h" if south else "worktop_tiles.h"
        (root / "plugins/phare/engine/include" / name).write_text("\n".join(header)+"\n")


def road_tile():
    tile = Image.new("L", (16, 16), 1)
    d = ImageDraw.Draw(tile)
    d.line((0,0,15,0), fill=0)
    d.point([(2,4),(3,4),(11,2),(7,12),(14,13)], fill=0)
    d.point([(13,5),(1,11)], fill=2)
    # Leave a gap between consecutive lane markings.
    d.rectangle((3,7,12,8), fill=3)
    d.line((0,15,15,15), fill=0)
    return tile


def part_table(name, rows):
    # Reuse the pixel indices only. Terrain colors still use the original row.
    distinct = {}
    indices = [distinct.setdefault(tuple(row), len(distinct)) for row in rows]
    return [f"static const UBYTE {name}_row[] = {{" + ",".join(map(str, indices)) + "};",
            f"static const UWORD {name}_parts[][{len(rows[0])}] = {{", *c_rows(distinct), "};"]


def write_wall_assets(root, styles, palettes, previews=True):
    import json
    from draw_art import fixture
    from restaurant_art import kitchen_tile
    rules = json.loads((root / "story-editor/kitchens.json").read_text())
    patterns, maps, colors = {}, [], []
    wall_details = [None, *variations(rules, "wallVariations")]
    floor_details = [None, *variations(rules, "floorVariations")]
    sheet = Image.new("RGB", (256,16*(len(styles)*len(wall_details) + len(rules["themes"])*len(floor_details)))) if previews else None
    def record(images, palette):
        palette = kitchen_palette(palette)
        row = len(maps)
        ids = []
        for mask, tile in enumerate(images):
            if previews:
                sheet.paste(colorize(tile, palettes[palette][1]), (16*mask, 16*row))
            for x,y in CORNERS:
                ids.append(pattern_id(tile.crop((x,y,x+8,y+8)), patterns))
        maps.append(ids)
        colors.append(palette)
    for detail in wall_details:
        for source, material, palette in styles:
            tiles = []
            for mask in range(16):
                tile = connected_wall(source, material, mask).copy()
                d = ImageDraw.Draw(tile)
                if detail == "porthole":
                    d.ellipse((2,1,13,12), fill=0, outline=3)
                    d.ellipse((4,3,11,10), fill=1, outline=2)
                    d.line([(5,8),(7,7),(10,8)], fill=2)
                    d.point((7,5), 3)
                elif detail == "wheel":
                    # Let the tire meet the ground at the bottom of the truck.
                    dy = 2 if material == "metal" and not mask & SOUTH else 0
                    d.ellipse((2,2+dy,13,13+dy), fill=0, outline=1)
                    d.ellipse((5,5+dy,10,10+dy), fill=2, outline=3)
                    d.rectangle((7,7+dy,8,8+dy), fill=1)
                tiles.append(tile)
            record(tiles, palette)
    floor_start = len(maps)
    marked_floors = []
    for detail in floor_details:
        for theme in theme_names(rules):
            if detail == "road":
                tile, palette = road_tile(), 0
            elif theme in ("fast_food", "food_truck"):
                tile, palette = kitchen_tile(".", 0, 0, theme == "food_truck")
            else:
                tile, palette = fixture("floor"), 2 if theme == "lighthouse" else 1
                d = ImageDraw.Draw(tile)
                if theme == "lighthouse":
                    d.line((0,7,15,7), fill=2)
                    d.line((8,8,8,15), fill=2)
                    d.line((2,4,6,4), fill=2)
                else:
                    d.rectangle((2,2,13,13), outline=2)
            d = ImageDraw.Draw(tile)
            if detail == "repair":
                d.rectangle((3,4,12,10), fill=2, outline=1)
                for x in (4,11):
                    d.point((x,5), 3)
            elif detail == "scuff":
                d.line([(3,10),(6,9),(8,7)], fill=1)
                d.line((8,11,11,9), fill=2)
            record([tile], palette)
            marked = tile.copy()
            pen = ImageDraw.Draw(marked)
            if detail == "road":
                pen.rectangle((3,7,12,8), fill=1)
            pen.polygon([(7,2),(13,9),(9,9),(9,13),(6,13),(6,9),(2,9)], fill=3 if detail == "road" else 0)
            marked_floors.append([pattern_id(marked.crop((x,y,x+8,y+8)),patterns) for x,y in CORNERS])
    if previews:
        sheet.save(root / "story-editor/walls.png")
    header = ["// Generated by .tools/wall_art.py.", f"#define FLOOR_START {floor_start}",
              f"#define WALL_STYLES {len(styles)}", f"#define FLOOR_STYLES {len(rules['themes'])}",
              "static const UBYTE terrain_pixels[][16] = {", *c_rows(patterns), "};",
              *part_table("wall", maps[:floor_start]),
              *part_table("floor", maps[floor_start:]),
              *part_table("start", marked_floors),
              "static const UBYTE terrain_palette[] = {" + ",".join(map(str,colors)) + "};"]
    (root / "plugins/phare/engine/include/wall_tiles.h").write_text("\n".join(header)+"\n")


def check_kitchen_budget(canvas, name):
    # GB Studio's color-only allocator shares flipped tiles and divides the
    # background evenly between banks. At 384 entries bank 1 ends at 0xBF.
    unique = set()
    for y in range(0,canvas.im.height,8):
        for x in range(0,canvas.im.width,8):
            tile = canvas.im.crop((x,y,x+8,y+8))
            unique.add(min(tile.tobytes(), ImageOps.mirror(tile).tobytes(),
                           ImageOps.flip(tile).tobytes(), tile.transpose(Image.Transpose.ROTATE_180).tobytes()))
    print(f"  {name}: {len(unique)}/384 tiles")
    if len(unique) > 384:
        raise ValueError(f"{name} needs {len(unique)} background tiles; the kitchen budget is 384")
