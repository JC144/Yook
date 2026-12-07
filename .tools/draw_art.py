"""Rebuild the editable GB Studio PNGs and their per-tile colour assignments."""
from itertools import groupby
from pathlib import Path
import json
import uuid

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
GB = ["#071821", "#306850", "#86c06c", "#e0f8cf"]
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
FLOOR = ["##T#D#C###", "B........#", "M........G", "#...II...#",
         "S........X", "A...@....#", "##########"]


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


def fixture(kind, stage=0):
    im = cell(1)
    d = ImageDraw.Draw(im)
    def box(rect, colour, edge=None): d.rectangle(rect,fill=colour,outline=edge)
    def ln(points, colour): d.line(points,fill=colour)
    if kind=="floor":
        box((0,0,15,15),2)
        box((1,1,15,15),3)
        ln((1,15,15,15),2)
        for x,y in [(4,5),(12,11)]: d.point((x,y),2)
    elif kind in ("wall","island"):
        box((0,0,15,15),1,0)
        box((1,1,14,10),2)
        ln((1,1,14,1),3)
        box((1,11,14,12),0)
        ln((3,14,12,14),2)
        if kind=="island":
            d.ellipse((3,2,12,8),outline=3)
            ln((6,7,10,7),1)
        else:
            ln((2,3,6,3),3)
            ln((8,8,12,8),1)
    elif kind in ("T","C"):
        box((0,0,15,15),0)
        box((1,1,14,13),1,3)
        for x,y in [(2,4),(8,3),(5,8)]:
            if kind=="T":
                d.ellipse((x,y,x+5,y+4),fill=2,outline=0)
                d.point((x+2,y+1),3)
            else:
                d.line((x,y+3,x+4,y),fill=2,width=3)
                d.point((x+3,y),3)
        box((1,12,14,14),2,1)
    elif kind=="D":
        box((0,0,15,15),0)
        d.rounded_rectangle((1,2,14,13),radius=2,fill=2,outline=3)
        ln((3,11,6,8),1)
        if stage:
            obj = object_art(("tomato" if stage<5 else "cucumber") if stage in (1,5)
                             else ("cut_t" if stage<5 else "cut_c"))
            small=obj.resize((10,10),Image.Resampling.NEAREST)
            im.paste(small,(3,1),small.point(lambda v: 255 if v else 0))
            for x in range((stage-1)%4+1):box((2+x*3,11,3+x*3,12),0)
        else:
            d.polygon([(4,9),(8,4),(11,4),(8,8)],fill=3,outline=0)
            ln((3,11,5,9),0)
    elif kind=="M":
        box((0,0,15,15),0)
        box((1,12,14,15),1)
        for x in (3,7,11): ln((x,14,x+1,13),2)
        d.rounded_rectangle((2,5,13,12),radius=3,fill=1,outline=3)
        ln((0,7,2,7),2)
        ln((13,7,15,7),2)
        d.ellipse((2,4,13,8),fill=0,outline=2)
        if stage in (1,2):
            for x,y in [(4,6),(7,5),(10,6)]:d.point((x,y-(stage%2)),3)
        if stage in (3,4):
            for x in (4,8,12):ln([(x,5),(x-1,3),(x+(stage%2),1),(x,0)],3)
        if stage==5:
            d.polygon([(2,7),(3,4),(6,5),(8,3),(11,5),(13,5),(13,8)], fill=0)
            ln((5,5,6,6),1)
            ln((9,4,10,5),1)
    elif kind in ("A","B","S"):
        box((0,0,15,15),1,0)
        box((1,1,14,12),2)
        ln((1,1,14,1),3)
        ln((2,14,13,14),2)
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
        box((0,0,15,15),0)
        for x in range(0,16,4): box((x,1,x+2,4),3)
        d.pieslice((4,6,12,14),180,360,fill=2)
        d.point((8,6),3)
        ln((1,11,14,11),3)
        box((1,13,14,15),1)
    elif kind=="X":
        box((0,0,15,15),1,0)
        d.polygon([(3,5),(12,5),(11,13),(4,13)],fill=2,outline=0)
        ln((3,4,12,4),3)
        ln((6,2,9,2),3)
        for x in (6,9):ln((x,7,x,11),1)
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
        write_json(Path(str(path)+".gbsres"),dict(_resourceType="background",id=ident("bg/"+name),
            name=name,symbol="bg_"+name,tileColors=runs(self.pal.tobytes()),filename=path.name,
            width=w//8,height=h//8,imageWidth=w,imageHeight=h,autoColor=False))




def ticket(n):
    im=Image.new("L",(48,16))
    if n:
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((0,1,47,14),radius=2,fill=2)
        d.line((15,2,15,13),fill=1)
        obj=object_art("soup" if n==1 else "salad")
        im.paste(obj,(0,0),obj.point(lambda v:255 if v else 0))
        glyphs = {"S":(7,4,7,1,7),"O":(7,5,5,5,7),"U":(5,5,5,5,7),
                  "P":(7,5,7,4,4),"E":(7,4,6,4,7),"A":(2,5,7,5,5),
                  "L":(4,4,4,4,7),"D":(6,5,5,5,6)}
        word = "SOUPE" if n==1 else "SALADE"
        left = 32 - len(word)*2
        for i,ch in enumerate(word):
            for y,row in enumerate(glyphs[ch]):
                for x in range(3):
                    if row & (4>>x):
                        d.point((left+i*4+x,5+y),0)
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


def kitchen():
    c=Canvas(248)
    for y,row in enumerate(FLOOR):
        for x,ch in enumerate(row):
            kind = {"#":"wall", "I":"island", ".":"floor", "@":"floor"}.get(ch,ch)
            pal={"wall":0,"island":2,"floor":1,"T":3,"C":4,"M":5,"D":2,"S":2,"A":6,"B":6,"G":7,"X":0}[kind]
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
    label(c.im,2,117,"TICKETS",2)
    c.paste(ticket(1),56,112,5)
    c.paste(ticket(2),112,112,4)
    d=ImageDraw.Draw(c.im)
    d.ellipse((1,132,11,142),outline=2)
    d.line([(6,133),(6,137),(9,137)],fill=3)
    # Each changing digit occupies a separate 8 px tile.
    for x,msg in [(16,"2"),(24,":"),(32,"0"),(40,"0"),(64,"0"),(72,"/"),(80,"6")]:
        label(c.im,x+1,136,msg)
    label(c.im,109,133,"MAIN",2)
    for i,kind in enumerate(ITEMS):c.paste(object_art(kind),i*16,144,ITEM_PAL[i])
    awning = fixture("wall")
    market = ImageDraw.Draw(awning)
    for x in (1,5,9):
        market.rectangle((x,1,x+1,6),fill=3)
        market.rectangle((x+2,1,min(x+3,14),7),fill=2)
    market.rectangle((13,1,14,6),fill=3)
    market.rectangle((2,9,13,12),fill=0)
    c.paste(awning,144,144,4)
    for i in range(9):c.paste(fixture("D",i),i*16,160,2 if not i else 3 if i<5 else 4)
    for i in range(6):c.paste(fixture("M",i),i*16,176,5)
    for i,kind in enumerate(("soup","salad")):
        tile = fixture("island")
        dish = object_art(kind).resize((14,13),Image.Resampling.NEAREST)
        tile.paste(dish,(1,-1),dish.point(lambda v: 255 if v else 0))
        c.paste(tile,96+i*16,176,ITEM_PAL[ITEMS.index(kind)])
    for i,pal in enumerate([2,2,3,4,4]):c.paste(fixture("S",i),i*16,192,pal)
    for i,pal in enumerate([0,5,4]):c.paste(ticket(i),48*i,208,pal)
    digits(c,224)
    label(c.im,81,224,"!",3)
    recipe_pictures(c, 3, 4, 5, 6)
    c.save("cuisine")
    return c


def result(won):
    from menu_art import CLAY, PAPER, star
    c=Canvas(168)
    c.im.paste(PAPER,(0,0,*c.im.size))
    label(c.im,60,16 if won else 32,"SERVICE",1)
    msg="RÉUSSI !" if won else "TEMPS ÉCOULÉ"
    width=sum(4 if ch==" " else 6 for ch in msg)*2-2
    label(c.im,(160-width)//2,35 if won else 54,msg,0,2)
    if won:
        for i in range(2):
            c.paste(star(i),16*i,152,CLAY)
    label(c.im,16,96,"PLATS SERVIS",1)
    label(c.im,121,96,"/",0)
    if won:
        label(c.im,16,120,"TEMPS RESTANT",1)
        label(c.im,121,120,":",0)
    digits(c,144,0)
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


if __name__=="__main__":
    for i,(name,shades) in enumerate(PALETTES):
        write_json(ROOT/f"project/palettes/quai_{i}.gbsres",
                   dict(_resourceType="palette",id=ident("pal/"+str(i)),name=name,colors=shades[::-1]))
    from menu_art import draw_frontend
    draw_frontend()
    from restaurant_art import new_kitchens
    new_kitchens(kitchen())
    result(True)
    result(False)
    chef()
