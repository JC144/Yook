"""Connected 16 px kitchen artwork. N/E/S/W are bits 1/2/4/8 of the atlas index."""
from PIL import Image, ImageDraw, ImageOps
from full_worktops import full_worktop
from story_campaign import theme_names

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


# CGB slot 6 mixes the lower four rows of the object with the cabinet.
# Its ink, metal and paper are fixed. Only the cabinet paint changes by level.
CABINET_SLOT = 6
CABINET_MARKER = 8  # Build-time distinction from the old blue artwork in slot 6.


def kitchen_palette(index):
    return 0 if index == CABINET_SLOT else index


def cabinet_palette_y(code, stage):
    if code == "D":
        return FRONT_Y  # The drawer is composited separately on the cartridge.
    # The bare salad counter and empty plate use the drawer's neutral shades throughout.
    return 0 if code == "S" and stage < 2 else 8


def cabinet_colors(palettes, theme_palette):
    return ["172d40", "586c72", palettes[theme_palette][1][2], "fff0cf"]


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
    if code == "S" and not stage:
        # The empty salad station has an oval plate guide on the work surface.
        d = ImageDraw.Draw(image)
        d.ellipse((1,1,14,10), fill=3, outline=0)
        d.arc((3,2,12,8), 0, 170, fill=1)
    # No cabinet pigment in the symbol. This keeps the food and its silhouette
    # identical across themes even where they share the lower hardware tile.
    start = cabinet_palette_y(code, stage)
    if start < FRONT_Y:
        neutral = image.crop((0,start,16,FRONT_Y)).point([0,1,1,3]+[0]*252)
        image.paste(neutral,(0,start))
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


def bake_stations(canvas, rows, tools):
    footprints = fixture_footprints()
    art = {code: (symbol(code,0,tile,footprints),full_worktop(code,0,tile),kitchen_palette(palette))
           for code,tile,palette in tools if code.isalpha()}
    for y,row in enumerate(rows):
        for x,code in enumerate(row):
            if code not in art:
                continue
            compact, full, palette = art[code]
            mask = neighbor_mask(rows,x,y)
            px,py = x*16,y*16
            canvas.paste(worktop_tile(compact,full,mask),px,py,palette)
            start = cabinet_palette_y(code, 0)
            if not mask & SOUTH and start < FRONT_Y:
                canvas.tint(px,py+start,16,16-start,CABINET_MARKER)


def write_worktop_assets(root, tools, palettes):
    import json
    from kitchen_asset_board import draw_asset_board
    from restaurant_art import appliance, burger_post, charcoal_grill, food, mixing, salad_post, stocked_shelf
    from draw_art import fixture, object_art
    rules = json.loads((root / "story-editor/kitchens.json").read_text())
    foods = [(object_art("soup"), 3), (object_art("salad"), 4), (food("burger"), 5),
             (food("side"), 4), (food("panini"), 5), (food("waffle"), 5)]
    shelves = [(stocked_shelf(item), color) for item, color in foods]
    frames = []
    offsets = {}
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
        offsets[code] = [len(frames), len(states)]
        frames.extend((code, i, art, color) for i, (art, color) in enumerate(states))

    themes = theme_names(rules)
    sheet = Image.new("RGB", (256, 16 * (len(frames) + len(themes))))
    # Each perspective has its own 16 KiB cartridge bank. Only the two
    # horizontal joins vary within a perspective, in E/W mask order.
    banks = {south: ({}, []) for south in (0, SOUTH)}
    neutral = cabinet_colors(palettes,rules["cabinetPalettes"][themes[0]])
    for row,(code,stage,art,palette) in enumerate(frames):
        compact = symbol(code,stage,art,footprints)
        full = full_worktop(code,stage,art)
        for south, (patterns, parts) in banks.items():
            lookup = []
            for sides in (0, EAST, WEST, EAST | WEST):
                mask = sides | south
                tile = worktop_tile(compact,full,mask)
                lookup.extend(pattern_id(tile.crop((x,y,x+8,y+8)),patterns) for x,y in CORNERS)
                colored = colorize(tile,palettes[kitchen_palette(palette)][1])
                if not south:
                    colored = colored.crop((0,0,16,FRONT_Y))
                    start = cabinet_palette_y(code, stage)
                    if start < FRONT_Y:
                        colored.paste(colorize(tile.crop((0,start,16,FRONT_Y)),neutral),(0,start))
                for col in (mask,mask+1):
                    sheet.paste(colored,(16*col,16*row))
            parts.append(lookup)
    for i,theme in enumerate(themes):
        colors = cabinet_colors(palettes,rules["cabinetPalettes"][theme])
        for mask in range(16):
            sheet.paste(colorize(cabinet_base(mask),colors),(16*mask,16*(len(frames)+i)))
    editor = root / "story-editor"
    sheet.save(editor / "worktops.png")
    drawers = {theme: len(frames) + i for i, theme in enumerate(themes)}
    (editor / "fixture-frames.json").write_text(json.dumps(
        {"symbolHeight": FRONT_Y, "frames": offsets, "drawers": drawers}, indent=2)+"\n")
    draw_asset_board(sheet, offsets, drawers, FRONT_Y, rules["tiles"]).save(editor / "kitchen-asset-board.png")
    def rgb(colors):
        return ",".join(f"RGB({int(c[:2],16)>>3},{int(c[2:4],16)>>3},{int(c[4:],16)>>3})"
                        for c in reversed(colors))
    selected = [cabinet_colors(palettes,rules["cabinetPalettes"][theme]) for theme in themes]
    from draw_art import ident, write_json
    for theme, colors in zip(themes,selected):
        # Only the three baked boards need a GB Studio resource. The cartridge
        # can select any of the four finishes on any board at service start.
        if theme in ("fast_food","food_truck","lighthouse"):
            write_json(root / f"project/palettes/cabinet_{theme}.gbsres",
                       dict(_resourceType="palette",id=ident("cabinet/"+theme),
                            name="Cabinet / "+theme.replace("_"," ").title(),colors=colors[::-1]))
    # A sprite palette has three opaque colors. Draw the handle highlight on
    # its own transparent layer. The right half mirrors the left on hardware.
    drawer_sprites = []
    for front in (cabinet_base(0), cabinet_base(WEST),
                  cabinet_base(0).point(lambda shade: 2 if shade == 3 else 3)):
        sprite = Image.new("L", (8, 16), 3)
        sprite.paste(front.crop((0, 0, 8, 4)), (0, 0))
        drawer_sprites.append(gb_tile_bytes(sprite.crop((0,0,8,8))) +
                              gb_tile_bytes(sprite.crop((0,8,8,16))))
    (root / "plugins/phare/engine/include/kitchen_palettes.h").write_text(
        "// Generated by .tools/wall_art.py.\nstatic const palette_color_t kitchen_palettes[] = {" +
        ",".join(rgb(colors) for _,colors in palettes) + "};\n" +
        "static const palette_color_t cabinet_colors[][4] = {\n" +
        "".join("    {" + rgb(colors) + "},\n" for colors in selected) + "};\n" +
        "static const UBYTE board_drawer_pixels[][32] = {\n" + "\n".join(c_rows(drawer_sprites)) + "\n};\n")
    for south, (patterns, parts) in banks.items():
        header = ["// Generated by .tools/wall_art.py."]
        if not south:
            header += ["static const UBYTE idle_frame[] = {" + ",".join(str(offsets.get(chr(c), [0])[0]) for c in range(65,91)) + "};",
                       "static const UBYTE symbol_palette[] = {" + ",".join(str(kitchen_palette(f[3])) for f in frames) + "};"]
        header += ["static const UBYTE patterns[][16] = {", *c_rows(patterns), "};",
                   "static const UWORD fixture_parts[][16] = {", *c_rows(parts), "};"]
        name = "full_worktop_tiles.h" if south else "worktop_tiles.h"
        (root / "plugins/phare/engine/include" / name).write_text("\n".join(header)+"\n")


def write_wall_assets(root, styles, palettes):
    import json
    from draw_art import fixture
    from restaurant_art import kitchen_tile
    rules = json.loads((root / "story-editor/kitchens.json").read_text())
    patterns, maps, colors = {}, [], []
    wall_details = [None, *rules["wallVariations"]]
    floor_details = [None, *rules["floorVariations"]]
    sheet = Image.new("RGB", (256,16*(len(styles)*len(wall_details) + len(rules["themes"])*len(floor_details))))
    def record(images, palette):
        palette = kitchen_palette(palette)
        row = len(maps)
        ids = []
        for mask, tile in enumerate(images):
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
                    d.ellipse((2,2,13,13), fill=0, outline=1)
                    d.ellipse((5,5,10,10), fill=2, outline=3)
                    d.rectangle((7,7,8,8), fill=1)
                tiles.append(tile)
            record(tiles, palette)
    floor_start = len(maps)
    marked_floors = []
    for detail in floor_details:
        for theme in theme_names(rules):
            if theme in ("fast_food", "food_truck"):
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
            ImageDraw.Draw(marked).polygon([(7,2),(13,9),(9,9),(9,13),(6,13),(6,9),(2,9)], fill=0)
            marked_floors.append([pattern_id(marked.crop((x,y,x+8,y+8)),patterns) for x,y in CORNERS])
    sheet.save(root / "story-editor/walls.png")
    header = ["// Generated by .tools/wall_art.py.", f"#define FLOOR_START {floor_start}",
              f"#define WALL_STYLES {len(styles)}", f"#define FLOOR_STYLES {len(rules['themes'])}",
              "static const UBYTE terrain_pixels[][16] = {", *c_rows(patterns), "};",
              "static const UWORD wall_parts[][64] = {", *c_rows(maps[:floor_start]), "};",
              "static const UWORD floor_parts[][4] = {", *c_rows(maps[floor_start:]), "};",
              "static const UWORD start_parts[][4] = {", *c_rows(marked_floors), "};",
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
    if len(unique) > 384:
        raise ValueError(f"{name} needs {len(unique)} background tiles; the kitchen budget is 384")
