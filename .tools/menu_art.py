"""Editable four-colour title portraits and tile strips for the Yook menus."""
from PIL import Image, ImageDraw
from draw_art import Canvas, ROOT, ident, label, recipe_pictures, write_json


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


def draw_title():
    c = Canvas(224)
    c.im.paste(PAPER, (0, 0, 160, 224))
    d = ImageDraw.Draw(c.im)
    # Enamel sign. The top rim masks the portraits as they rise into view.
    d.rounded_rectangle((22,65,139,103), radius=10, fill=0)
    d.rounded_rectangle((20,64,137,100), radius=10, fill=2, outline=0, width=2)
    d.line((30,67,125,67), fill=3)
    for x in (25,132):
        d.rectangle((x,81,x+1,83), fill=0)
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
                        xx, yy = x + col*4, 69 + y*4 + shadow
                        d.rectangle((xx,yy,xx+3,yy+3), fill=colour)
            x += (len(glyph[0])+1)*4
    c.tint(16,64,128,40,CLAY)
    label(c.im,65,118,"START",0)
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


def draw_menu():
    # Rows 0..17 are visible. The menu copies individual strips on a selection change.
    from restaurant_art import menu_additions
    c = Canvas(464)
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
    # Glyph number is its index in this alphabet. One cell per glyph.
    for i,ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 /:É"):
        label(c.im, (i%20)*8+1,209+(i//20)*8,"E" if ch=="É" else ch,1)
        if ch=="É":
            d.point(((i%20)*8+4,208+(i//20)*8), fill=1)
    for i,(word,scale) in enumerate([("CAMPAIGN",2),("SETTINGS",2),("LE PHARE",2),
                                     ("LES HALLES",2),("NIVEAU 1",2),("NIVEAU 2",2),
                                     ("NIVEAU 3",2),("EFFACER",2),("ANNULER",2)]):
        width = sum(4 if ch==" " else 6 for ch in word)*scale-scale
        label(c.im,(160-width)//2,225+i*16,word,0,scale)
    recipe_pictures(c, CLAY, SAGE, SKIN, INK)
    menu_additions(c)
    c.save("menu")


def draw_frontend():
    for i,(name,colours) in enumerate(PENS):
        write_json(ROOT/f"project/palettes/yook_{i}.gbsres",
                   dict(_resourceType="palette",id=ident(f"ui/{i}"),name=name,colors=colours[::-1]))
    draw_title()
    draw_menu()
