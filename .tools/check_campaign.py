"""Play the campaign using the pad and inspect its screens across cold boots."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from rom_support import (CARD_STARS_Y, COMPLETE_SAVE, Pad, arrows, battery_after, main_menu, medals,
                         play, transition_frames)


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
    p = Pad(rom, save=battery_after(p))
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


def check_medal_migration(rom):
    # A v2 save with one missing award. Earning it migrates the previously
    # untagged slots without touching the old music preference or workshop.
    save = bytearray(COMPLETE_SAVE.read_bytes())
    save[:4] = b"YOK2"
    save[6] &= 0xfc
    save[20:22] = b"UM"
    p = Pad(rom, save=BytesIO(save))
    main_menu(p)
    p.tap("a")
    p.tap("a")
    medals(p, CARD_STARS_Y, 0)
    play(p, "BVBVB", 110, expected=3)
    updated = bytearray(battery_after(p).getvalue())
    assert updated[:4] == b"YOK3" and updated[20:22] == b"UM"
    assert updated[256:0x1100] == save[256:0x1100]
    for replaced in (False, True):
        if replaced:
            # One challenge at slot 8 has a different owner. All other
            # records, including slots adjacent in the same byte, must survive.
            updated[0x1100+4*8] ^= 1
        p = Pad(rom, save=BytesIO(updated))
        try:
            main_menu(p)
            if replaced:
                check_saved_levels(p, [(0,3,3)])
            else:
                check_saved_levels(p, [(3,3,3)]*4)
        finally:
            p.gb.stop(False)
    print("v2 migration, music preference and per-level record isolation verified.")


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
    rom = parser.parse_args().rom
    check_medal_migration(rom)
    campaign(rom)
