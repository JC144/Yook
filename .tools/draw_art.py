"""Rebuild the editable GB Studio PNGs and their per-tile colour assignments."""
from itertools import groupby
from pathlib import Path
import json
import uuid

from PIL import Image, ImageDraw
from localization import LANGUAGES, TICKET_FONT, load_catalog, write_header
from wall_art import FRONT_Y, cabinet_tile, kitchen_palette

ROOT = Path(__file__).resolve().parents[1]
GB = ["#071821", "#306850", "#86c06c", "#e0f8cf"]
HUD_TEXT_Y = 134  # Seven-pixel glyphs centered on the clock at y=137.
PALETTES = [
    ("Quai", ["172d40", "36566b", "7eacac", "fff0cf"]),
    ("Carrelage", ["394553", "a47865", "d9ad86", "f7d8ac"]),
    ("Boiserie", ["263749", "795349", "bc865b", "f3c88a"]),
    ("Tomates", ["3c3440", "934547", "e86b4e", "ffe5ac"]),
    ("Jardin", ["203c43", "457467", "96b961", "e9edb7"]),
    ("Cuivre", ["363744", "995843", "df9457", "ffe8b1"]),
    ("Encre", ["172d40", "36566b", "88baba", "fff0cf"]),
    ("Billet", ["393541", "97644d", "d99a68", "ffdfa0"]),
]
FLOOR = json.loads((ROOT / "story-editor/kitchens.json").read_text(encoding="utf-8"))["plans"]["quay"]


def ident(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "phare.gbc/" + name))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def runs(values):
    def run(v, n):
        return f"{v:02x}" + ("!" if n == 1 else f"{n:x}+")
    return "".join(run(v, len(list(g))) for v, g in groupby(values))


# Five columns by seven pixels. Narrow glyphs keep labels legible at 1x.
LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", [
    "0e11111f111111","1e11111e11111e","0f10101010100f","1e11111111111e",
    "1f10101e10101f","1f10101e101010","0f10101711110f","1111111f111111",
    "0e04040404040e","0702020212120c","11121418141211","1010101010101f",
    "111b1515111111","11191915131311","0e11111111110e","1e11111e101010",
    "0e11111115120d","1e11111e141211","0f10100e01011e","1f040404040404",
    "1111111111110e","11111111110a04","1111111515150a","11110a040a1111",
    "11110a04040404","1f01020408101f","0e11131519110e","040c040404040e",
    "0e11010204081f","1e01010e01011e","02060a121f0202","1f10101e01011e",
    "0e10101e11110e","1f010204080808","0e11110e11110e","0e11110f01010e",
]))
LETTERS.update({":": "00040000000400", "/": "01010204081010", "+": "0004041f040400",
                ">": "00080402040800", "!": "04040404040004", "-": "0000000e000000"})


def label(im, x, y, msg, ink=3, scale=1):
    d = ImageDraw.Draw(im)
    for ch in msg.upper():
        if ch in "ÉÈÊÀ":
            d.point((x + 3*scale, y - 2*scale), ink)
            d.point((x + 2*scale, y - scale), ink)
            ch = "A" if ch == "À" else "E"
        for row, bits in enumerate(bytes.fromhex(LETTERS.get(ch, "00"*7))):
            for col in range(5):
                if bits & (16 >> col):
                    xx, yy = x + col*scale, y + row*scale
                    d.rectangle((xx, yy, xx+scale-1, yy+scale-1), fill=ink)
        x += (4 if ch == " " else 6)*scale


def cell(fill=0):
    return Image.new("L", (16, 16), fill)


def object_art(kind):
    im = cell()
    d = ImageDraw.Draw(im)
    if kind == "tomato":
        d.ellipse((2,4,13,14), fill=1, outline=3)
        d.ellipse((3,4,12,12), fill=2)
        d.line((4,7,5,6),fill=3)
        d.line([(4,3),(7,5),(9,2)], fill=1, width=2)
    elif kind == "cucumber":
        d.line((4,12,11,4),fill=1,width=7)
        d.line((3,11,10,3),fill=2,width=5)
        d.line((4,10,10,4),fill=3)
        for x,y in [(5,11),(8,8),(10,6)]: d.point((x,y),1)
    elif kind in ("cut_t","cut_c"):
        for x,y in [(2,8),(6,5),(9,9)]:
            if kind=="cut_c":
                d.ellipse((x,y,x+5,y+4),fill=2,outline=3)
                d.point((x+3,y+2),1)
            else:
                d.polygon([(x,y+3),(x+3,y),(x+5,y+4)], fill=2, outline=3)
    elif kind == "plate":
        d.ellipse((0,5,15,12), fill=2, outline=3)
        d.ellipse((2,6,13,10), fill=3, outline=1)
    elif kind == "bowl":
        d.polygon([(1,5),(14,5),(12,11),(9,13),(6,13),(3,11)], fill=2, outline=3)
        d.ellipse((1,3,14,8), fill=1, outline=3)
    elif kind in ("soup","salad"):
        if kind=="soup":
            for x in (4,8,11):d.line([(x,4),(x+1,2),(x,1)],fill=3)
            d.polygon([(1,7),(14,7),(12,12),(9,14),(6,14),(3,12)], fill=2, outline=3)
            d.line((3,8,12,8),fill=1)
        else:
            d.ellipse((0,6,15,13),fill=3)
            d.ellipse((2,7,13,11),fill=1)
            for x,y in [(3,6),(7,4),(10,7),(5,8)]:
                d.ellipse((x,y,x+3,y+3),fill=2,outline=3)
    return im


ITEMS = ["", "tomato", "cucumber", "cut_t", "cut_c", "soup", "salad", "plate", "bowl"]
ITEM_PAL = [0,3,4,3,4,5,4,6,6]


def trash_opening(size):
    opening = Image.new("L", (size, size), 0)
    pen = ImageDraw.Draw(opening)
    middle = size // 2
    pen.rectangle((0, middle + 1, size - 1, size - 1), fill=1)
    # Stagger the transition between the two darkest Game Boy shades.
    for y in (middle - 1, middle):
        for x in range(y % 2, size, 2):
            pen.point((x, y), fill=1)
    return opening


def fixture(kind, stage=0):
    countertop = kind in ("island", "T", "C", "D", "A", "B", "S", "G", "X")
    im = cabinet_tile() if countertop else cell(1)
    d = ImageDraw.Draw(im)
    def box(rect, colour, edge=None): d.rectangle(rect,fill=colour,outline=edge)
    def ln(points, colour): d.line(points,fill=colour)
    if kind=="floor":
        box((0,0,15,15),3)
        ln((0,15,0,0,15,0),2)
    elif kind=="wall":
        box((0,0,15,15),1,0)
        box((1,1,14,10),2)
        ln((1,1,14,1),3)
        box((1,11,14,12),0)
        ln((3,14,12,14),2)
        ln((2,3,6,3),3)
        ln((8,8,12,8),1)
    elif kind=="island":
        # A square well like the overhead shelf, with its wood above the palette change at row 8.
        box((0,0,15,11),3)
        d.rounded_rectangle((2,0,13,11), radius=2, fill=0)
        d.rounded_rectangle((3,1,12,10), radius=2, fill=3)
        d.rounded_rectangle((4,2,11,8), radius=1, fill=0)
        box((4,2,11,7),1)
    elif kind in ("T","C"):
        # One large item per bin. The stem and diagonal are legible at 1x.
        box((1,0,14,11),1,0)
        box((2,1,13,9),3)
        if kind=="T":
            d.ellipse((3,2,12,10),fill=2,outline=0)
            d.line([(5,1),(7,3),(10,1)],fill=1,width=2)
            d.line((5,5,6,4),fill=3)
        else:
            d.line((4,8,11,3),fill=0,width=5)
            d.line((4,7,10,3),fill=2,width=3)
            d.line((6,5,9,3),fill=3)
        ln((2,10,13,10),1)
    elif kind=="D":
        d.rounded_rectangle((1,2,14,10),radius=2,fill=2,outline=1)
        ln((3,3,6,3),3)
        if stage:
            obj = object_art(("tomato" if stage<5 else "cucumber") if stage in (1,5)
                             else ("cut_t" if stage<5 else "cut_c"))
            small=obj.resize((10,10),Image.Resampling.NEAREST)
            im.paste(small,(3,1),small.point(lambda v: 255 if v else 0))
            for x in range((stage-1)%4+1):box((2+x*3,9,3+x*3,10),0)
        else:
            d.polygon([(4,9),(8,4),(11,4),(8,8)],fill=3,outline=0)
            ln((3,10,5,8),0)
    elif kind=="M":
        box((0,0,15,15),3)
        # Two grate teeth leave daylight between the curved pot and the cooker.
        box((1,10,14,11),0)
        for x in (4,10): ln((x,9,x+1,9),0)
        ln((3,10,5,10),1)
        d.point((12,10),3)
        ln((0,4,2,4),1)
        ln((13,4,15,4),1)
        d.polygon([(2,2),(13,2),(13,5),(12,6),(11,7),(10,8),
                   (5,8),(4,7),(3,6),(2,5)],fill=1,outline=0)
        d.polygon([(3,3),(11,3),(11,5),(9,7),(6,7),(4,6),(3,5)],fill=2)
        ln((3,5,4,6),3)
        ln((9,7,10,7),1)
        d.ellipse((2,1,13,4),fill=0,outline=1)
        d.arc((2,1,13,4),0,180,fill=2)
        if stage in (1,2):
            for x,y in [(5,2),(8,3),(10,2)]:d.point((x,y if stage==1 else 5-y),3)
        if stage in (3,4):
            for x in (4,9):
                drift = 1 if stage == 3 else -1
                ln([(x,4),(x+drift,3),(x-drift,1),(x,0)],1)
        if stage==5:
            d.polygon([(2,4),(3,1),(6,2),(8,0),(11,2),(13,2),(13,5)], fill=0)
            ln((5,2,6,3),1)
            ln((9,1,10,2),1)
    elif kind in ("A","B","S"):
        if kind in ("A","B"):
            dish = object_art("plate" if kind=="A" else "bowl")
            mask = dish.point(lambda v: 255 if v else 0)
            for offset in (2,0,-2):
                im.paste(dish,(0,offset),mask)
        elif stage:
            dish = object_art("salad" if stage==4 else "plate")
            im.paste(dish,(0,-1),dish.point(lambda v: 255 if v else 0))
            if stage in (2,3):
                food = object_art("cut_t" if stage==2 else "cut_c").resize((12,12),Image.Resampling.NEAREST)
                im.paste(food,(2,-2),food.point(lambda v: 255 if v else 0))
    elif kind=="G":
        box((0,0,15,FRONT_Y-1),3)
        # A narrow plunger, polished dome and undercut foot at native resolution.
        ln((7,1,9,1),0)
        d.point((8,2),0)
        d.polygon([(3,7),(4,5),(6,3),(10,3),(12,5),(13,7)],fill=2,outline=0)
        ln([(5,5),(6,4),(7,4)],3)
        ln([(11,4),(11,5),(12,6)],1)
        ln((4,7,12,7),1)
        for x in (5,11): d.point((x,8),1)
        ln((4,9,12,9),0)
    elif kind=="X":
        box((0,0,15,FRONT_Y-1),3)
        im.paste(trash_opening(10), (3,1))
    return im


class Canvas:
    def __init__(self, h):
        self.im = Image.new("L",(160,h))
        self.pal = Image.new("L",(20,h//8))

    def tint(self,x,y,w,h,p):
        self.pal.paste(p,(x//8,y//8,(x+w+7)//8,(y+h+7)//8))

    def paste(self,im,x,y,p):
        self.im.paste(im,(x,y))
        self.tint(x,y,*im.size,p)

    def save(self,name):
        path=ROOT/"assets/backgrounds"/(name+".png")
        path.parent.mkdir(parents=True,exist_ok=True)
        img = self.im.convert("P")
        img.putpalette([int(c[i:i+2],16) for c in GB for i in (1,3,5)] + [0]*756)
        img.convert("RGB").save(path)
        w,h=self.im.size
        colors = self.pal
        if name in ("cuisine","fast_food","food_truck","atelier"):
            colors = colors.point(kitchen_palette)
        write_json(Path(str(path)+".gbsres"),dict(_resourceType="background",id=ident("bg/"+name),
            name=name,symbol="bg_"+name,tileColors=runs(colors.tobytes()),filename=path.name,
            width=w//8,height=h//8,imageWidth=w,imageHeight=h,autoColor=False))




def ticket_word(draw, text, center):
    left = center - len(text)*2
    for i, ch in enumerate(text):
        for y, row in enumerate(TICKET_FONT[ch]):
            for x in range(3):
                if int(row) & (4 >> x):
                    draw.point((left+i*4+x, 5+y), 0)


def ticket(n, text):
    im=Image.new("L",(48,16))
    if n:
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((0,1,47,14),radius=2,fill=2)
        d.line((15,2,15,13),fill=1)
        obj=object_art("soup" if n==1 else "salad")
        im.paste(obj,(0,0),obj.point(lambda v:255 if v else 0))
        ticket_word(d, text, 32)
    return im


def digits(c,y,ink=3):
    for n in range(10):label(c.im,n*8+1,y,str(n),ink)


def recipe_pictures(c, tomato, garden, copper, dishes):
    # Both scenes keep the recipe pictograms at the same off-screen coordinates.
    for kind, x, y, pal in [
        ("cut_t",16,22,tomato), ("cut_c",18,22,garden), ("pot",10,24,copper),
        ("bowl",12,24,dishes), ("plate",14,24,dishes),
        ("soup",16,24,copper), ("salad",18,24,garden),
    ]:
        if kind == "pot":
            img = fixture("M",3)
        else:
            img = object_art(kind).point(lambda v: (3,1,2,0)[v%4])
        c.paste(img, x*8, y*8, pal)


def kitchen(tr, frames, previews):
    c=Canvas(248)
    for y,row in enumerate(FLOOR):
        for x,ch in enumerate(row):
            kind = {"#":"wall", "I":"island", "J":"island", ".":"floor", "@":"floor"}.get(ch,ch)
            pal={"wall":0,"island":2,"floor":1,"T":3,"C":4,"M":5,"D":2,"S":0,"A":6,"B":6,"G":7,"X":0}[kind]
            tile = fixture(kind)
            d = ImageDraw.Draw(tile)
            # Brass-edged portholes face the sea along the south wall.
            if y==6 and x in (2,5,8):
                d.ellipse((2,0,13,11), fill=0, outline=3)
                d.ellipse((4,2,11,9), fill=1, outline=2)
                d.line([(5,7),(7,6),(10,7)],fill=2)
                d.point((7,4),3)
            elif kind=="wall" and y in (0,6):
                for pin in (2,13):d.point((pin,3),0)
                d.line((2,8,7,8),1)
            elif kind=="floor" and (x+2*y)%5==0:
                d.line([(1,12),(3,12),(5,14)],fill=2)
            c.paste(tile,x*16,y*16,pal)
    label(c.im,2,117,tr("hud.tickets"),2)
    tickets = [ticket(0, ""), ticket(1, tr("ticket.soup")), ticket(2, tr("ticket.salad"))]
    c.paste(tickets[1],56,112,5)
    c.paste(tickets[2],112,112,4)
    d=ImageDraw.Draw(c.im)
    d.ellipse((1,132,11,142),outline=2)
    d.line([(6,133),(6,137),(9,137)],fill=3)
    for x,msg in [(16,"2"),(24,":"),(32,"0"),(40,"0"),(64,"0"),(72,"/"),(80,"6")]:
        label(c.im,x+1,HUD_TEXT_Y,msg)
    label(c.im,109,HUD_TEXT_Y,tr("hud.hand"),2)
    for i,kind in enumerate(ITEMS):c.paste(object_art(kind),i*16,144,ITEM_PAL[i])
    awning = fixture("wall")
    market = ImageDraw.Draw(awning)
    for x in (1,5,9):
        market.rectangle((x,1,x+1,6),fill=3)
        market.rectangle((x+2,1,min(x+3,14),7),fill=2)
    market.rectangle((13,1,14,6),fill=3)
    market.rectangle((2,9,13,12),fill=0)
    from wall_art import check_kitchen_budget, connected_wall, link_native_walls, neighbor_mask, write_wall_assets
    c.paste(connected_wall(awning, "market", neighbor_mask(FLOOR,2,6)),144,144,4)
    from restaurant_art import kitchen_tile
    stripes, stripes_pal = kitchen_tile("#", 0, 0, False)
    metal, metal_pal = kitchen_tile("#", 0, 1, True)
    write_wall_assets(ROOT, [(fixture("wall"), "plain", 2), (stripes, "stripes", stripes_pal),
                             (metal, "metal", metal_pal), (fixture("wall"), "plain", 0),
                             (awning, "market", 4)], PALETTES, previews)
    link_native_walls(c, FLOOR, "quay")
    from wall_art import bake_stations
    from restaurant_art import layout
    bake_stations(c, layout("quay"), frames)
    for i,pal in enumerate([0,5,4]):c.paste(tickets[i],48*i,208,pal)
    hud_glyph_y = 224 + HUD_TEXT_Y % 8
    digits(c,hud_glyph_y)
    # The ! has ink at x+2. Center it on pixels 137-138 in the gap [132,144).
    for x in (79,80):
        label(c.im,x,hud_glyph_y,"!",3)
    recipe_pictures(c, 3, 4, 5, 6)
    check_kitchen_budget(c, "cuisine")
    c.save("cuisine")
    return c


def result(won, tr):
    from menu_art import CLAY, PAPER, star
    c=Canvas(184)
    c.im.paste(PAPER,(0,0,*c.im.size))
    label(c.im,60,8 if won else 24,tr("result.service"),1)
    msg=tr("result.won") if won else tr("result.expired")
    width=sum(4 if ch==" " else 6 for ch in msg)*2-2
    label(c.im,(160-width)//2,27 if won else 46,msg,0,2)
    if won:
        for i in range(2):
            c.paste(star(i),16*i,152,CLAY)
    label(c.im,16,96,tr("result.served"),1)
    label(c.im,121,96,"/",0)
    if won:
        label(c.im,16,120,tr("result.remaining"),1)
        label(c.im,121,120,":",0)
    digits(c,144,0)
    label(c.im,16,168,tr("result.trial_time"),1)
    label(c.im,121,168,":",0)
    c.save("victoire" if won else "depart")


def chef():
    # Front, back, profile. GB Studio mirrors the profile for the left direction.
    img=Image.new("RGB",(48,16),"#65ff00")
    for n in range(3):
        im=Image.new("RGB",(16,16),"#65ff00")
        d=ImageDraw.Draw(im)
        ink,scarf,white=GB[0],GB[2],GB[3]
        d.rectangle((3,10,12,13),fill=white,outline=ink)
        d.rectangle((4,14,6,15),fill=ink)
        d.rectangle((9,14,11,15),fill=ink)
        d.rectangle((4,4,11,10),fill=scarf,outline=ink)
        if n!=1:
            d.rectangle((6 if n==0 else 9,6,12 if n==2 else 10,8),fill=white)
            d.point((7 if n==0 else 11,7),ink)
            if n==0:d.point((10,7),ink)
        d.line((4,10,11,10),fill=scarf)
        d.line((8,11,9,12),fill=scarf)
        d.rounded_rectangle((2,0,13,5),radius=2,fill=white,outline=ink)
        d.line((4,5,11,5),fill=white)
        d.point((6,2),scarf)
        d.point((10,3),scarf)
        img.paste(im,(16*n,0))
    path=ROOT/"assets/sprites/chef.png"
    path.parent.mkdir(parents=True,exist_ok=True)
    img.save(path)


def generate(lang, *, graphics_only=False, previews=True):
    catalog = load_catalog()
    from story_campaign import generate as generate_story
    generate_story(catalog, lang)
    def tr(key):
        return catalog[key][lang]

    write_header(catalog, lang, ROOT)
    if not graphics_only:
        for i,(name,shades) in enumerate(PALETTES):
            write_json(ROOT/f"project/palettes/quai_{i}.gbsres",
                       dict(_resourceType="palette",id=ident("pal/"+str(i)),name=name,colors=shades[::-1]))
    from menu_art import draw_frontend
    draw_frontend(tr, graphics_only)
    from restaurant_art import new_kitchens, workshop_kitchen
    from fixture_art import project_drawings
    frames = project_drawings(ROOT)
    base = kitchen(tr, frames, previews)
    new_kitchens(base, tr, graphics_only, frames)
    workshop_kitchen(base, tr, graphics_only, frames, previews)
    result(True, tr)
    result(False, tr)
    if not graphics_only:
        chef()

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=LANGUAGES, default="fr")
    parser.add_argument("--graphics-only", action="store_true", help="preserve scenes, sprites and non-cabinet palettes")
    parser.add_argument("--rom-only", action="store_true", help="skip web previews and asset board")
    args = parser.parse_args()
    generate(args.lang, graphics_only=args.graphics_only, previews=not args.rom_only)
