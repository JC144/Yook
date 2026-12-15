"""Controller, save fixtures, screen assertions and shared kitchen routes for ROM tests."""
from collections import deque
import hashlib
import json
from io import BytesIO
from pathlib import Path

from PIL import Image
from pyboy import PyBoy

from localization import MENU_ALPHABET, load_catalog
from menu_art import TOOLS, menu_shape, plan_label
from restaurant_art import layout
from story_campaign import EDITOR, read, expanded_levels
from draw_art import FLOOR, HUD_TEXT_Y, LETTERS

CATALOG = load_catalog()


ROOT = Path(__file__).resolve().parents[1]
COMPLETE_SAVE = ROOT/"tests/saves/Yook.sav"
# The original v1 battery packed three three-star ratings into each restaurant byte.
LEGACY_SAVE = b"YOK1" + b"\x3f" * 4 + bytes(32768 - 8)
DELTAS = {"up": (0,-1), "down": (0,1), "left": (-1,0), "right": (1,0)}
POSTS = {"tomato": ((2,1),"up"), "board": ((4,1),"up"), "cucumber": ((6,1),"up"),
         "pot": ((1,2),"left"), "bowls": ((1,1),"left"), "counter": ((1,4),"left"),
         "plates": ((1,5),"left"), "pass": ((8,2),"right"),
         "island_left": ((4,2),"down"), "island_right": ((5,4),"up"),
         "bin": ((8,4),"right")}
BGB_MASK = {"a": 1, "b": 2, "select": 4, "start": 8, "right": 16, "left": 32, "up": 64, "down": 128}
RESULT_PLATES_Y = 96
RESULT_TIME_Y = 120


def route(start, goal, floor=FLOOR):
    queue = deque([(start, [])])
    visited = {start}
    while queue:
        (x,y), path = queue.popleft()
        if (x,y) == goal:
            return path
        for key,(dx,dy) in DELTAS.items():
            pos = x+dx, y+dy
            if (0 <= pos[1] < len(floor) and 0 <= pos[0] < len(floor[pos[1]])
                    and pos not in visited and floor[pos[1]][pos[0]] in ".@"):
                queue.append((pos,path+[key]))
                visited.add(pos)
    raise ValueError(f"Unreachable station at {goal}")


class CheckedBoy:
    """Measure WRAM touched below SP, including branches discarded by load_state."""
    minimum = {}

    def __init__(self, rom, **kwargs):
        self.rom = Path(rom)
        info = json.loads(self.rom.with_suffix(".checks.json").read_text())
        if hashlib.sha256(self.rom.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError(f"{rom}: stack symbols do not match cartridge")
        self.symbols = info["symbols"]
        self.base = self.address("s__HEAP")
        self.marker = None
        self.emulator = PyBoy(str(rom), **kwargs)
        self.emulator.hook_register(*self.symbols["_title_init"], self.plant, None)

    def address(self, name):
        return self.symbols[name][1]

    def __getattr__(self, name):
        return getattr(self.emulator, name)

    def plant(self, _):
        if self.marker is not None:
            return
        sp = self.register_file.SP
        if not self.base < sp <= self.address(".STACK"):
            raise AssertionError(f"Unexpected stack pointer {sp:#x}")
        self.marker = [(67*i + 123) & 255 for i in range(sp-self.base)]
        self.memory[self.base:sp] = self.marker

    def check_stack(self):
        if self.marker is None:
            raise AssertionError("Title stack probe never ran")
        data = self.memory[self.base:self.base+len(self.marker)]
        free = next((i for i, (a, b) in enumerate(zip(data, self.marker)) if a != b), len(data))
        if free < self.minimum.get(self.rom, 0x10000):
            self.minimum[self.rom] = free
            print(f"{self.rom.name}: stack watermark {free} B untouched", flush=True)
        if free < 32:
            raise AssertionError(f"{self.rom}: only {free} bytes untouched below the stack")

    def load_state(self, *args, **kwargs):
        self.check_stack()
        return self.emulator.load_state(*args, **kwargs)

    def stop(self, *args, **kwargs):
        try:
            self.check_stack()
        finally:
            self.emulator.stop(*args, **kwargs)


class Pad:
    def __init__(self, rom, audio=False, save=None):
        self.lang = "en" if Path(rom).stem.endswith("-en") else "fr"
        self.gb = CheckedBoy(rom, window="null", sound_emulated=audio,
                        ram_file=BytesIO(bytes(32768)) if save is None else save)
        self.gb.set_emulation_speed(0)
        self.demo = bytearray()
        self.position = (4,5)
        self.floor, self.posts = FLOOR, POSTS

    def text(self, key, **values):
        return CATALOG[key][self.lang].format(**values)

    def frames(self, n, key=None):
        if key:
            self.gb.button_press(key)
        self.gb.tick(n, True)
        self.demo.extend([BGB_MASK.get(key,0)]*n)
        if key:
            self.gb.button_release(key)

    def tap(self, key):
        self.frames(3,key)
        self.frames(3)

    def book_key(self, key):
        self.tap(key)
        self.frames(8)  # Wait for the window tile upload to reach the LCD.

    def go(self, post):
        goal, facing = self.posts[post]
        for direction in route(self.position, goal, self.floor):
            self.frames(9,direction)
        self.position = goal
        self.frames(3,facing)
        self.frames(3)
        expected = (goal[0]*16,goal[1]*16)
        sprites=[self.gb.get_sprite(i) for i in range(2)]
        actual = min(s.x for s in sprites), min(s.y for s in sprites)
        assert actual == expected, (post, expected, actual)

    def snap(self, rect):
        return self.gb.screen.image.crop(rect).convert("RGB").tobytes()

    def number(self,x,y):
        return read_digit(self.gb.screen.image,x,y)

    def clock(self):
        return self.number(16,HUD_TEXT_Y)*60+self.number(32,HUD_TEXT_Y)*10+self.number(40,HUD_TEXT_Y)

    def start(self):
        self.frames(220)
        self.tap("start")
        self.frames(32)
        for key in ("a","right","right","a"):  # Campaign, Le Phare, first service
            self.tap(key)
        self.level_screen = self.gb.screen.image.tobytes()
        self.tap("a")
        self.frames(40)
        assert self.clock()==120
        self.initial_screen=self.gb.screen.image.convert("RGB").tobytes()

    def take(self,post):
        self.go(post)
        self.tap("a")

    def prepare(self, veg):
        self.take(veg)
        self.take("board")
        self.frames(62,"b")
        self.frames(2)
        # The finished board or mixing bowl should stay still until pickup.
        (x,y), facing = self.posts["board"]
        dx,dy = DELTAS[facing]
        x,y = (x+dx)*16, (y+dy)*16
        fixture = (x,y,x+16,y+16)
        ready = self.snap(fixture)
        self.frames(6)
        assert self.snap(fixture) == ready, (veg, "Finished preparation changed before pickup")
        self.tap("a")

    def salad(self):
        self.take("plates")
        self.take("counter")
        self.prepare("tomato")
        self.take("counter")
        self.prepare("cucumber")
        self.take("counter")
        self.tap("a")

    def start_soup(self):
        self.prepare("tomato")
        self.take("pot")

    def collect_soup(self):
        self.take("bowls")
        self.take("pot")

    def serve(self, count, deadline_check=None, ticket_x=None):
        self.go("pass")
        if deadline_check:
            deadline_check(self)
        self.tap("a")
        if ticket_x is not None:
            # Only the small rising pictogram remains in the served slot.
            assert self.gb.screen.image.crop((ticket_x+16,112,ticket_x+48,128)).getcolors(1)
            assert not self.gb.screen.image.crop((ticket_x,112,ticket_x+16,128)).getcolors(1)
        self.frames(32)
        if count==6:
            assert self.number(112,RESULT_PLATES_Y)==6
        else:
            assert self.number(64,HUD_TEXT_Y)==count
            if count==5:
                # The last order occupies the left slot. The right slot is empty.
                assert self.gb.screen.image.crop((112,112,160,128)).getcolors(1)


def read_digit(image,x,y):
    image=image.convert("RGB")
    bg=image.getpixel((x,y))
    rows=[sum((image.getpixel((x+1+i,y+j))!=bg) << (4-i) for i in range(5)) for j in range(7)]
    for n in range(10):
        if rows == list(bytes.fromhex(LETTERS[str(n)])):
            return n
    raise AssertionError(f"Unreadable digit at {(x,y)}: {rows}")


def assert_title(image, text):
    image = image.convert("RGB")
    paper = image.getpixel((0,72))
    actual = image.crop((16,72,144,88))
    expected = Image.new("L",actual.size,0)
    widths = [6 if ch==" " else 10 for ch in text]
    gap = min(2,(128-sum(widths))//max(1,len(text)-1))
    x = (128-sum(widths)-gap*(len(text)-1))//2
    for ch,width in zip(text,widths):
        for row, bits in enumerate(bytes.fromhex(menu_shape(ch))):
            for col in range(5):
                if bits & (16 >> col):
                    expected.paste(1, (x+2*col, 1+2*row, x+2*col+2, 3+2*row))
        x += width+gap
    assert all((actual.getpixel((x,y))!=paper)==bool(expected.getpixel((x,y)))
               for y in range(actual.height) for x in range(actual.width)), text


def mask(tile):
    pixels = tile.convert("RGB")
    paper = pixels.getpixel((7,7))
    return tuple(pixels.getpixel((x,y)) != paper for y in range(8) for x in range(8))


def menu_letters():
    with Image.open(ROOT / "assets/backgrounds/menu.png") as atlas:
        return {ch: mask(atlas.crop((i%20*8,208+i//20*8,i%20*8+8,216+i//20*8)))
                for i,ch in enumerate(MENU_ALPHABET)}


class Editor(Pad):
    letters = menu_letters()

    def keys(self, *buttons):
        for button in buttons:
            self.tap(button)
            self.frames(18)

    def expect(self, x, y, string):
        if x is None:
            x = (20-len(string))//2
        for i, ch in enumerate(string):
            px, py = 8*(x+i), 8*y
            assert mask(self.gb.screen.image.crop((px,py,px+8,py+8))) == self.letters[ch], (x,y,string,i)

    def expect_plan_label(self, column, key):
        x = column*80 + 24
        image = self.gb.screen.image
        for y, text in ((112, "editor.cell" if column else "editor.tool"), (128, key)):
            data = plan_label(self.text(text), heading=y==112)
            paper = image.getpixel((x,y))
            for tile in range(14):
                for row in range(8):
                    offset = tile*16+row*2
                    bits = data[offset] | data[offset+1]
                    for col in range(8):
                        pixel = image.getpixel((x+tile%7*8+col,y+tile//7*8+row))
                        assert (pixel!=paper) == bool(bits & (128>>col)), (column,text,tile,row,col)

    def expect_title(self, text):
        assert_title(self.gb.screen.image, text)

    def boot(self):
        self.frames(230)
        self.keys("start")
        self.expect_title(self.text("menu.story"))
        self.keys("right")
        self.expect_title(self.text("menu.multi"))
        self.keys("right")
        self.expect_title(self.text("menu.editor"))
        self.keys("a")
        self.expect(None,1,self.text("menu.editor"))

    def paint(self, code, x, y):
        self.keys("select")
        target = next(i for i, (tile, _) in enumerate(TOOLS) if tile == code)
        self.keys(*(["down" if target>self.brush else "up"]*abs(target-self.brush)))
        self.brush = target
        self.keys("a")
        self.keys(*(["right" if x>self.cx else "left"]*abs(x-self.cx)))
        self.keys(*(["down" if y>self.cy else "up"]*abs(y-self.cy)))
        self.cx, self.cy = x, y
        self.keys("a")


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


def kitchen(p, orders):
    p.floor, p.posts, p.position = FLOOR, POSTS, (4,5)
    if "B" in orders or "V" in orders:
        p.floor = expanded_levels(read(EDITOR / "story.json")["restaurants"][0])[0]["layout"]
        p.position = (3,2)
        p.posts = {"steak": ((1,1),"left"), "pot": ((1,2),"left"), "bun": ((1,5),"left"),
                   "burger": ((1,4),"left"), "plates": ((1,3),"left"), "tomato": ((1,1),"up"),
                   "board": ((2,1),"up"), "lettuce": ((3,1),"up"), "counter": ((4,1),"up"),
                   "pass": ((2,4),"right")}
    elif "S" in orders and "P" in orders:
        p.floor = expanded_levels(read(EDITOR / "story.json")["restaurants"][3])[0]["layout"]
        p.position = (4,3)
        p.posts = {"pot": ((4,2),"left"), "bowls": ((2,1),"down"), "counter": ((5,2),"right"),
                   "plates": ((7,1),"down"), "tomato": ((2,5),"up"), "cucumber": ((7,5),"up"),
                   "board": ((4,5),"down"), "cold": ((7,5),"down"), "press": ((8,5),"down"),
                   "pass": ((4,1),"up")}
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
    soup_cooking = False
    for i, order in enumerate(orders):
        if soup_cooking:
            p.collect_soup()
            soup_cooking = False
        elif "P" in orders and orders[i:i+2] in ("SP", "SL"):
            # At Market Hall, serve the second ticket while the soup simmers.
            p.start_soup()
            prepare_order(p, orders[i+1])
            soup_cooking = True
        elif orders.startswith("PW") and i < 2:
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
    screens = []
    for i, dish in enumerate(dishes):
        if i:
            p.book_key("right")
        key = "recipe." + names[dish]
        screens.append(p.gb.screen.image.tobytes())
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
    for screen in reversed(screens[:-1]):
        p.book_key("left")
        assert screen == p.gb.screen.image.tobytes()
    assert first == p.gb.screen.image.tobytes()
    p.tap("b")
    assert level == p.gb.screen.image.tobytes()


def battery_after(p):
    battery = BytesIO()
    p.gb.stop(ram_file=battery)
    battery.seek(0)
    return battery


def revision(data, generation, version=2):
    total = 0x5931 + generation
    for byte in data:
        total = (((total << 5) | (total >> 11)) + byte) & 0xffff
    return bytes([0xc7, version, generation]) + total.to_bytes(2, "little") + data


def truck_data(*, name="TRUCK", orders=(16,), seconds=120, stars=0, rows=None):
    # Frozen v2 save ABI. Recipe bits 4 and 5, item IDs 16 and 19.
    data = bytearray(9 + 8*119)
    data[0] = 1
    data[9:9+98] = (name.encode().ljust(13, b"\0") + "".join(rows or layout("food_truck")).encode() +
                    bytes([seconds, 3, 5, len(orders)]) + bytes(orders).ljust(8, b"\0") +
                    bytes([48, bool(stars), stars]))
    return data


def workshop_save(*records):
    battery = bytearray(32768)
    for i, record in enumerate(records):
        start = 0x900 + i*(5 + 9 + 8*119)
        battery[start:start+len(record)] = record
    return BytesIO(battery)


def check_library_stack(rom):
    # Exercise the deepest redraw even on builds with a custom Story.
    data = truck_data(stars=3)
    data[:9] = bytes([8, *range(8)])
    data[9:] = data[9:9+119] * 8
    p = Editor(rom, save=workshop_save(revision(data, 9)))
    try:
        p.boot()
        p.keys("a", "down", "down", "down", "down", "a", "a", "b")
        p.expect(None, 3, p.text("editor.slots", n=8))
    finally:
        p.gb.stop(False)
