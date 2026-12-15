"""Play the campaign using the pad and inspect its screens across cold boots."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from check_service import Pad, HUD_TEXT_Y, RESULT_PLATES_Y, ROOT, FLOOR, POSTS, COMPLETE_SAVE
from restaurant_art import layout
from story_campaign import EDITOR, read


CARD_STARS_Y = 96


def arrows(p, left, right):
    screen = p.gb.screen.image
    middle = screen.height // 2
    for x, expected in ((8,left),(144,right)):
        tile = screen.crop((x,middle-8,x+8,middle+8)).convert("RGB")
        paper = tile.getpixel((0,0))
        rows = [y for y in range(16) if any(tile.getpixel((col,y))!=paper for col in range(8))]
        assert rows == (list(range(4,12)) if expected else []), (x,rows)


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


def transition_frames(p, button, count):
    p.gb.button(button, 2)
    frames = []
    for _ in range(count):
        p.frames(1)
        frames.append(p.gb.screen.image.convert("RGB"))
    return frames


def foreground(frame):
    paper = Image.new("RGB", frame.size, frame.getpixel((0, 0)))
    return ImageChops.difference(frame, paper).convert("L").point(lambda v: 255 if v else 0)


def check_fade(frames, source, target):
    # Fading can merge colours. Ink must stay inside the outgoing silhouette
    # until the first incoming image, then inside the incoming silhouette.
    outgoing, incoming = foreground(source), foreground(target)
    arrived = False
    for i, frame in enumerate(frames):
        ink = foreground(frame)
        if not arrived and not ImageChops.subtract(ink, outgoing).getbbox():
            continue
        arrived = True
        assert not ImageChops.subtract(ink, incoming).getbbox(), ("scene transition", i)
    assert arrived


def check_menu_transitions(p):
    history = p.gb.screen.image.convert("RGB")
    for item in range(4):
        for key in (("right", "a", "b") if item else ("a", "b")):
            before = p.gb.screen.image.convert("RGB").tobytes()
            frames = transition_frames(p, key, 16)
            after = frames[-1].tobytes()
            assert before != after, (item, key)
            for i, frame in enumerate(frames):
                assert frame.getcolors(1) or frame.tobytes() in (before, after), (item, key, i)

    last_card = p.gb.screen.image.convert("RGB")
    back = transition_frames(p, "b", 48)
    p.frames(80)
    title = p.gb.screen.image.convert("RGB")
    # The cooks rise only after the title has faded in.
    opening = title.copy()
    opening.paste(title.getpixel((0, 0)), (0, 0, 160, 56))
    sign = (20, 56, 140, 96)
    first_title = next(i for i, frame in enumerate(back)
                       if frame.crop(sign).tobytes() == title.crop(sign).tobytes())
    check_fade(back[:first_title+1], last_card, opening)
    forward = transition_frames(p, "start", 48)
    check_fade(forward, title, history)
    assert forward[-1].tobytes() == history.tobytes()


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
    if "B" in orders or "V" in orders:
        p.floor = read(EDITOR / "story.json")["restaurants"][0]["levels"][0]["layout"]
        p.position = (3,2)
        p.posts = {"steak": ((1,1),"left"), "pot": ((1,2),"left"), "bun": ((1,5),"left"),
                   "burger": ((1,4),"left"), "plates": ((1,3),"left"), "tomato": ((1,1),"up"),
                   "board": ((2,1),"up"), "lettuce": ((3,1),"up"), "counter": ((4,1),"up"),
                   "pass": ((2,4),"right")}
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


def play(p, orders, duration, remaining=None, expected=None, dismiss="b"):
    # Read the rendered footer and check the two clear tile rows below it.
    dishes = p.text("stats.dishes", n=len(orders))
    left = (20 - len(dishes) - 6) // 2 * 8
    clock = left + (len(dishes) + 2)*8
    assert p.number(left,121) == len(orders)
    assert (p.number(clock,121), p.number(clock+16,121), p.number(clock+24,121)) == (
        duration // 60, duration % 60 // 10, duration % 10)
    assert p.gb.screen.image.crop((0,128,160,144)).getcolors(1)
    preview_recipes(p, orders)
    p.tap("a")
    # Custom kitchens upload their joined countertop tiles before the HUD.
    p.frames(55)
    kitchen(p, orders)
    assert p.clock() == duration and p.number(80,HUD_TEXT_Y) == len(orders)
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
            assert p.number(64,HUD_TEXT_Y) == i+1
    assert p.number(112,RESULT_PLATES_Y) == len(orders)
    assert p.number(128,RESULT_PLATES_Y) == len(orders)
    if expected is not None:
        medals(p,64,expected)
    if dismiss:
        p.tap(dismiss)
    else:
        p.frames(240)
    p.frames(36)


def preview_recipes(p, orders):
    level = p.gb.screen.image.tobytes()
    names = {"S":"soup", "L":"garden", "B":"burger", "V":"side", "P":"panini", "W":"waffle"}
    dishes = list(dict.fromkeys(orders))
    font = Image.open(ROOT / "assets/fonts/gbs-var.png").convert("RGB")
    p.book_key("select")
    for i, dish in enumerate(dishes):
        if i:
            p.book_key("right")
        key = "recipe." + names[dish]
        lines = [(1, 0, p.text(key+".name")), (8, 16, f"{i+1}/{len(dishes)}")]
        lines.extend((1, y, line) for y, line in enumerate(p.text(key+".steps").splitlines(), 5))
        for x, y, string in lines:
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
    arrows(p,True,True)  # Multi
    p.tap("right")
    arrows(p,True,True)  # Editeur
    p.tap("right")
    arrows(p,True,False)  # Parametres
    p.tap("a")
    arrows(p,False,True)  # Music
    p.tap("right")
    arrows(p,True,False)  # Erase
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
    p.tap("a")  # Histoire
    for restaurant, levels in enumerate(expected):
        if restaurant: p.tap("right")
        arrows(p, restaurant > 0, restaurant < 3)
        p.tap("a")
        for i, stars in enumerate(levels):
            if i: p.tap("right")
            arrows(p, i > 0, i < 2)
            medals(p,CARD_STARS_Y,stars)
        p.tap("b")
    p.tap("b")


def campaign(rom):
    p = Pad(rom)
    main_menu(p)
    check_menu_transitions(p)
    p.tap("a")
    check_locked_restaurants(p)
    p.tap("a")
    arrows(p,False,True)
    medals(p,CARD_STARS_Y,0)
    play(p,"BVBVB",110,remaining=20,expected=2,dismiss=None)
    arrows(p,True,True)
    medals(p,CARD_STARS_Y,0)
    p.tap("left")
    medals(p,CARD_STARS_Y,2)
    play(p,"BVBVB",110,remaining=10,expected=1,dismiss="a")
    arrows(p,True,True)
    p.tap("left")
    medals(p,CARD_STARS_Y,2)
    p = cold_boot(p,rom)
    reset_dialog(p)
    p.tap("a")
    p.tap("b")
    p.tap("left")
    p.tap("left")
    p.tap("left")
    p.tap("a")
    check_locked_restaurants(p)
    p.tap("a")
    medals(p,CARD_STARS_Y,2)
    p.tap("right")
    arrows(p,True,True)
    play(p,"VBBVVB",125,remaining=10,expected=1)
    arrows(p,True,False)
    p.tap("left")
    medals(p,CARD_STARS_Y,1)
    p.tap("b")
    check_locked_restaurants(p)
    p.tap("a")
    play(p,"BVBVB",110,expected=3)  # Skip level 2, already completed with one star.
    arrows(p,True,False)
    medals(p,CARD_STARS_Y,0)
    play(p,"BBVBVVBB",145,remaining=10,expected=1)
    for service, remaining, stars in [
            ([("PWPWP",75),("WPWWPW",85),("PWWPPWPW",100)], None, 3),
            ([("SLSLLS",120),("LLSLS",95),("SSLSLLS",125)], 8, 1),
            ([("LLSLSL",100),("SLLLSLS",110),("SSLLSLSL",135)], 8, 1)]:
        for i,(orders,duration) in enumerate(service):
            arrows(p,i>0,i<2)
            medals(p,CARD_STARS_Y,0)
            play(p,orders,duration,remaining=remaining,expected=stars)
    arrows(p,True,False)
    medals(p,CARD_STARS_Y,1)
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
        medals(p,CARD_STARS_Y,0)
    play(p,"BBVBVVBB",145)  # Earlier unfinished levels still lock the Food Truck.
    arrows(p,False,True)
    medals(p,CARD_STARS_Y,0)
    first = p.gb.screen.image.tobytes()
    p.tap("a")
    p.frames(110*60+360)
    assert p.gb.screen.image.tobytes() == first, "A timeout should keep the attempted level"
    p.gb.stop(False)
    p = Pad(rom,save=BytesIO(COMPLETE_SAVE.read_bytes()))
    main_menu(p)
    check_saved_levels(p, [(3,3,3)]*4)
    p.gb.stop(False)
    print("Twelve levels, automatic selection, unlocks, ratings, timeout, erase and the 36-star test save verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    campaign(parser.parse_args().rom)
