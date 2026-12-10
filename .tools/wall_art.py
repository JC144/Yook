"""Connected 16 px kitchen artwork. N/E/S/W are bits 1/2/4/8 of the atlas index."""
from PIL import Image, ImageDraw, ImageOps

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

    shape("TC").rectangle((1,1,14,10), fill=1)  # produce tray and its rim
    shape("K").rounded_rectangle((0,0,15,14), radius=2, fill=1)
    shape("N").rectangle((1,1,14,13), fill=1)  # both bun halves and the bin lip
    shape("D").rounded_rectangle((1,2,14,10), radius=2, fill=1)
    burger = shape("U")
    burger.rounded_rectangle((0,4,15,12), radius=2, fill=1)
    burger.polygon([(4,8),(5,5),(12,0),(14,0),(15,1),(11,5),(6,8)], fill=1)
    shape("R").rounded_rectangle((0,3,15,15), radius=2, fill=1)
    pot = shape("M")
    pot.rectangle((1,11,14,13), fill=1)
    pot.rounded_rectangle((2,4,13,12), radius=3, fill=1)
    pot.line((0,7,15,7), fill=1)
    hotplate = shape("HW")
    hotplate.rounded_rectangle((0,3,15,14), radius=2, fill=1)
    hotplate.rectangle((3,1,12,3), fill=1)
    shape("G").rectangle((2,1,13,10), fill=1)
    shape("X").rectangle((2,2,13,10), fill=1)
    # Stacked crockery overhangs its cabinet. Use its actual contour so that
    # the rail continues under the plates and around the feet of the bowls.
    from draw_art import object_art
    for code, dish in (("A","plate"), ("B","bowl")):
        shape(code)
        ink = object_art(dish).point(lambda v: 255 if v else 0).convert("1")
        for offset in (2,0,-2):
            masks[code].paste(1, (0,offset,16,offset+16), ink)
    shape("V").rectangle((1,1,14,12), fill=1)
    from restaurant_art import food
    for code, item in (("L","lettuce"), ("P","cold"), ("F","mix")):
        shape(code)
        supply = food(item).resize((14,13), Image.Resampling.NEAREST)
        masks[code].paste(supply.point(lambda v: 255 if v else 0).convert("1"), (1,0))
    shape("IJS").rectangle((2,2,13,10), fill=1)
    return masks


def cabinet_stencil(mask, footprint, code):
    edges = [[None]*16 for _ in range(16)]
    if mask or code == "R":
        for y in range(16):
            for x in range(16):
                drawer = code == "R" and not mask & SOUTH and y >= FRONT_Y - 1
                if drawer or not footprint.getpixel((x,y)):
                    edges[y][x] = cabinet_pixel(mask, x, y)
    return edges


def stencil_quadrant(edges, left, top):
    data = []
    for row in edges[top:top+8]:
        values = row[left:left+8]
        data.append(sum(1 << (7-x) for x,v in enumerate(values) if v is None))
        for bit in (0, 1):
            data.append(sum((((3-v) >> bit) & 1) << (7-x)
                            for x,v in enumerate(values) if v is not None))
    return data


def write_worktop_assets(root, tools, palettes, cooking):
    # The editor and cartridge use identical edge pixels on every fixture.
    # Each ROM stencil row contains a keep mask and two GBC ink bitplanes.
    tools = list(tools)
    sheet = Image.new("RGB", (256, 16 * len(tools)))
    footprints = fixture_footprints()
    stencils, profiles, overlays = [], {}, {}
    corners = ((0,0), (8,0), (0,8), (8,8))
    for code, footprint in footprints.items():
        profile = []
        for mask in range(16):
            edges = overlays[code,mask] = cabinet_stencil(mask, footprint, code)
            for x, y in corners:
                data = stencil_quadrant(edges, x, y)
                if data not in stencils:
                    stencils.append(data)
                profile.append(stencils.index(data))
        profiles[code] = tuple(profile)
    graphics, tile_ids = [], {}
    frames = [(code, tile) for code, tile, _ in tools] + cooking
    quadrants = [[] for _ in frames]
    for index, (code, tile) in enumerate(frames):
        for mask in range(16):
            sprite = tile.copy()
            if code.isalpha() and (mask or code == "R"):
                for y, row in enumerate(overlays[code,mask]):
                    for x, shade in enumerate(row):
                        if shade is None:
                            continue
                        # Steam and smoke protrude beyond the housing and move
                        # every frame. Their light pixels sit above the worktop.
                        if code in "MR" and y < 5 and tile.getpixel((x,y)):
                            continue
                        sprite.putpixel((x,y), shade)
                if code == "S":
                    pen = ImageDraw.Draw(sprite)
                    pen.line((3,3,6,3), fill=3)
                    pen.line((10,8,12,7), fill=1)
            if code.isalpha():
                for x,y in corners:
                    data = bytes(gb_tile_bytes(sprite.crop((x,y,x+8,y+8))))
                    if data not in tile_ids:
                        tile_ids[data] = len(graphics)
                        graphics.append(data)
                    quadrants[index].append(tile_ids[data])
            if index < len(tools):
                palette = tools[index][2]
                sprite.putpalette(bytes.fromhex("".join(palettes[palette][1])))
                sheet.paste(sprite.convert("RGB"), (16 * mask, 16 * index))
    sheet.save(root / "story-editor/worktops.png")
    shapes = list(dict.fromkeys(profiles.values()))
    profile_ids = [shapes.index(profiles[c]) if c in profiles else 0 for c in map(chr,range(65,91))]
    assert len(stencils) <= 256
    header = ["// Generated by .tools/wall_art.py.",
              "static const UBYTE profile[] = {" + ",".join(map(str,profile_ids)) + "};",
              "static const UBYTE edge_index[][64] = {",
              *("    {" + ",".join(map(str,shape)) + "}," for shape in shapes),
              "};", "static const UBYTE edges[][24] = {"]
    header.extend("    {" + ",".join(f"0x{v:02x}" for v in stencil) + "}," for stencil in stencils)
    (root / "plugins/phare/engine/include/worktop_edges.h").write_text("\n".join(header + ["};", ""]), encoding="ascii")
    # Idle fixtures and timed cooking frames are uploaded together. Avoid
    # constructing pixels while the LCD is scanning an animated appliance.
    codes = [code for code, _ in frames if code.isalpha()]
    def array(values):
        return "    {" + ",".join(map(str, values)) + "},"
    native = ["// Generated by .tools/wall_art.py.",
              "#define POT_FRAMES " + str(len(codes)-len(cooking)),
              "#define GRILL_FRAMES " + str(len(codes)-len(cooking)+sum(code=="M" for code,_ in cooking)),
              "static const UBYTE idle_frame[] = {" + ",".join(str(codes.index(chr(c)) if chr(c) in codes else 0) for c in range(65,91)) + "};",
              "static const UBYTE fixture_palette[] = {" + ",".join(str(p) for c,_,p in tools if c.isalpha()) + "};",
              "static const UBYTE patterns[][16] = {", *map(array,graphics), "};",
              "static const UWORD parts[][64] = {", *[array(row) for row in quadrants if row], "};"]
    (root / "plugins/phare/engine/include/worktop_tiles.h").write_text("\n".join(native)+"\n", encoding="ascii")


def write_wall_assets(root, styles, palettes):
    # One row per skin, one column per adjacency mask. The ROM and editor
    # get their pixels from this same loop, including the isolated swatches.
    sheet = Image.new("RGB", (16 * 16, len(styles) * 16))
    graphics, matches, maps = [], {}, []
    for row, (source, material, palette) in enumerate(styles):
        indices = []
        colors = bytes.fromhex("".join(palettes[palette][1]))
        for mask in range(16):
            sprite = connected_wall(source, material, mask)
            colored = sprite.copy()
            colored.putpalette(colors)
            sheet.paste(colored.convert("RGB"), (mask * 16, row * 16))
            for dx, dy in ((0, 0), (8, 0), (0, 8), (8, 8)):
                tile = sprite.crop((dx, dy, dx + 8, dy + 8))
                key = tile.tobytes()
                if key not in matches:
                    index = len(graphics)
                    if index == 64:
                        raise ValueError("Wall artwork exceeds the 64 kitchen tiles in VRAM bank 1")
                    for flip, variant in ((0, tile), (64, ImageOps.mirror(tile)), (128, ImageOps.flip(tile)),
                                          (192, tile.transpose(Image.Transpose.ROTATE_180))):
                        matches.setdefault(variant.tobytes(), index | flip)
                    graphics.append(gb_tile_bytes(tile))
                indices.append(matches[key])
        maps.append(indices)
    sheet.save(root / "story-editor/walls.png")
    def array(values):
        return "    {" + ",".join(f"0x{v:02x}" for v in values) + "},"
    header = ["// Generated by .tools/wall_art.py. The kitchen recipe window uses bank 0.",
              "#define WALL_TILE_START 0xC0", f"#define WALL_TILE_COUNT {len(graphics)}",
              "static const UBYTE wall_pixels[][16] = {", *map(array,graphics), "};",
              "static const UBYTE wall_quadrants[][64] = {", *map(array,maps), "};",
              "static const UBYTE wall_palettes[] = {" + ",".join(str(p) for _,_,p in styles) + "};"]
    (root / "plugins/phare/engine/include/wall_tiles.h").write_text("\n".join(header)+"\n", encoding="ascii")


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
