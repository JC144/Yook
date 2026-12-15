"""16 px fixtures, food and floor plans shared with the service engine."""
import json
from PIL import Image, ImageDraw
from wall_art import BUN_PALETTE, FRONT_Y, bake_stations, check_kitchen_budget, link_native_walls, striped_wall, write_worktop_assets
from draw_art import Canvas, PALETTES, ROOT, cell, fixture, object_art, ticket_word, runs, write_json, ident


FOOD = ("bun", "raw", "steak", "lettuce", "burger", "side", "cold", "panini",
        "mix", "batter", "waffle", "press", "iron", "clock")
COLOURS = (5, 3, 2, 4, 5, 4, 2, 5, 7, 5, 5, 6, 6, 7)


def draw_patty(d, box, *, grilled=False, rim=0):
    left, top, right, bottom = box
    cx = (left + right) // 2
    cy = (top + bottom - 2) // 2
    # A shallow side under a round face gives the pressed meat its thickness.
    d.ellipse(box, fill=1, outline=rim)
    d.ellipse((left + 1, top + 1, right - 1, bottom - 2), fill=2)
    if grilled:
        for x in (cx - 3, cx, cx + 3):
            d.line((x - 1, cy + 1, x + 1, cy - 1), fill=1)
    else:
        d.point([(cx - 3, cy), (cx + 1, cy - 1), (cx + 3, cy + 1)], fill=1)
        d.point([(cx - 2, cy - 1), (cx, cy + 1)], fill=3)


def food(kind):
    im = cell()
    d = ImageDraw.Draw(im)
    if kind in ("bun", "burger"):
        d.rounded_rectangle((1,10,14,13), 2, fill=2, outline=3)
        if kind == "burger":
            d.rounded_rectangle((0,8,15,11), 2, fill=1, outline=0)
            d.line([(2,8),(5,9),(8,7),(13,8)], fill=3)
        d.pieslice((1,2,14,12), 180, 360, fill=2, outline=3)
        for xy in [(4,6),(8,4),(11,6)]: d.point(xy,1)
    elif kind in ("raw","steak"):
        draw_patty(d, (1, 2, 14, 13), grilled=kind == "steak", rim=3)
    elif kind in ("lettuce","side"):
        if kind == "side":
            im = object_art("plate")
            d = ImageDraw.Draw(im)
        for x,y in [(2,5),(5,3),(8,4),(10,6),(4,7),(7,7)]:
            d.ellipse((x,y,x+4,y+4), fill=2, outline=1)
            d.point((x+1,y+1),3)
        if kind == "lettuce": d.line([(3,13),(7,10),(10,6)],fill=3)
        else:
            for x in (4,9): d.rectangle((x,8,x+1,9),fill=3)
    elif kind in ("cold","panini"):
        d.polygon([(0,9),(9,2),(13,2),(15,5),(15,8),(5,14),(1,13)], fill=1, outline=3)
        d.polygon([(1,9),(10,3),(13,3),(14,6),(4,12)], fill=2)
        if kind == "panini":
            for x,y in [(4,8),(7,6),(10,4)]: d.line((x,y,x+2,y+2),fill=0)
        else:
            d.polygon([(3,6),(6,4),(12,10),(9,12)], fill=3)
    elif kind == "mix":
        d.polygon([(4,2),(12,2),(11,5),(14,12),(12,14),(2,14),(2,11),(5,5)],
                  fill=2, outline=3)
        d.line((5,5,11,5),fill=1)
        d.line((6,11,9,8),fill=1,width=2)
    elif kind == "batter":
        im = object_art("bowl")
        d = ImageDraw.Draw(im)
        d.ellipse((3,4,12,7),fill=2)
        d.arc((5,4,10,7),180,360,fill=3)
    elif kind == "waffle":
        d.rounded_rectangle((2,2,13,13),2,fill=2,outline=3)
        for n in (4,7,10):
            d.line((n,4,n,11),fill=1)
            d.line((4,n,11,n),fill=1)
    elif kind in ("press","iron"):
        return appliance(kind,0)
    elif kind == "clock":
        d.ellipse((2,2,13,13),fill=2,outline=3)
        d.line([(7,4),(7,8),(10,9)],fill=0)
    return im


def inlay(base, obj, size=(14,13), at=(1,0)):
    obj = obj.resize(size,Image.Resampling.NEAREST)
    base.paste(obj,at,obj.point(lambda v: 255 if v else 0))
    return base


def stocked_shelf(dish):
    dish = dish.crop(dish.getbbox())
    width, height = min(12, dish.width), min(9, dish.height)
    return inlay(fixture("island"), dish, (width, height),
                 ((16 - width) // 2, (FRONT_Y - height) // 2))


def appliance(kind, stage):
    im = cell(0)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,3,15,14),2,fill=1,outline=3)
    d.rectangle((2,5,13,11),fill=0)
    for x in range(3,14,3): d.line((x,5,x,10),fill=2)
    if kind == "iron":
        for y in (6,9): d.line((2,y,13,y),fill=2)
    if kind == "press": d.line((3,2,12,2),fill=2,width=2)
    if stage in (1,2,3,4):
        cooking = {"press": ("cold","panini"), "iron": ("batter","waffle")}
        inlay(im,food(cooking[kind][stage>=3]),(10,9),(3,3))
        d.point((stage%2+4,12),3)
        if stage>=3:
            for x in (4,9): d.line([(x,4),(x+1,2),(x+stage%2,0)],fill=1)
    elif stage == 5:
        d.ellipse((2,5,13,11),fill=0,outline=1)
        d.line([(4,9),(6,6),(8,8),(10,6)],fill=1)
    d.point((12,13),3)
    return im


def supply_bin(code):
    image = cell(3)
    d = ImageDraw.Draw(image)
    d.rectangle((1,0,14,11), fill=3, outline=1)
    if code == "L":
        d.polygon([(2,5),(3,3),(5,3),(6,1),(9,1),(10,3),(12,2),
                   (13,4),(12,7),(9,9),(5,9),(3,8)], fill=2, outline=0)
        d.line([(4,8),(7,6),(10,3)], fill=1)
        d.line([(5,4),(7,6),(10,6)], fill=3)
    elif code == "P":
        d.polygon([(2,7),(9,1),(12,1),(13,3),(13,5),(6,10),(3,10)],
                  fill=2, outline=0)
        d.line([(3,8),(6,8),(12,3)], fill=1)
        d.polygon([(5,5),(7,3),(10,7),(8,8)], fill=3, outline=1)
    else:
        d.polygon([(4,1),(11,1),(10,4),(13,8),(12,10),(3,10),(3,8),(5,4)],
                  fill=2, outline=0)
        d.line((5,4,10,4), fill=1)
        d.line((6,8,9,6), fill=3, width=2)
    return image


def steak_bin():
    im = cell()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,15,14), 2, fill=1)
    d.rounded_rectangle((1,1,14,11), 2, fill=3)
    draw_patty(d, (2, 1, 11, 7))
    draw_patty(d, (4, 4, 13, 10))
    d.line((1,11,14,11), fill=3)
    d.line((5,13,10,13), fill=0)
    return im


def charcoal_grill(stage=0):
    image = cell(3)
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((0,1,15,11),radius=2,fill=1,outline=0)
    d.rectangle((1,3,14,9),fill=0)
    for x in (2,5,8,11,13):
        d.line((x,3,x,9),fill=2)
    d.line((2,10,13,10),fill=3)
    if stage:
        if stage == 5:
            d.ellipse((2,2,13,8),fill=0,outline=1)
            d.line((4,6,6,4),fill=1)
            d.point((10,5),fill=1)
        else:
            draw_patty(d, (2, 2, 13, 8), grilled=stage >= 3)
        if stage <= 2:
            d.point((1 if stage == 1 else 14,6),fill=3)
        if stage in (3,4):
            d.line([(5,3),(5+stage%2,1),(6+stage%2,0)],fill=1)
        if stage in (5,6,7):
            drift = stage%2
            d.line([(4,3),(3+drift,2),(4+drift,0)],fill=0)
            d.line([(10,3),(11-drift,1),(9-drift,0)],fill=1,width=2)
    return image


def mixing(stage):
    im = cell(3)
    d = ImageDraw.Draw(im)
    # The bowl tapers to a foot on the last row above the drawer.
    d.polygon([(1,4), (14,4), (13,7), (12,9), (10,11), (5,11),
               (3,9), (2,7)], fill=2, outline=0)
    d.line([(3,7), (4,8), (4,9)], fill=3)
    d.ellipse((1,2,14,6), fill=2 if stage == 4 else 1, outline=0)
    d.arc((2,2,13,6), 0, 165, fill=3)
    if stage == 4:
        d.line([(4,4), (5,3), (7,3)], fill=3)

    # The whisk pivots in the bowl while the marks on its face count each step.
    tip = 13 - 2 * (stage % 2)
    d.line((8,4,tip,0), fill=0, width=2)
    d.point((tip-1,1), fill=2)
    d.ellipse((5,3,9,5), fill=0)
    d.line((6,4,7,4), fill=3)
    for i in range(stage):
        d.point((5 + i * 2,8), fill=3)
    return im


def card_pictures(c, indices, menu=False):
    for i in indices:
        im = food(FOOD[i]).point(lambda v: (3,1,2,0)[v%4])
        pal = COLOURS[i]
        if menu: pal = {2:3, 3:1, 4:2, 5:3, 6:0, 7:0}[pal]
        c.paste(im, i%10*16, 368+i//10*16, pal)


def menu_additions(c):
    # Recipe cards show the cooked steak. Omit the unused raw-steak tile group
    # to fit the three main menu cards within the CGB background tile budget.
    card_pictures(c, (i for i,kind in enumerate(FOOD) if kind != "raw"), True)
    c.paste(food("burger").point(lambda v:(3,0,2,1)[v%4]).resize((32,32),Image.Resampling.NEAREST),
            0,400,3)
    truck = Image.new("L",(32,32),3)
    d = ImageDraw.Draw(truck)
    d.rounded_rectangle((1,5,23,23),2,fill=2,outline=0,width=2)
    d.polygon([(22,11),(27,11),(31,17),(31,23),(22,23)],fill=2,outline=0)
    d.polygon([(24,12),(26,12),(29,16),(24,16)],fill=3)
    d.rectangle((4,10,20,17),fill=0)
    for x in (4,9,14,19): d.rectangle((x,8,x+2,11),fill=3)
    d.line((4,18,20,18),fill=3)
    for x in (5,23): d.ellipse((x,20,x+6,26),fill=0); d.point((x+3,23),3)
    c.paste(truck,32,400,2)


def workshop_tools():
    codes = json.loads((ROOT / "story-editor/kitchens.json").read_text())["tiles"]
    for code in codes:
        if code in ".#@IJ":
            kind = {".":"floor", "#":"wall", "@":"floor", "I":"island", "J":"island"}[code]
            im = fixture(kind)
            if code == "@":
                ImageDraw.Draw(im).polygon([(7,2),(13,10),(9,10),(9,14),(6,14),(6,10),(2,10)],fill=0)
            yield code, im, 1 if code in ".@" else 2
        elif code in "MCB":
            yield code, fixture(code), {"M":5, "C":4, "B":6}[code]
        else:
            im, pal = kitchen_tile(code, 3, 3, False)
            yield code, im, pal


def workshop_kitchen(base, tr, graphics_only, frames, previews):
    write_worktop_assets(ROOT, frames, PALETTES, previews)
    c = Canvas(432)
    # Keep HUD, hand, card and preparation strips at their usual positions.
    c.im.paste(base.im.crop((0,112,160,240)), (0,112))
    c.pal.paste(base.pal.crop((0,14,20,30)), (0,14))
    for rect in [(144,144,160,160), (96,176,128,192)]:
        c.im.paste(0, rect)
    for i in range(11):
        c.paste(food(FOOD[i]), i%10*16, 240+i//10*16, COLOURS[i])
    # The recipe book shows cooked steak. Its raw counterpart is a hand item only.
    card_pictures(c, (i for i, kind in enumerate(FOOD) if kind != "raw"))
    for i,(kind,word) in enumerate((("burger",tr("recipe.burger.name").upper()),("side",tr("ticket.lettuce")),("panini",tr("ticket.panini")),("waffle",tr("recipe.waffle.name").upper()))):
        c.paste(ticket_art(kind,word), i%3*48, 400+i//3*16, COLOURS[FOOD.index(kind)])
    check_kitchen_budget(c, "atelier")
    c.save("atelier")
    if graphics_only:
        return
    path = ROOT/"project/scenes/atelier/scene.gbsres"
    scene = json.loads((ROOT/"project/scenes/cuisine/scene.gbsres").read_text(encoding="utf-8"))
    scene.update(id=ident("scene/atelier"), _index=7, name="Cuisine de l’Atelier", symbol="scene_atelier",
                 x=1500, height=54, backgroundId=ident("bg/atelier"), collisions="")
    scene["script"][0]["id"] = ident("script/atelier/service")
    write_json(path,scene)


def layout(name):
    return json.loads((ROOT / "story-editor/kitchens.json").read_text())["plans"][name]


def bun_crown(d, x, y):
    d.polygon([(x,y+4), (x+2,y+1), (x+4,y), (x+7,y), (x+9,y+1),
               (x+11,y+4), (x+11,y+5), (x+9,y+6), (x+2,y+6), (x,y+5)],
              fill=2, outline=0)
    d.line((x+2,y+5,x+9,y+5), fill=1)
    for dx, dy in ((3,3), (6,2), (8,3)):
        d.point((x+dx,y+dy), fill=3)


def bun_base(d, x, y):
    d.rounded_rectangle((x,y+1,x+10,y+5), 2, fill=1, outline=0)
    d.ellipse((x,y,x+10,y+4), fill=3, outline=2)
    for dx, dy in ((3,2), (6,1), (7,3)):
        d.point((x+dx,y+dy), fill=2)


def bun_bin():
    im = fixture("S")
    d = ImageDraw.Draw(im)
    d.rectangle((1,1,14,12), fill=1)
    bun_crown(d, 1, 1)
    bun_base(d, 4, 7)
    d.line((1,13,14,13), fill=3)
    return im


def burger_post(stage):
    im = fixture("S")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,4,15,12), 2, fill=1, outline=0)
    d.rounded_rectangle((1,4,14,11), 2, fill=2)
    d.line((2,5,5,5), fill=3)
    d.line((2,11,4,9), fill=1)
    d.line((4,12,6,10), fill=1)
    # The blade disappears into a short slit; the riveted handle stays visible.
    d.line((4,8,10,8), fill=1)
    d.polygon([(4,8),(5,5),(10,2),(12,4),(9,7),(6,8)], fill=3, outline=0)
    d.line((6,7,10,4), fill=3)
    d.polygon([(9,3),(12,0),(14,0),(15,1),(11,5)], fill=1, outline=0)
    d.point((13,1), fill=3)
    if stage:
        bun_base(d, 1, 7)
        if stage in (2,4):
            d.ellipse((1,8,11,12), fill=1, outline=0)
            d.line((4,10,6,9), fill=2)
        if stage == 3:
            d.polygon([(1,11),(4,8),(7,11)], fill=2, outline=0)
            d.polygon([(6,12),(9,9),(11,12)], fill=2, outline=0)
        if stage == 4:
            d.polygon([(1,10),(2,8),(4,7),(7,7),(10,8),(11,10)], fill=2, outline=0)
            d.point((4,9), fill=3)
            d.point((7,8), fill=3)
    return im


def burger_drawer_top(stage):
    top = Image.new("L", (16, FRONT_Y), 3)
    d = ImageDraw.Draw(top)
    # Highlights on the pale board around the blade.
    d.line([(2, 2), (4, 2), (5, 1), (6, 1)], fill=2)
    d.line((2, 4, 3, 4), fill=2)

    # Broad heel, curved cutting edge and a single rivet in the wooden grip.
    d.polygon([(2, 11), (9, 3), (12, 6), (10, 8), (7, 10), (3, 11)], fill=3, outline=0)
    d.line([(4, 10), (6, 9), (9, 8)], fill=1)
    d.polygon([(9, 3), (12, 0), (13, 0), (14, 1), (14, 2), (11, 5)],
              fill=1, outline=0)
    d.point((13, 1), fill=3)

    if stage:
        # Keep the ingredients in the warm upper palette, clear of the blade.
        d.rounded_rectangle((1, 3, 8, 6), radius=2, fill=2, outline=0)
        if stage == 1:
            d.line((3, 4, 6, 4), fill=3)
        if stage in (2, 4):
            d.rounded_rectangle((1, 2, 8, 4), radius=1, fill=1, outline=0)
            d.point((3, 3), fill=2)
        if stage == 3:
            d.polygon([(1, 4), (3, 1), (5, 4)], fill=2, outline=1)
            d.polygon([(4, 4), (6, 2), (8, 4)], fill=2, outline=1)
        if stage == 4:
            d.pieslice((1, 0, 8, 4), 180, 360, fill=2)
            d.arc((1, 0, 8, 4), 180, 360, fill=0)
            d.point((4, 1), fill=3)
    return top


def salad_post(stage):
    if stage < 3: return fixture("S",stage)
    if stage == 3: return inlay(fixture("S",1),food("lettuce"),(10,9),(3,0))
    return inlay(fixture("S"),food("side"))


def kitchen_tile(ch, x, y, truck):
    if ch == "N": return bun_bin(), BUN_PALETTE
    if ch == "K": return steak_bin(), 3
    if ch == "R": return charcoal_grill(), 5
    supply = {"L":"lettuce", "P":"cold", "F":"mix"}
    if ch in supply:
        obj = supply[ch]
        return supply_bin(ch), COLOURS[FOOD.index(obj)]
    if ch in "HW":
        return appliance("press" if ch == "H" else "iron",0), 6
    if ch=="U": return burger_post(0),5
    if ch=="V": return mixing(0),5
    if ch in ".@":
        im = fixture("floor")
        d = ImageDraw.Draw(im)
        if truck:
            for n in (4,10): d.line((1,n,14,n),fill=2)
        else:
            for dx,dy in [(0,0),(8,8)]: d.rectangle((dx,dy,dx+7,dy+7),fill=2)
        return im, 6 if truck else 1
    if ch == "#":
        im = fixture("wall")
        d = ImageDraw.Draw(im)
        if truck and y == 0:
            im = cell(2)
            d = ImageDraw.Draw(im)
            d.rectangle((0,9,15,15),fill=1)
            d.rectangle((2,5+x%3,6,9),fill=1)
            d.line((3,7,4,7),fill=3)
        elif truck and y in (1,5):
            d.rectangle((0,0,15,15),fill=2,outline=0)
            d.line((0,3,15,3),fill=3)
            d.rectangle((0,10,15,12),fill=1)
            if y == 1:
                d.polygon([(3,5),(7,5),(5,9),(1,9)],fill=3)
        elif truck and y == 6:
            im = cell(1)
            d = ImageDraw.Draw(im)
            d.line((0,12,15,12),fill=2)
            if x in (2,7):
                d.ellipse((1,-7,14,8),fill=0,outline=2)
                d.ellipse((5,-3,10,4),fill=2,outline=1)
        elif not truck and y in (0,6):
            im = striped_wall(0)
        return im, (0 if y in (0,6) else 6) if truck else 3
    kind = "island" if ch in "IJ" else ch
    pal = {"island":2,"T":3,"D":2,"A":6,"S":0,"G":7,"X":0}[kind]
    return fixture(kind), pal


def ticket_art(kind, text):
    im = Image.new("L",(48,16))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,1,47,14),2,fill=2)
    d.line((14,2,14,13),fill=1)
    inlay(im,food(kind),(14,14),(0,1))
    # A compact 3x5 ticket font, retaining the two simultaneous 48 px tickets.
    ticket_word(d, text, 31)
    return im


def write_service_sprites(base):
    from wall_art import c_rows, gb_tile_bytes

    # OBJ has three inks. Keep the ticket's coloured paper, cream highlights
    # and dark details. Shade 3 outside the outline becomes transparent.
    icons = {
        "SOUP": object_art("soup"), "SALAD": object_art("salad"),
        "BURGER": food("burger"), "SIDE_SALAD": food("side"),
        "HOT_PANINI": food("panini"), "WAFFLE": food("waffle"),
    }
    sprites = []
    for icon in icons.values():
        stub = cell(3)
        pen = ImageDraw.Draw(stub)
        pen.rounded_rectangle((0, 0, 15, 13), 3, fill=1, outline=0)
        pen.polygon([(5, 13), (7, 15), (8, 15), (10, 13)], fill=0)
        pen.line((7, 13, 8, 13), fill=1)
        # Match ticket_art's scale, including the waffle's three grid lines.
        mark = icon.resize((14, 14), Image.Resampling.NEAREST)
        stub.paste(mark.point([1, 0, 1, 2] + [0]*252), (1, 0), mark.point(lambda v: 255 if v else 0))
        sprites.append(stub)

    header = ["// Generated by .tools/restaurant_art.py. Four tiles per 16x16 sprite.",
              "static const UBYTE dish_tiles[] = {"]
    header.extend(f"    [{item}] = {4*i}," for i, item in enumerate(icons))
    header.extend(["};", "static const UBYTE service_tiles[] = {"])
    for sprite in sprites:
        # Each hardware sprite is one 8x16 column.
        for x in (0, 8):
            for y in (0, 8):
                data = gb_tile_bytes(sprite.crop((x, y, x+8, y+8)))
                header.append("    " + ",".join(map(str, data)) + ",")
    header.append("};")
    # Reuse the HUD ink shapes. End with the face, "0:" and two blank columns for blinking.
    columns = [(8*n,224) for n in range(10)] + [(x,128) for x in (0,8,32,24,48,56)]
    clock = []
    for x,y in columns:
        glyph = base.im.crop((x,y,x+8,y+16)).point(lambda v: 2 if v else 1)
        clock.append(gb_tile_bytes(glyph.crop((0,0,8,8))) + gb_tile_bytes(glyph.crop((0,8,8,16))))
    header.extend(["static const UBYTE clock_tiles[][32] = {", *c_rows(clock), "};"])
    (ROOT / "plugins/phare/engine/include/service_tiles.h").write_text("\n".join(header) + "\n")


def new_kitchens(base, tr, graphics_only, frames):
    write_service_sprites(base)
    for name in ("fast_food","food_truck"):
        truck = name == "food_truck"
        c = Canvas(400)
        # Common HUD, digits, hand and card strips keep their runtime coordinates.
        c.im.paste(base.im,(0,0))
        c.pal.paste(base.pal,(0,0))
        rows = layout(name)
        for y,row in enumerate(rows):
            for x,ch in enumerate(row):
                im,pal = kitchen_tile(ch,x,y,truck)
                c.paste(im,x*16,y*16,pal)
        indices = range(6,14) if truck else range(6)
        for i in indices:
            if i < 11: c.paste(food(FOOD[i]), i%10*16,240+i//10*16,COLOURS[i])
        card_pictures(c,indices)
        dishes = (("panini",tr("ticket.panini")),("waffle",tr("recipe.waffle.name").upper())) if truck else (("burger",tr("recipe.burger.name").upper()),("side",tr("ticket.salad")))
        for i,(kind,word) in enumerate(dishes):
            pal = COLOURS[FOOD.index(kind)]
            c.paste(ticket_art(kind,word),48+i*48,208,pal)
        link_native_walls(c, rows, name)
        bake_stations(c, rows, frames, name)
        check_kitchen_budget(c, name)
        c.save(name)
        if graphics_only:
            continue
        path = ROOT/"project/scenes"/name/"scene.gbsres"
        scene = json.loads(path.read_text(encoding="utf-8"))
        collision = [15 if rows[y//2][x//2] not in ".@" else 0 for y in range(14) for x in range(20)]
        scene.update(height=50, collisions=runs(collision+[0]*(20*50-len(collision))))
        write_json(path,scene)
