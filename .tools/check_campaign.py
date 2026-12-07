"""Play the campaign using the pad and inspect its screens across cold boots."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image
from check_service import Pad, RESULT_PLATES_Y, ROOT, FLOOR, POSTS, COMPLETE_SAVE
from restaurant_art import layout


def arrows(p, left, right):
    for x, expected in ((8,left),(144,right)):
        tile = p.gb.screen.image.crop((x,88,x+8,96))
        assert (tile.getcolors(1) is None) == expected


def medals(p, row, expected):
    image = p.gb.screen.image
    for i in range(3):
        x = 48+24*i
        assert (image.getpixel((x+8,row+8)) != image.getpixel((x,row))) == (i < expected)


def main_menu(p):
    p.frames(240)
    title = p.snap((24,16,136,104))
    pulse = set()
    for _ in range(16):
        p.frames(8)
        pulse.add(p.snap((64,112,96,128)))
        assert p.snap((24,16,136,104)) == title
    assert len(pulse) >= 4
    p.tap("start")
    p.frames(40)
    arrows(p,False,True)


def check_locked_restaurants(p):
    for i in range(3):
        p.tap("right")
        arrows(p,True,i<2)
        before = p.gb.screen.image.tobytes()
        p.tap("a")
        assert before == p.gb.screen.image.tobytes()
    for _ in range(3): p.tap("left")


def kitchen(p, orders):
    p.floor, p.posts, p.position = FLOOR, POSTS, (4,5)
    if "B" in orders:
        p.floor = layout("fast_food")
        p.posts = dict(POSTS, steak=((1,1),"left"), bun=((1,5),"left"), burger=((1,4),"left"),
                       lettuce=((6,1),"up"), plates=((7,5),"down"), counter=((8,5),"right"))
    elif "P" in orders:
        p.floor = layout("food_truck")
        p.posts = {"cold":((1,3),"up"), "press":((1,3),"down"), "board":((4,3),"up"),
                   "mix":((5,3),"down"), "iron":((7,3),"up"), "pass":((8,3),"right"),
                   "island_left":((3,3),"down"), "island_right":((7,3),"down"),
                   "bin":((8,3),"down")}
        p.position = (4,3)


def prepare_order(p, dish):
    if dish == "S":
        p.start_soup()
        p.frames(483)
        p.collect_soup()
    elif dish == "L":
        p.salad()
    elif dish == "B":
        p.take("steak")
        p.take("pot")
        p.take("bun")
        p.take("burger")
        p.prepare("tomato")
        p.take("burger")
        p.frames(180)
        p.take("pot")
        p.take("burger")
        p.tap("a")
    elif dish == "V":
        p.take("plates")
        p.take("counter")
        p.take("lettuce")
        p.take("counter")
        p.prepare("tomato")
        p.take("counter")
        p.tap("a")
    elif dish == "P":
        p.take("cold")
        p.take("press")
        p.frames(240)
        p.tap("a")
    elif dish == "W":
        p.prepare("mix")
        p.take("iron")
        p.frames(360)
        p.tap("a")


def parallel_truck_orders(p):
    p.prepare("mix")
    p.take("iron")
    p.take("cold")
    p.take("press")
    empty = p.snap((144,128,160,144))
    p.tap("a")
    assert p.snap((144,128,160,144)) == empty
    before_pause = p.clock()
    p.book_key("select")
    p.frames(400)
    p.book_key("select")
    assert before_pause - p.clock() in (0,1)
    p.frames(240)
    p.tap("a")
    assert p.snap((144,128,160,144)) != empty


def play(p, orders, duration, remaining=None, expected=None):
    preview_recipes(p, orders)
    p.tap("a")
    p.frames(30)
    kitchen(p, orders)
    assert p.clock() == duration and p.number(80,136) == len(orders)
    for i, order in enumerate(orders):
        if orders.startswith("PW") and i < 2:
            if i == 0: parallel_truck_orders(p)
            else: p.take("iron")
        else:
            prepare_order(p, order)
        p.go("pass")
        if i+1 == len(orders) and remaining is not None:
            assert p.clock() >= remaining
            while p.clock() > remaining:
                p.frames(10)
        p.tap("a")
        p.frames(32)
        if i+1 < len(orders):
            assert p.number(64,136) == i+1
    assert p.number(112,RESULT_PLATES_Y) == len(orders)
    assert p.number(128,RESULT_PLATES_Y) == len(orders)
    if expected is not None:
        medals(p,64,expected)
    p.tap("b")
    p.frames(30)


def preview_recipes(p, orders):
    level = p.gb.screen.image.tobytes()
    names = {"S":"Soupe de tomate", "L":"Salade du jardin", "B":"Burger", "V":"Salade de laitue",
             "P":"Panini chaud", "W":"Gaufre"}
    dishes = list(dict.fromkeys(orders))
    font = Image.open(ROOT / "assets/fonts/gbs-var.png").convert("RGB")
    p.book_key("select")
    for i, dish in enumerate(dishes):
        if i:
            p.book_key("right")
        for x, y, string in [(1, 1, names[dish]), (8, 16, f"{i+1}/{len(dishes)}")]:
            screen = p.gb.screen.image
            paper = screen.getpixel((150, 120))
            for col, ch in enumerate(string):
                offset = ord(ch) - 32
                fx, fy = (offset % 16)*8, (offset // 16)*8
                for dy in range(8):
                    for dx in range(8):
                        ink = font.getpixel((fx+dx, fy+dy)) == (7, 24, 33)
                        assert (screen.getpixel(((x+col)*8+dx, y*8+dy)) != paper) == ink, string
        if not i:
            first = p.gb.screen.image.tobytes()
            p.tap("left")
            assert first == p.gb.screen.image.tobytes()
    last = p.gb.screen.image.tobytes()
    p.tap("right")
    assert last == p.gb.screen.image.tobytes()
    for _ in dishes[1:]:
        p.book_key("left")
    assert first == p.gb.screen.image.tobytes()
    p.tap("b")
    assert level == p.gb.screen.image.tobytes()


def reset_dialog(p):
    p.tap("right")
    p.tap("a")
    arrows(p,False,False)
    p.tap("a")
    arrows(p,False,True)  # cancel is selected by default


def cold_boot(p, rom):
    battery = BytesIO()
    p.gb.stop(ram_file=battery)
    battery.seek(0)
    p = Pad(rom,save=battery)
    main_menu(p)
    return p


def check_saved_levels(p, expected):
    p.tap("a")  # Campaign
    for restaurant, levels in enumerate(expected):
        if restaurant: p.tap("right")
        arrows(p, restaurant > 0, restaurant < 3)
        p.tap("a")
        for i, stars in enumerate(levels):
            if i: p.tap("right")
            arrows(p, i > 0, i < 2)
            medals(p,104,stars)
        p.tap("b")
    p.tap("b")


def campaign(rom):
    p = Pad(rom)
    main_menu(p)
    p.tap("a")
    check_locked_restaurants(p)
    p.tap("a")
    arrows(p,False,True)
    medals(p,104,0)
    play(p,"BVBVB",110,remaining=20,expected=2)
    medals(p,104,2)
    play(p,"BVBVB",110,remaining=10,expected=1)
    medals(p,104,2)
    p = cold_boot(p,rom)
    reset_dialog(p)
    p.tap("a")
    p.tap("b")
    p.tap("left")
    p.tap("a")
    check_locked_restaurants(p)
    p.tap("a")
    medals(p,104,2)
    play(p,"BVBVB",110,expected=3)
    medals(p,104,3)
    p.tap("right")
    arrows(p,True,True)
    play(p,"VBBVVB",125,remaining=10,expected=1)
    medals(p,104,1)
    p.tap("b")
    check_locked_restaurants(p)
    p.tap("a")
    p.tap("right")
    p.tap("right")
    arrows(p,True,False)
    play(p,"BBVBVVBB",145,remaining=10,expected=1)
    for service, remaining, stars in [
            ([("PWPWP",75),("WPWWPW",85),("PWWPPWPW",100)], None, 3),
            ([("SLSLLS",120),("LLSLS",95),("SSLSLLS",125)], 8, 1),
            ([("LLSLSL",100),("SLLLSLS",110),("SSLLSLSL",135)], 8, 1)]:
        p.tap("b")
        p.tap("right")
        p.tap("a")
        for i,(orders,duration) in enumerate(service):
            if i: p.tap("right")
            medals(p,104,0)
            play(p,orders,duration,remaining=remaining,expected=stars)
            medals(p,104,stars)
    p = cold_boot(p,rom)
    check_saved_levels(p, [(3,1,1),(3,3,3),(1,1,1),(1,1,1)])
    reset_dialog(p)
    p.tap("right")
    arrows(p,True,False)
    p.tap("a")
    p = cold_boot(p,rom)
    p.tap("a")
    check_locked_restaurants(p)
    p.tap("a")
    for i in range(3):
        if i:
            p.tap("right")
        medals(p,104,0)
    p.gb.stop(False)
    p = Pad(rom,save=BytesIO(COMPLETE_SAVE.read_bytes()))
    main_menu(p)
    check_saved_levels(p, [(3,3,3)]*4)
    p.gb.stop(False)
    print("Twelve levels played in order. Unlocks, ratings, restart, erase and the 36-star test save verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    campaign(parser.parse_args().rom)
