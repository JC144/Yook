"""16 px fixtures, food and floor plans shared with the service engine."""
import json
import re
from PIL import Image, ImageDraw, ImageOps
from wall_art import check_kitchen_budget, gb_tile_bytes, link_native_walls, striped_wall, write_worktop_assets
from draw_art import Canvas, PALETTES, ROOT, cell, fixture, object_art, ticket_word, runs, write_json, ident


FOOD = ("bun", "raw", "steak", "lettuce", "burger", "side", "cold", "panini",
        "mix", "batter", "waffle", "press", "iron", "clock")
COLOURS = (5, 3, 2, 4, 5, 4, 2, 5, 7, 5, 5, 6, 6, 7)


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
        d.polygon([(1,8),(3,4),(9,2),(14,5),(14,9),(10,13),(4,13),(1,11)],
                  fill=2 if kind == "raw" else 1, outline=3)
        if kind == "raw":
            d.line([(3,9),(6,9),(8,6),(12,5)],fill=3)
        else:
            for x in (4,7,10): d.line((x,9,x+2,6),fill=2)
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
            for x in (4,9): d.line([(x,4),(x+1,2),(x+stage%2,0)],fill=3)
    elif stage == 5:
        d.ellipse((2,5,13,11),fill=0,outline=1)
        d.line([(4,9),(6,6),(8,8),(10,6)],fill=1)
    d.point((12,13),3)
    return im


def steak_bin():
    im = cell()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,15,14), 2, fill=1)
    d.rounded_rectangle((1,1,14,11), 2, fill=3)
    # Two overlapping cuts on butcher paper. The top cut has a fork of pale fat.
    d.ellipse((2,2,10,7), fill=2, outline=1)
    d.line((4,4,6,3), fill=3)
    d.rounded_rectangle((2,4,13,10), 3, fill=1, outline=0)
    d.ellipse((3,4,12,9), fill=2)
    d.line([(4,7),(6,7),(8,5),(10,5)], fill=3)
    d.point((8,7), fill=3)
    d.line((1,11,14,11), fill=3)
    d.line((5,13,10,13), fill=0)
    return im


def charcoal_grill(stage=0):
    im = cell()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,3,15,15), 2, fill=1, outline=0)
    d.rectangle((1,4,14,12), fill=0)
    d.line((2,3,13,3), fill=2)
    for x in (1,14):
        d.line((x,4,x,12), fill=1)
    for x in (2,5,10,13):
        d.line((x,4,x,12), fill=1)
    d.line((1,13,14,13), fill=2)
    # Embers sit under the last row of the full-depth grate.
    d.line([(2,15),(3,14),(4,14),(5,15),(6,14)], fill=2)
    if stage:
        d.point((3 + stage%2,14), fill=3)
        d.ellipse((2,4,13,10), fill=0 if stage == 5 else 1)
        if stage in (1,2):
            d.ellipse((3,4,12,8), fill=2)
            d.line([(4,7),(6,7),(8,5),(10,5)], fill=3)
            d.point((2 if stage == 1 else 13,6), fill=3)
        elif stage == 5:
            d.ellipse((2,4,13,10), fill=0, outline=1)
            d.line((6,7,8,6), fill=1)
            d.point((10,7), fill=2)
        else:
            d.ellipse((3,4,12,8), fill=2)
            for x in (4,7,10):
                d.line((x,7,x+2,5), fill=0)
        if stage >= 3:
            drift = stage % 2
            d.line([(5,4),(4+drift,3),(4+drift,2),(5+drift,1)], fill=3)
            if stage >= 5:
                # Broader curls read as smoke even when the frame is still.
                d.line([(9,4),(11-drift,3),(11-drift,2),(9-drift,1),(10-drift,0)],
                       fill=2, width=2)
    # Both halves of the firebox share one 8 px tile on the cartridge.
    im.paste(ImageOps.mirror(im.crop((0,8,8,16))), (8,8))
    return im


def write_grill_tiles():
    # The upper grate and two mirrored halves of the firebox use three VRAM slots.
    frames = []
    for stage in range(8):
        im = charcoal_grill(stage)
        data = []
        for x,y in ((0,0),(8,0),(0,8)):
            data.extend(gb_tile_bytes(im.crop((x,y,x+8,y+8))))
        frames.append("    {" + ",".join(f"0x{v:02x}" for v in data) + "},")
    path = ROOT / "plugins/phare/engine/include/grill_tiles.h"
    path.write_text("// Generated by .tools/restaurant_art.py.\n"
                    "static const UBYTE grill_pixels[][48] = {\n" + "\n".join(frames) +
                    "\n};\n", encoding="ascii")


def mixing(stage):
    im = fixture("S")
    inlay(im, object_art("bowl") if stage < 4 else food("batter"))
    d = ImageDraw.Draw(im)
    d.line((8,7,12-(stage%2)*2,1),fill=0,width=2)
    if stage:
        for i in range(stage): d.rectangle((2+i*3,11,3+i*3,12),fill=0)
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
    # Give supply bins a common base to fit the plan in the menu's tileset.
    for i, (code, im, pal) in enumerate(workshop_tools()):
        if code in "TCLPF":
            im.paste(fixture("S").crop((0,8,16,16)), (0,8))
        c.paste(im, i%10*16, 464+i//10*16, (0,0,3,1,2,3,0,1)[pal])


def workshop_tools():
    codes = (ROOT/"plugins/phare/engine/include/workshop.h").read_text()
    codes = re.search(r'#define TOOL_CODES "([^"]+)"', codes).group(1)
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
            im, pal = kitchen_tile({"R":"M", "V":"D"}.get(code, code), 3, 3, code == "V")
            yield code, im, pal


def workshop_kitchen(base, tr, graphics_only):
    cooking = [("M", fixture("M", n)) for n in range(6)] + [("R", charcoal_grill(n)) for n in range(8)]
    write_worktop_assets(ROOT, workshop_tools(), PALETTES, cooking)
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
    for i in range(5):
        c.paste(burger_post(i), i*16, 288, 5)
        c.paste(mixing(i), i*16, 272, 5)
    for i, (_, im, pal) in enumerate(workshop_tools()):
        c.paste(im, i%10*16, 304+i//10*16, pal)
    # Stage indicators for each independent custom appliance.
    for i in range(1,6):
        im = cell(0).crop((0,0,8,8))
        d = ImageDraw.Draw(im)
        if i < 3:
            d.ellipse((1,1,6,6),outline=3)
            d.line([(3,2),(3,4),(3+i,4)],fill=2)
        elif i < 5:
            d.line([(0,4),(2,6),(6,1)],fill=3,width=2)
            if i == 4: d.point((7,0),3)
        else:
            d.line((1,1,6,6),fill=3,width=2)
            d.line((1,6,6,1),fill=3,width=2)
        c.paste(im,i*8,352,3 if i==5 else 4 if i>=3 else 5)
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
    header = (ROOT/"plugins/phare/engine/include/kitchen_layouts.h").read_text()
    rows = re.findall(r'"([^"]+)"',header.split(name+"_layout[] =",1)[1].split(";",1)[0])
    assert len(rows)==7 and all(len(row)==10 for row in rows)
    return rows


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


def salad_post(stage):
    if stage < 3: return fixture("S",stage)
    if stage == 3: return inlay(fixture("S",1),food("lettuce"),(10,9),(3,0))
    return inlay(fixture("S"),food("side"))


def kitchen_tile(ch, x, y, truck):
    if ch == "N": return bun_bin(), 5
    if ch == "K": return steak_bin(), 3
    if ch == "M": return charcoal_grill(), 5
    supply = {"L":"lettuce", "P":"cold", "F":"mix"}
    if ch in supply:
        obj = supply[ch]
        return inlay(fixture("S"), food(obj)), COLOURS[FOOD.index(obj)]
    if ch in "HW":
        return appliance("press" if ch == "H" else "iron",0), 6
    if ch=="U": return burger_post(0),5
    if ch=="D" and truck: return mixing(0),5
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
    pal = {"island":2,"T":3,"D":2,"A":6,"S":2,"G":7,"X":0}[kind]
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


def new_kitchens(base, tr, graphics_only):
    write_grill_tiles()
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
            c.paste(inlay(fixture("island"),food(kind)),96+i*16,176,pal)
        if truck:
            for i in range(6):
                c.paste(appliance("press",i),i*16,176,6)
                c.paste(appliance("iron",i),i*16,272,6)
        else:
            # The grill streams its own pixels. Omit the inherited soup-pot strip.
            c.im.paste(0,(0,176,96,192))
        for i in range(5):
            if truck: c.paste(mixing(i),i*16,160,5)
            else:
                c.paste(burger_post(i),i*16,288,5)
                c.paste(salad_post(i),i*16,192,(2,2,3,4,4)[i])
        link_native_walls(c, rows, name)
        check_kitchen_budget(c, name)
        c.save(name)
        if graphics_only:
            continue
        path = ROOT/"project/scenes"/name/"scene.gbsres"
        scene = json.loads(path.read_text(encoding="utf-8"))
        collision = [15 if rows[y//2][x//2] not in ".@" else 0 for y in range(14) for x in range(20)]
        scene.update(height=50, collisions=runs(collision+[0]*(20*50-len(collision))))
        write_json(path,scene)
