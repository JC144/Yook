"""Play the release ROM with controller inputs. Optionally replay in BGB at 1x."""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile

from PIL import Image
from pyboy import PyBoy

from draw_art import FLOOR, HUD_TEXT_Y, LETTERS
from localization import load_catalog

CATALOG = load_catalog()


ROOT = Path(__file__).resolve().parents[1]
COMPLETE_SAVE = ROOT/"tests/saves/Yook.sav"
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
            if pos not in visited and floor[pos[1]][pos[0]] in ".@":
                queue.append((pos,path+[key]))
                visited.add(pos)
    raise ValueError(f"Unreachable station at {goal}")


class Pad:
    def __init__(self, rom, audio=False, save=None):
        self.lang = "en" if Path(rom).stem.endswith("-en") else "fr"
        self.gb = PyBoy(str(rom), window="null", sound_emulated=audio,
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

    def serve(self, count, deadline_check=False, ticket_x=None):
        self.go("pass")
        if deadline_check:
            last_instant(self)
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


def last_instant(p):
    # Branch from the real controller run with the sixth dish already at the pass.
    # Restore the original state afterwards so the BGB recording is uninterrupted.
    original, last_second = BytesIO(), BytesIO()
    p.gb.save_state(original)
    p.gb.tick((p.clock()-2)*59, True)
    while p.clock()>1:
        p.gb.tick(1,True)
    p.gb.save_state(last_second)

    def score_after_delay(delay):
        last_second.seek(0)
        p.gb.load_state(last_second)
        if delay:
            p.gb.tick(delay,True)
        p.gb.button("a",2)
        p.gb.tick(40,True)
        return p.number(112,RESULT_PLATES_Y)

    lo, hi = 0, 62
    while hi-lo>1:
        frame=(lo+hi)//2
        if score_after_delay(frame)==6:
            lo=frame
        else:
            hi=frame
    assert 55<=lo<=60 and score_after_delay(lo)==6
    assert all(p.number(x,RESULT_TIME_Y)==0 for x in (112,128,136))
    assert score_after_delay(hi)==5
    original.seek(0)
    p.gb.load_state(original)
    print("Final frame wins at 0:00. One frame later the ferry leaves at 5/6.")


def victory(p):
    p.start()
    left = (64,48,80,64)
    right = (80,48,96,64)
    hand = (144,128,160,144)
    empty_left, empty_right, empty_hand = p.snap(left), p.snap(right), p.snap(hand)
    tickets = p.snap((56,112,160,128))
    p.start_soup()
    p.take("plates")
    p.take("counter")
    p.prepare("cucumber")
    p.take("counter")
    p.frames(300)
    p.collect_soup()
    soup = p.snap(hand)
    p.take("island_left")
    stored_soup = p.snap(left)
    assert stored_soup != empty_left and p.snap(right) == empty_right and p.snap(hand) == empty_hand
    p.prepare("tomato")
    p.take("counter")
    p.tap("a")
    salad = p.snap(hand)
    p.take("island_left")
    assert p.snap(hand) == salad and p.snap(left) == stored_soup
    p.take("island_right")
    stored_salad = p.snap(right)
    assert stored_salad not in (empty_right, stored_soup) and p.snap(hand) == empty_hand
    assert p.snap(left) == stored_soup and p.snap((56,112,160,128)) == tickets and p.number(64,HUD_TEXT_Y) == 0
    p.take("island_left")
    assert p.snap(hand) == soup and p.snap(left) == empty_left and p.snap(right) == stored_salad
    p.serve(1, ticket_x=56)
    p.take("island_right")
    assert p.snap(hand) == salad and p.snap(right) == empty_right
    p.serve(2)
    for count, item in enumerate(["soup","salad","salad","soup"],3):
        if item=="soup":
            p.start_soup()
            p.frames(483)
            p.collect_soup()
        else:
            p.salad()
        p.serve(count,deadline_check=count==6)
    image=p.gb.screen.image
    minutes,tens,units=(read_digit(image,x,RESULT_TIME_Y) for x in (112,128,136))
    remaining=minutes*60+tens*10+units
    print(f"Sixth delivery at {120-remaining} s, {remaining} s left, 0 burnt soups.")


def check_clock_alert(p):
    face = (0,128,16,144)
    digits = (16,128,48,144)
    normal = p.snap(face)
    other_hud = p.snap((48,128,160,144))
    p.frames((p.clock()-12)*59)
    while p.clock()>11:
        p.frames(5)
    p.frames(30)
    assert p.clock()==11 and p.snap(face)==normal
    blue = p.gb.screen.image.convert("RGB").getpixel((0,128))
    while p.clock()>10:
        p.frames(1)  # Catch even a single blank frame as the alert takes over.
    # The hands, rim, digits and separator all use the same red ink.
    image = p.gb.screen.image.convert("RGB")
    red = image.getpixel((6,137))
    assert red[0] > 2*max(red[1:])
    for x in range(0,48,8):
        tile = image.crop((x,128,x+8,144))
        assert {color for _,color in tile.getcolors()} == {red,blue}
    lit = p.snap(face)
    for seconds in range(10,0,-1):
        assert p.clock()==seconds and p.snap(face)==lit
        text = p.snap(digits)
        p.frames(30)
        assert p.gb.screen.image.crop(face).convert("RGB").getcolors(1) == [(16*16,blue)]
        assert p.snap(digits)==text and p.snap((48,128,160,144))==other_hud
        if seconds>1:
            p.frames(30)


def expire(p):
    p.start()
    p.salad()
    p.serve(1, ticket_x=112)
    soup1=p.snap((56,112,104,128))
    soup2=p.snap((112,112,160,128))
    assert soup1==soup2
    p.salad()
    hand=p.snap((144,128,160,144))
    p.take("pass")
    assert hand==p.snap((144,128,160,144)) and p.number(64,HUD_TEXT_Y)==1
    p.take("bin")
    assert hand!=p.snap((144,128,160,144)) and p.number(64,HUD_TEXT_Y)==1
    p.salad()
    p.take("island_right")
    check_clock_alert(p)
    p.frames(p.clock()*60+90)
    assert p.number(112,RESULT_PLATES_Y)==1


def retry(p):
    p.tap("a")
    p.frames(40)
    # This save has all 36 stars, so the last service stays selected.
    assert p.gb.screen.image.tobytes() == p.level_screen
    p.tap("a")
    p.frames(40)  # Match start() so the palette fade is complete before comparing pixels.
    assert p.clock()==120 and p.number(64,HUD_TEXT_Y)==0
    assert min(p.gb.get_sprite(i).x for i in range(2))==64
    assert min(p.gb.get_sprite(i).y for i in range(2))==80
    assert p.gb.screen.image.convert("RGB").tobytes()==p.initial_screen
    p.position = (4,5)
    for post in ("island_left","island_right"):
        p.take(post)
        assert p.gb.screen.image.crop((144,128,160,144)).getcolors(1)


def pause_menu(p):
    p.start()
    kitchen = p.gb.screen.image.tobytes()
    p.tap("start")
    default = p.gb.screen.image.tobytes()
    assert default != kitchen
    spatula = p.snap((24,96,40,104))
    blank = p.snap((24,112,40,120))
    assert spatula != blank
    p.tap("up")
    assert p.gb.screen.image.tobytes() == default
    p.tap("down")
    selected = p.gb.screen.image.tobytes()
    assert p.snap((24,96,40,104)) == blank and p.snap((24,112,40,120)) == spatula
    p.tap("down")
    quit_screen = p.gb.screen.image.tobytes()
    assert p.snap((24,112,40,120)) == blank and p.snap((24,128,40,136)) == spatula
    p.tap("down")
    assert p.gb.screen.image.tobytes() == quit_screen
    p.tap("up")
    assert p.gb.screen.image.tobytes() == selected
    p.book_key("a")
    soup = p.gb.screen.image.tobytes()
    assert soup != selected
    p.book_key("right")
    assert p.gb.screen.image.tobytes() != soup
    p.book_key("b")
    assert p.gb.screen.image.tobytes() == selected
    p.tap("up")
    assert p.gb.screen.image.tobytes() == default
    p.tap("a")
    assert p.gb.screen.image.tobytes() == kitchen
    p.tap("start")
    p.tap("down")
    p.book_key("select")
    assert p.gb.screen.image.tobytes() == soup
    p.tap("start")
    assert p.gb.screen.image.tobytes() == kitchen
    p.tap("start")
    assert p.gb.screen.image.tobytes() == default
    p.tap("start")
    assert p.gb.screen.image.tobytes() == kitchen
    p.frames(90)
    assert p.clock() < 120
    for key in ("start", "down", "down", "a"):
        p.tap(key)
    p.frames(40)
    assert p.gb.screen.image.tobytes() == p.level_screen
    p.tap("a")
    p.frames(40)
    assert p.gb.screen.image.tobytes() == kitchen
    print("Spatula on all three choices, recipe shortcuts, resume, quit and restart verified.")


def cooking(p):
    p.start()
    p.take("tomato")
    hand_hud = (88,128,160,144)
    before = p.gb.screen.image.copy()
    p.take("island_right")
    # Rejecting the raw tomato should only add a centered ! beside MAIN/HAND.
    after = p.gb.screen.image
    changed = {(x,y) for x in range(88,160) for y in range(128,144)
               if before.getpixel((x,y)) != after.getpixel((x,y))}
    assert changed == {(x,HUD_TEXT_Y+dy) for x in (137,138) for dy in (0,1,2,3,4,6)}
    p.frames(12)
    assert p.snap(hand_hud) == before.crop(hand_hud).convert("RGB").tobytes()
    p.take("board")
    p.frames(27,"b")
    p.frames(4)
    partial=p.snap((64,0,80,16))
    p.go("cucumber")
    p.go("board")
    assert p.snap((64,0,80,16))==partial
    p.frames(35,"b")
    p.frames(2)
    p.tap("a")
    p.take("pot")
    empty_hand=p.snap((144,128,160,144))
    p.frames(232)
    time=p.clock()
    p.tap("start")
    pot=p.snap((0,32,16,48))
    pause_screen = p.gb.screen.image.tobytes()
    p.book_key("select")
    soup_card = p.gb.screen.image.tobytes()
    assert soup_card != pause_screen
    p.book_key("right")
    assert p.gb.screen.image.tobytes() != soup_card
    p.book_key("left")
    assert p.gb.screen.image.tobytes() == soup_card
    p.book_key("b")
    assert p.gb.screen.image.tobytes() == pause_screen
    p.frames(600)
    assert p.gb.screen.image.tobytes() == pause_screen and p.snap((0,32,16,48)) == pot
    p.tap("start")
    assert p.clock()==time
    p.book_key("select")
    assert p.gb.screen.image.tobytes() == soup_card
    p.frames(1300)
    p.tap("select")
    assert p.clock() == time
    p.frames(212)
    p.tap("a")
    assert p.snap((144,128,160,144))==empty_hand
    p.frames(35)
    ready=p.snap((0,32,16,48))
    assert ready!=pot
    p.frames(730)
    burnt=p.snap((0,32,16,48))
    p.frames(40)
    assert burnt==p.snap((0,32,16,48)) and burnt!=ready
    p.tap("a")
    assert p.snap((144,128,160,144))==empty_hand and p.snap((0,32,16,48))!=burnt
    p.start_soup()
    p.collect_soup()
    empty_bowl=p.snap((144,128,160,144))
    assert empty_bowl != empty_hand
    p.take("pass")
    assert p.snap((144,128,160,144))==empty_bowl and p.number(64,HUD_TEXT_Y)==0
    p.take("bin")
    p.frames(480)
    p.take("pot")
    assert p.snap((144,128,160,144))==empty_hand
    p.take("plates")
    empty_plate=p.snap((144,128,160,144))
    assert empty_plate not in (empty_hand,empty_bowl)
    p.take("pot")
    assert p.snap((144,128,160,144))==empty_plate
    p.take("counter")
    plated=p.snap((0,64,16,80))
    p.collect_soup()
    assert p.snap((144,128,160,144)) not in (empty_hand,empty_bowl)
    p.serve(1)
    print("Soup requires an empty bowl and completed cooking. Burnt pot cleared and reused.")
    p.take("counter")
    assert p.snap((144,128,160,144))==empty_plate
    p.take("bin")
    bare=p.snap((0,64,16,80))
    assert bare!=plated
    p.prepare("cucumber")
    held=p.snap((144,128,160,144))
    p.take("counter")
    assert p.snap((0,64,16,80))==bare and p.snap((144,128,160,144))==held
    p.take("plates")
    assert p.snap((144,128,160,144))==held
    p.take("bin")
    p.take("plates")
    p.take("counter")
    assert p.snap((0,64,16,80))==plated and p.snap((144,128,160,144))==empty_hand
    p.prepare("cucumber")
    p.take("counter")
    partial_plate=p.snap((0,64,16,80))
    assert partial_plate!=plated
    p.tap("a")
    assert p.snap((0,64,16,80))==partial_plate and p.snap((144,128,160,144))==empty_hand
    p.prepare("cucumber")
    p.take("counter")
    assert p.snap((0,64,16,80))==partial_plate and p.snap((144,128,160,144))==held
    p.take("bin")
    p.prepare("tomato")
    p.go("counter")
    p.frames(45,"a")
    p.frames(4)
    assert p.snap((144,128,160,144))==empty_hand
    p.tap("a")
    assert p.snap((0,64,16,80))==bare
    p.serve(2)
    print("Bare counter and duplicate ingredient refused. Plated salad served, counter clear.")


def signals(p):
    p.start()
    p.start_soup()
    onsets, changes = [], []
    above_pot = (0,16,16,32)
    bowls = p.snap(above_pot)
    ticket_frames = []
    previous_pot, was_audible = None, False
    for frame in range(1100):
        p.gb.tick(1,True,True)
        # Music can play throughout this test. Only channel 4 (noise) belongs
        # exclusively to the kitchen, and its length counter stops the chop.
        audible = bool(p.gb.memory[0xff26] & 8 and p.gb.memory[0xff21])
        if audible and not was_audible:
            assert (p.gb.memory[0xff21],p.gb.memory[0xff22]) == (0xd2,0x37)
            onsets.append(frame)
        was_audible=audible
        if p.snap(above_pot) != bowls:
            ticket_frames.append(frame)
        pot=p.snap((0,32,16,48))
        if pot!=previous_pot:
            changes.append(frame)
        previous_pot=pot
    # The A tap depositing the tomato already consumed a few frames.
    assert len(onsets) == 1 and 1008 <= onsets[0] <= 1016, onsets
    assert len(ticket_frames) == 26 and ticket_frames[-1] - ticket_frames[0] == 25
    assert 470 <= ticket_frames[0] <= 478
    for start,end,interval in [(700,950,16),(1030,1090,4)]:
        ticks=[t for t in changes if start<=t<=end]
        assert len(ticks)>2 and all(b-a==interval for a,b in zip(ticks,ticks[1:]))
    print("No cue when ready. Burn warning verified. Steam switches from 16 to 4 frames per image.")


def replay_bgb(rom, name, demo, expected, directory):
    movie=directory/(name+".dem")
    screen=directory/(name+".bmp")
    state=directory/(name+".sna")
    movie.write_bytes(demo)
    exe=ROOT/".tools/bgb/bgb.exe"
    subprocess.run([str(exe),"-headless","-nobatt","-rom",str(rom),"-loadbatt",str(COMPLETE_SAVE),"-demoplay",str(movie),
                    "-screenonexit",str(screen),"-stateonexit",str(state)],check=True,timeout=200)
    with Image.open(screen) as img:
        # Compare shapes independently of each emulator's LCD colour correction.
        digits = [(112,RESULT_PLATES_Y)]
        if name=="victoire":
            digits.extend((x,RESULT_TIME_Y) for x in (112,128,136))
        for x,y in digits:
            assert read_digit(img,x,y)==read_digit(expected,x,y), ("BGB",name,x,y)
    # Dismiss the result and confirm the selected level to replay it in BGB.
    retry_movie=directory/(name+"-retry.dem")
    retry_movie.write_bytes(bytes(8)+(bytes([BGB_MASK["a"]])*3+bytes(40))*2)
    subprocess.run([str(exe),"-headless","-nobatt","-rom",str(rom),"-state",str(state),
                    "-demoplay",str(retry_movie),"-screenonexit",str(screen)],check=True,timeout=20)
    with Image.open(screen) as img:
        assert [read_digit(img,x,HUD_TEXT_Y) for x in (16,32,40,64)]==[2,0,0,0]
    print("BGB 1x confirmed:",name,"and restart")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--bgb",action="store_true")
    args=parser.parse_args()
    rom=args.rom.resolve()
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=2) as pool:
        replays=[]
        for name,run in [("pause",pause_menu),("cuisson",cooking),("signaux",signals),("victoire",victory),("depart",expire)]:
            pad=Pad(rom,audio=name=="signaux",save=BytesIO(COMPLETE_SAVE.read_bytes()))
            try:
                run(pad)
                if name in ("victoire","depart"):
                    assert pad.gb.screen.image.crop((0,128,160,144)).getcolors(1)
                    if args.bgb:
                        replays.append(pool.submit(replay_bgb,rom,name,bytes(pad.demo),pad.gb.screen.image.copy(),Path(tmp)))
                    retry(pad)
            finally:
                pad.gb.stop(False)
        for replay in replays:
            replay.result()
