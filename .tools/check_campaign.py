"""Play the campaign using the pad and inspect its screens across cold boots."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from rom_support import (CARD_STARS_Y, COMPLETE_SAVE, LEGACY_SAVE, Editor, Pad, arrows, battery_after,
                         main_menu, medals, play, transition_frames)

# Only the three Market Hall challenges differ from the original campaign.
LEGACY_STARS = [(3,3,3)] * 3 + [(0,0,0)]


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


def navigation(rom):
    p = Editor(rom)
    try:
        main_menu(p)
        for keys, label in [
                ("a a b", "restaurant.fast_food"), ("b right a", "link.host"),
                ("right a b", "link.join"), ("left a a a b", "level.title"),
                ("b b", "link.host"), ("b right a b", "menu.editor"),
                ("right a right a b", "action.erase"), ("b left left left a a", "level.title")]:
            p.keys(*keys.split())
            p.expect_title(p.text(label, n=1))
        # Abandon and retry from the same level, then change modes.
        for _ in range(2):
            p.keys("a")
            p.frames(45)
            assert p.clock() in (109, 110)
            p.keys("start", "down", "down", "a")
            p.frames(45)
            p.expect_title(p.text("level.title", n=1))
        p.keys("b", "b", "right", "a")
        p.expect_title(p.text("link.host"))
    finally:
        p.gb.stop(False)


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


def check_six_level_migration(rom):
    # Released GB Studio save (0x85F1669D). The word at A00B packs
    # Lighthouse 1/2/3 and Market Hall 2/3/1, with four unrelated high bits.
    save = bytearray(32768)
    save[:4] = bytes.fromhex("9d 66 f1 85")
    save[11:13] = bytes.fromhex("b9 f7")
    p = Pad(rom, save=BytesIO(save))
    main_menu(p)
    p.tap("a")
    check_locked_restaurants(p)
    p.tap("a")
    medals(p, CARD_STARS_Y, 0)
    play(p, "BVBVB", 110, expected=3)
    updated = battery_after(p).getvalue()
    assert updated[:20] == b"YOK3\x39\x1e\x03" + bytes(13)

    # Unlock the original two restaurants through normal play. Only the
    # Lighthouse challenges still match their original medal owners.
    p = Pad(rom, save=BytesIO(updated))
    main_menu(p)
    p.tap("a")
    p.tap("a")
    medals(p, CARD_STARS_Y, 3)
    p.tap("right")
    play(p, "VBBVVB", 125, remaining=10, expected=1)
    play(p, "BBVBVVBB", 145, remaining=10, expected=1)
    for orders, duration in (("PWPWP", 75), ("WPWWPW", 85), ("PWWPPWPW", 100)):
        play(p, orders, duration, expected=3)
    p = cold_boot(p, rom)
    try:
        check_saved_levels(p, [(3,1,1), (3,3,3), (1,2,3), (0,0,0)])
    finally:
        p.gb.stop(False)
    print("Six-level GB Studio medals migrated and verified after a cold boot.")


def check_medal_migration(rom):
    # A v2 save with one missing award. Earning it migrates the previously
    # untagged slots without touching the old music preference or workshop.
    save = bytearray(LEGACY_SAVE)
    save[:4] = b"YOK2"
    save[6] &= 0xfc
    save[20:22] = b"UM"
    save[0x1100:0x1200] = b"\x55" * 256  # Uninitialized owner table.
    p = Pad(rom, save=BytesIO(save))
    main_menu(p)
    p.tap("a")
    p.tap("a")
    medals(p, CARD_STARS_Y, 0)
    play(p, "BVBVB", 110, expected=3)
    updated = bytearray(battery_after(p).getvalue())
    assert updated[:4] == b"YOK3" and updated[20:22] == b"UM"
    assert updated[0x1200] == 0
    assert updated[256:0x1100] == save[256:0x1100]
    verify_cuts(rom, save, updated, migrate=True)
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
                check_saved_levels(p, LEGACY_STARS)
        finally:
            p.gb.stop(False)
    print("v2 migration, music preference and per-level record isolation verified.")
    updated[6] |= 0x80  # Give unused neighbor 11 a nonzero score as well.
    interrupted_medals(rom, updated, erase=False)
    interrupted_medals(rom, updated, erase=True)


def interrupted_medals(rom, old, erase):
    # Freeze the v3 ABI independently of the compiler. Replay every prefix
    # of the journal, owner, packed scores and signature across cold boots.
    p = Pad(rom, save=BytesIO(old))
    main_menu(p)
    if erase:
        reset_dialog(p)
        p.tap("right")
        p.tap("a")
        p.frames(20)
    else:
        p.tap("a")
        p.tap("a")
        medals(p, CARD_STARS_Y, 0)
        play(p, "BVBVB", 110, remaining=10, expected=1)
    new = battery_after(p).getvalue()
    verify_cuts(rom, old, new, erase=erase)


def verify_cuts(rom, old, new, *, migrate=False, erase=False):
    log, owner = 0x1200, 0x1120
    assert new[log:log+3] == bytes([0, migrate, 64 if erase else 8])
    assert new[20:22] == old[20:22] == b"UM"
    assert new[4:20] == new[log+7:log+23]
    if erase:
        assert new[4:20] == bytes(16)
    else:
        assert new[6] == (old[6] & 0xfc) | (3 if migrate else 1)
        assert new[owner:owner+4] == new[log+3:log+7] != old[owner:owner+4]

    def reboot(image, expected):
        boot = Pad(rom, save=BytesIO(image))
        boot.gb.tick(185, False)
        result = battery_after(boot).getvalue()
        assert result[:log] == expected[:log], (erase, image[log:log+25], result[:22])
        if expected is new:
            assert result[log] == 0  # Idempotent replay also retires the log.
        assert result[log+25:] == old[log+25:]

    image = bytearray(old)
    for i in range(log, log+25):
        image[i] = new[i]
        reboot(image, old)
    image[log] = 0xd4
    damaged = image.copy()
    damaged[log+23] ^= 1
    reboot(damaged, old)
    reboot(image, new)
    if migrate:
        # This fixture plays an original stage, so the legacy owner and
        # the newly earned owner are identical during the first migration.
        for i in range(0x1100, log):
            image[i] = new[i]
            reboot(image, new)
    owners = [] if erase else range(owner, owner+4)
    signature = range(4) if migrate else []
    for i in [*owners, *range(4,20), *signature, log]:
        image[i] = new[i]
        reboot(image, new)
    assert image == new
    action = "migration" if migrate else "erase" if erase else "owner replacement"
    print("Every simulated campaign write boundary recovered:", action)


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
            ([("LPSLPS",100),("SPLLSPL",110),("SSLPLSPL",130)], None, 3)]:
        for i,(orders,duration) in enumerate(service):
            arrows(p,i>0,i<2)
            medals(p,CARD_STARS_Y,0)
            play(p,orders,duration,remaining=remaining,expected=stars)
    arrows(p,True,False)
    medals(p,CARD_STARS_Y,3)
    p = cold_boot(p,rom)
    check_saved_levels(p, [(3,1,1),(3,3,3),(1,1,1),(3,3,3)])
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
    navigation(rom)
    check_six_level_migration(rom)
    pad = Pad(rom, save=BytesIO(LEGACY_SAVE))
    main_menu(pad)
    check_saved_levels(pad, LEGACY_STARS)
    pad.gb.stop(False)
    check_medal_migration(rom)
    campaign(rom)
