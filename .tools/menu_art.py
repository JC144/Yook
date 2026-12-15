"""Editable four-colour title portraits and tile strips for the Yook menus."""
from textwrap import wrap

from PIL import Image, ImageDraw
from localization import MENU_ALPHABET
from draw_art import Canvas, LETTERS, ROOT, ident, label, recipe_pictures, write_json
from wall_art import gb_tile_bytes, c_rows


# Dark to light. The shared paper colour makes adjacent palettes seamless.
INK, CLAY, SAGE, SKIN = range(4)
PAPER = 3
PENS = [
    ("Papier", ("302d38", "796555", "d2b88e", "fff0cc")),
    ("Paprika", ("302d38", "9e4941", "ed7951", "fff0cc")),
    ("Sauge", ("302d38", "40645c", "8cad83", "fff0cc")),
    ("Brioche", ("302d38", "995e4c", "edb582", "fff0cc")),
]


def portrait(second):
    im = Image.new("L", (48, 40), PAPER)
    d = ImageDraw.Draw(im)
    # Each cook carries a different utensil, turned towards the wordmark.
    if second:
        d.line((32,39,42,17), fill=0, width=3)
        d.ellipse((39,9,47,19), fill=2, outline=0, width=2)
        d.line((42,12,43,11), fill=3)
    else:
        d.line((14,38,5,21), fill=0, width=3)
        d.polygon([(5,23),(1,20),(0,12),(2,9),(5,10),(10,17),(9,20)], fill=3, outline=0)
        d.line([(2,12),(4,17),(7,20)], fill=1)
    d.ellipse((10,28,37,51), fill=3, outline=0, width=2)
    d.polygon([(17,30),(23,33),(29,29),(30,33),(25,36),(27,39),(23,38),(20,34),(17,34)],
              fill=1, outline=0)
    d.line((29,35,29,39), fill=1)
    d.point((31,37), fill=0)
    if second:
        # Swept hair and a small bun under a folded toque.
        d.ellipse((29,18,37,28), fill=1, outline=0, width=2)
        d.rounded_rectangle((13,11,32,31), radius=7, fill=2, outline=0, width=2)
        d.polygon([(25,15),(33,16),(32,24),(29,24),(29,21),(26,20)], fill=0)
        d.rectangle((12,22,15,24), fill=2, outline=0)
        d.line((17,20,19,19), fill=0)
        d.point((18,22), fill=0)
        d.line((23,20,25,20), fill=0)
        d.point((23,22), fill=0)
        d.line([(19,26),(21,27),(24,25)], fill=0)
        d.polygon([(11,9),(10,5),(13,2),(19,2),(20,0),(26,0),(29,3),
                   (33,3),(36,7),(34,11),(31,12),(30,16),(14,17)], fill=3, outline=0, width=2)
        d.line([(14,12),(20,13),(31,11)], fill=1)
        d.line((25,4,26,8), fill=2)
    else:
        # Broad face, curled moustache, tall three-lobed toque.
        d.rounded_rectangle((15,13,35,31), radius=6, fill=2, outline=0, width=2)
        d.ellipse((12,20,17,26), fill=2, outline=0)
        d.rectangle((15,17,18,22), fill=0)
        d.line((22,20,24,19), fill=0)
        d.line((29,19,31,20), fill=0)
        d.point((24,22), fill=0)
        d.point((30,22), fill=0)
        d.polygon([(20,24),(23,25),(26,23),(28,24),(30,23),(33,25),(35,24),
                   (33,28),(29,27),(27,26),(25,28),(22,28)], fill=0)
        d.polygon([(15,13),(11,11),(10,7),(12,4),(18,4),(20,1),(24,0),
                   (28,1),(30,4),(34,3),(38,6),(38,10),(35,13),(34,18),(16,17)],
                  fill=3, outline=0, width=2)
        d.line([(16,13),(23,14),(34,13)], fill=1)
        d.line((18,6,20,10), fill=2)
        d.line((29,6,28,10), fill=2)
    return im


def draw_title(tr):
    c = Canvas(224)
    c.im.paste(PAPER, (0, 0, 160, 224))
    d = ImageDraw.Draw(c.im)
    # Enamel sign. The top rim masks the portraits as they rise into view.
    sign_top = 56
    d.rounded_rectangle((22,sign_top+1,139,sign_top+39), radius=10, fill=0)
    d.rounded_rectangle((20,sign_top,137,sign_top+36), radius=10, fill=2, outline=0, width=2)
    d.line((30,sign_top+3,125,sign_top+3), fill=3)
    for x in (25,132):
        d.rectangle((x,sign_top+17,x+1,sign_top+19), fill=0)
    letters = [
        ["1100011","1100011","0110110","0011100","0011100","0011100","0011100"],
        ["00000","00000","01110","11011","11011","11011","01110"],
        ["00000","00000","01110","11011","11011","11011","01110"],
        ["11000","11000","11011","11110","11100","11110","11011"],
    ]
    for shadow, colour in [(2,0),(0,3)]:
        x = 30
        for glyph in letters:
            for y,row in enumerate(glyph):
                for col,pixel in enumerate(row):
                    if pixel == "1":
                        xx, yy = x + col*4, sign_top+5 + y*4 + shadow
                        d.rectangle((xx,yy,xx+3,yy+3), fill=colour)
            x += (len(glyph[0])+1)*4
    c.tint(16,sign_top,128,40,CLAY)
    word = tr("title.start")
    label(c.im,(160-sum(4 if ch==" " else 6 for ch in word))//2,118,word,0)
    c.tint(56,112,48,16,4)  # dedicated palette, pulsed in title_tick
    for i,x in enumerate((32,80)):
        cook = portrait(i)
        for phase in (0,4):
            y = 144 + (40 if phase else 0)
            c.im.paste(cook.crop((0,0,48,40-phase)), (x,y+phase))
            c.tint(x,y,48,40,SKIN)
    c.save("titre")


def icon(kind):
    im = Image.new("L", (32,32), PAPER)
    d = ImageDraw.Draw(im)
    if kind == "book":
        d.rounded_rectangle((4,4,27,29), radius=3, fill=1, outline=0, width=2)
        d.rounded_rectangle((4,2,26,26), radius=3, fill=2, outline=0, width=2)
        d.line((9,4,9,24), fill=1)
        d.line((8,27,24,27), fill=3)
        d.arc((12,10,23,20),180,360,fill=3,width=2)
        d.line((12,16,23,16),fill=3)
        d.point((18,9), fill=3)
    elif kind == "plan":
        d.rounded_rectangle((2,2,29,29),radius=3,fill=2,outline=0,width=2)
        d.rectangle((6,6,25,25),fill=3,outline=1)
        for z in (11,20):
            d.line((z,7,z,24),fill=2)
            d.line((7,z,24,z),fill=2)
        d.rectangle((8,8,14,10),fill=1)
        d.rectangle((8,8,10,14),fill=1)
        d.rectangle((12,13,19,18),fill=2,outline=0)
        d.line((13,14,18,14),fill=3)
        d.line((14,25,17,25),fill=3)
    elif kind == "stove":
        # A stockpot over a little enamel oven, with two hotplates and a towel rail.
        d.rounded_rectangle((2,14,29,29),radius=2,fill=2,outline=0,width=2)
        d.line((1,15,30,15),fill=0,width=2)
        d.rounded_rectangle((6,21,23,26),radius=1,fill=1,outline=0)
        d.line((8,22,17,22),fill=3)
        for x in (6,11,23):
            d.rectangle((x,17,x+2,18),fill=0)
        d.rounded_rectangle((5,7,20,14),radius=3,fill=2,outline=0,width=2)
        d.line((3,8,6,8),fill=0,width=2)
        d.line((20,8,22,8),fill=0,width=2)
        d.line((6,6,19,6),fill=0)
        d.rectangle((11,4,14,5),fill=1,outline=0)
        d.line((8,9,8,11),fill=3)
        d.line((23,13,28,13),fill=1,width=2)
    elif kind == "link":
        # Two mirrored 16 px halves fit in the atlas's four remaining tiles.
        d.rounded_rectangle((1,8,11,22),radius=2,fill=2,outline=0)
        d.rectangle((3,10,9,15),fill=1,outline=0)
        d.line((3,18,6,18),fill=0)
        d.line((4,17,4,19),fill=0)
        d.point((9,17),fill=0)
        d.line([(11,15),(13,15),(13,20),(15,20)],fill=0)
        im.paste(im.crop((0,8,16,24)).transpose(Image.Transpose.FLIP_LEFT_RIGHT),(16,8))
    elif kind == "music":
        # Repeat four tiles in the two apron colours.
        d.polygon([(7,1),(9,1),(14,5),(14,9),(10,6),(10,12),(7,12)], fill=2, outline=0)
        d.line((7,1,7,12), fill=0, width=2)
        d.ellipse((1,9,10,15), fill=2, outline=0, width=2)
        d.line((4,11,5,11), fill=3)
        im.paste(im.crop((0,0,16,16)), (16,0))
        im.paste(PAPER, (0,0,16,16))
        im.paste(im.crop((16,0,32,16)), (0,8))
    elif kind == "gear":
        cog = [(12,2),(19,2),(20,6),(23,7),(26,5),(30,10),(27,13),(28,17),
               (31,19),(28,25),(24,24),(21,26),(20,30),(13,30),(12,26),
               (9,25),(5,27),(1,22),(4,18),(4,15),(1,12),(4,7),(8,8),(12,6)]
        d.polygon(cog,fill=2,outline=0,width=2)
        d.ellipse((9,9,23,23),fill=1,outline=0)
        d.ellipse((12,12,20,20),fill=3,outline=0)
    elif kind == "phare":
        d.polygon([(8,26),(11,11),(21,11),(24,26)], fill=3,outline=0,width=2)
        d.polygon([(11,17),(21,14),(22,19),(10,22)],fill=1)
        d.rectangle((10,7,22,12), fill=2,outline=0)
        d.line((14,8,14,10),fill=3)
        d.polygon([(8,7),(16,1),(24,7)],fill=2,outline=0)
        d.line((7,13,24,13),fill=0)
        d.polygon([(1,29),(6,26),(13,25),(23,25),(30,29)],fill=1,outline=0)
    elif kind == "halles":
        d.rectangle((4,11,27,28),fill=2,outline=0,width=2)
        d.rectangle((8,14,15,22),fill=1,outline=0)
        d.rectangle((18,15,24,27),fill=3,outline=0)
        d.polygon([(2,12),(6,4),(25,4),(30,12)], fill=3,outline=0,width=2)
        for x in (6,13,20):
            d.polygon([(x+2,6),(x+5,6),(x+4,11),(x,11)], fill=1)
        d.line((2,13,29,13),fill=0)
        d.line((2,29,29,29),fill=0)
    elif kind == "cloche":
        d.ellipse((5,10,26,32),fill=2,outline=0,width=2)
        d.rectangle((0,22,31,31),fill=3)
        d.rectangle((2,21,29,24),fill=1,outline=0)
        d.ellipse((13,6,18,10),fill=2,outline=0)
        d.line([(9,17),(11,14),(13,13)],fill=3,width=2)
    else:
        d.polygon([(7,10),(25,10),(23,28),(9,28)],fill=2,outline=0,width=2)
        for x in (12,16,20):
            d.line((x,14,x,24),fill=1)
        d.rectangle((12,4,20,8),fill=3,outline=0,width=2)
        d.rounded_rectangle((4,7,28,11),radius=2,fill=1,outline=0)
    return im


def star(filled, paper=3, edge=0, face=2):
    im = Image.new("L",(16,16),paper)
    d = ImageDraw.Draw(im)
    d.polygon([(7,1),(9,1),(11,5),(15,6),(15,8),(12,10),(13,15),
               (8,13),(3,15),(4,10),(0,8),(0,6),(5,5)],
              fill=face if filled else paper,outline=edge)
    if filled:
        d.line((6,6,8,4),fill=paper)
    return im


# Fit accents in the same seven rows as the capitals, including large titles.
def menu_shape(ch):
    accented = {"É":"041f101e10101f", "È":"081f101e10101f", "À":"080e111f111111",
                "Â":"0a0e111f111111", "Ô":"0a0e111111110e"}
    return accented.get(ch, LETTERS.get(ch, "00"*7))


# Keep the palette order, ordinary menu names and compact plan labels together.
TOOLS = [
    (".","floor"), ("#","wall"), ("@","chef"), ("G","pass"), ("X","bin"),
    ("I","shelf_one"), ("J","shelf_two"), ("T","tomatoes"), ("D","board"), ("M","pot"),
    ("C","cucumbers"), ("B","bowls"), ("S","salad"), ("A","plates"), ("K","steaks"),
    ("N","buns"), ("L","lettuce"), ("U","burger"), ("R","grill"), ("P","paninis"),
    ("F","mix"), ("H","press"), ("V","mixing_bowl"), ("W","iron"),
]


def plan_label(text, heading=False):
    # Seven tiles beside the preview. Narrow nine- and ten-letter words by one
    # pixel per glyph so the same full names fit both the list and the plan.
    lines = wrap(text, width=8, break_long_words=False)
    if len(lines) > 2 or any(len(line) > 10 for line in lines):
        raise ValueError(f"Plan label does not fit: {text}")
    strip = Image.new("L", (56,16), PAPER)
    pen = ImageDraw.Draw(strip)
    for i, line in enumerate(lines):
        y = 4 if heading else 2 if len(lines) == 1 else i*8
        x = 4
        for ch in line:
            columns = (4,3,2,1,0)
            if len(line) > 8 and ch != "M":
                # Preserve the centre stroke in I and T.
                columns = (4,3,2,0) if ch in "IT" else (4,3,1,0)
            for row, bits in enumerate(bytes.fromhex(menu_shape(ch))):
                for col, bit in enumerate(columns):
                    if bits & (1 << bit):
                        pen.point((x+col,y+row), 1 if heading else 0)
            x += len(columns)+1
        if x > strip.width:
            raise ValueError(f"Plan label too wide: {text}")
    return [b for y in (0,8) for x in range(0,56,8)
            for b in gb_tile_bytes(strip.crop((x,y,x+8,y+8)))]


def write_plan_labels(tr):
    names = [f"TXT_TOOL_{key.upper()}" for _, key in TOOLS]
    labels = [plan_label(tr("tool."+key)) for _, key in TOOLS]
    headings = [plan_label(tr("editor."+key), True) for key in ("tool","cell")]
    rows = ["// Generated by .tools/menu_art.py.", "#ifdef PLAN_LABEL_PIXELS",
            "static const UBYTE plan_headings[][224] = {", *c_rows(headings), "};",
            "static const UBYTE plan_names[][224] = {", *c_rows(labels), "};",
            "#else", 'static const char tools[] = "' + "".join(code for code,_ in TOOLS) + '";',
            "static const char * const tool_names[] = {" + ", ".join(names) + "};", "#endif"]
    (ROOT/"plugins/phare/engine/include/plan_labels.h").write_text("\n".join(rows)+"\n")


def draw_menu():
    # Rows 0..17 are visible. The menu copies individual strips on a selection change.
    from restaurant_art import menu_additions
    c = Canvas(528)
    c.im.paste(PAPER,(0,0,*c.im.size))
    for i,kind in enumerate(("book","gear","phare","halles","cloche","bin")):
        c.paste(icon(kind),i%5*32,144+i//5*32,(CLAY,SAGE,CLAY,SAGE,CLAY,INK)[i])
    for i in range(2):
        c.paste(star(i),32+i*16,176,CLAY)
    d = ImageDraw.Draw(c.im)
    for i in range(2):
        x = 64 + i*8
        for y in range(7):
            n = abs(3-y) if i == 0 else 3-abs(3-y)
            d.line((x+2+n,176+y,x+3+n,176+y),fill=0)
        # Centre the eight ink rows inside each two-tile carousel arrow strip.
        for y in range(8):
            step = min(y,7-y)
            n = 3-step if i == 0 else step
            x0 = i*8+2+n
            d.line((x0,260+y,x0+1,260+y),fill=0)
    # Glyph number is its index in this alphabet. One cell per glyph.
    for i, ch in enumerate(MENU_ALPHABET):
        for y, bits in enumerate(bytes.fromhex(menu_shape(ch))):
            for x in range(5):
                if bits & (16 >> x):
                    d.point(((i%20)*8+1+x, 209+(i//20)*8+y), 1)
    # A sage tick follows the last glyph on row 28.
    d.line([(41,227),(43,229),(46,225)], fill=1, width=2)
    c.tint(40,224,8,8,SAGE)
    recipe_pictures(c, CLAY, SAGE, SKIN, INK)
    menu_additions(c)
    c.paste(icon("plan"),64,400,SKIN)
    c.paste(icon("stove"),96,400,CLAY)
    c.paste(icon("link"),128,400,SAGE)
    c.paste(icon("music"),0,432,CLAY)
    c.tint(16,432,16,16,SAGE)
    c.save("menu")
    # Store doubled glyph rows in ROM. A named kitchen can use any combination
    # without keeping another font or a strip per restaurant in background VRAM.
    rows = []
    for ch in MENU_ALPHABET:
        expanded = []
        for bits in bytes.fromhex(menu_shape(ch)):
            row = sum(3 << (2*i) for i in range(5) if bits & (1<<i))
            expanded.append(f"0x{row:03x}")
        rows.append("    {" + ",".join(expanded) + "}, // " + ch)
    path = ROOT/"plugins/phare/engine/include/menu_lettering.h"
    path.write_text("// Generated by .tools/menu_art.py from the menu font.\n"
                    "static const UWORD title_letters[][7] = {\n" + "\n".join(rows) + "\n};\n",
                    encoding="utf-8")


def draw_frontend(tr, graphics_only):
    if not graphics_only:
        for i,(name,colours) in enumerate(PENS):
            write_json(ROOT/f"project/palettes/yook_{i}.gbsres",
                       dict(_resourceType="palette",id=ident(f"ui/{i}"),name=name,colors=colours[::-1]))
    draw_title(tr)
    draw_menu()
    write_plan_labels(tr)
