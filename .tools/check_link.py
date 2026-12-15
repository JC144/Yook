"""Play a Food Truck service on two BGB instances connected by a local Link cable."""
import argparse
import json
from binascii import crc_hqx
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from PIL import Image
from build_roms import build, compiler, copy_sources
from rom_support import BGB_MASK, CATALOG, HUD_TEXT_Y, ROOT, Editor, assert_title, read_digit
from story_campaign import EDITOR, read


def level_access(rom):
    p = Editor(rom)
    try:
        p.frames(230)
        p.keys("start","right")
        p.expect_title(p.text("menu.multi"))
        p.keys("a","right","a")
        p.expect_title(p.text("link.connect"))
        p.keys("b","left","a")
        for i, restaurant in enumerate(("fast_food", "truck", "lighthouse", "market")):
            if i:
                p.keys("right")
            p.expect_title(p.text("restaurant."+restaurant))
            p.keys("a")
            for level in range(3):
                if level:
                    p.keys("right")
                p.expect_title(p.text("level.title", n=level+1))
                p.keys("a")
                p.expect_title(p.text("link.connect"))
                p.keys("b")
            p.keys("b")
        p.keys("b","b","left","a","a")
        p.expect_title(p.text("restaurant.market"))  # Opening it still requires solo progress.
    finally:
        p.gb.stop(False)
    print("Both lobby roles, all twelve original levels and independent solo locks verified.")


def movie(role):
    frames = bytearray(230)

    def key(button, held=3, rest=21):
        frames.extend([BGB_MASK[button]] * held)
        frames.extend(bytes(rest))

    key("start", rest=45)
    key("right")
    key("a")  # MULTI
    if role == "host":
        key("a")  # Host chooses Food Truck on a fresh save
        key("right")
        key("a")
        key("a")
    else:
        key("right")
        key("a")  # Join before the host starts
    frames.extend(bytes(600 - len(frames)))
    # J1 loads the press. J2 takes the hot panini and serves it.
    if role == "host":
        key("left", 64, 32)
        key("up", 16)
        key("a")
        key("down", 16)
        key("a")
        key("right", 95)
    else:
        key("left", 80)
        key("down", 16)
        frames.extend(bytes(1280 - len(frames)))
        key("a")
        key("right", 130)
        key("a")
    frames.extend(bytes(1600 - len(frames)))
    return frames


def relay(source, target, inject):
    # BGB link protocol 1.4 uses eight-byte TCP messages. Preserve its clocks
    # and acknowledgements, damaging only the emulated cable's data byte.
    buffered = bytearray()
    count = 0
    old_pad = None
    window = deque(maxlen=12)
    replayed = 0
    try:
        while chunk := source.recv(4096):
            buffered.extend(chunk)
            end = len(buffered) - len(buffered) % 8
            for i in range(0, end, 8):
                if buffered[i] in (104, 105):
                    count += 1
                    if inject and old_pad is None:
                        window.append(buffered[i+1])
                        candidate = bytes(window)
                        if (len(candidate) == 12 and candidate[:2] == b"\x59\x44"
                                and crc_hqx(candidate[:10], 0xffff) == int.from_bytes(candidate[10:], "little")):
                            old_pad = candidate
                    if inject and (count % 173 == 7 or 20 <= count < 48 or 1100 <= count < 1370):
                        buffered[i+1] = 0xff
                    elif inject and old_pad and 1650 <= count < 1662:
                        buffered[i+1] = old_pad[count - 1650]
                        replayed += 1
            if end:
                target.sendall(buffered[:end])
                del buffered[:end]
    except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
        pass
    finally:
        try:
            target.shutdown(socket.SHUT_WR)
        except OSError:
            pass
    return replayed


def linked_game(rom, directory, faults=False, guest_rom=None, *, mismatch=False):
    with ExitStack() as stack:
        sockets, games = [], []
        proxy = stack.enter_context(socket.socket())
        proxy.bind(("127.0.0.1", 0))
        proxy.listen(1)
        proxy.settimeout(10)
        with socket.socket() as available:
            available.bind(("127.0.0.1", 0))
            host_port = available.getsockname()[1]
        for role, option, port in (("host", "-listen", host_port),
                                   ("guest", "-connect", proxy.getsockname()[1] if faults else host_port)):
            demo = directory / (role + ".dem")
            demo.write_bytes(movie(role)[:600] if mismatch else movie(role))
            cartridge = guest_rom if role == "guest" and guest_rom else rom
            games.append(subprocess.Popen([
                str(ROOT / ".tools/bgb/bgb.exe"), "-headless", "-nobatt",
                "-rom", str(cartridge.resolve()), option, "127.0.0.1:" + str(port), "-demoplay", str(demo),
                "-screenonexit", str(directory / (role + ".bmp")),
            ]))
            stack.callback(games[-1].kill)
        if faults:
            guest = stack.enter_context(proxy.accept()[0])
            for attempt in range(50):
                try:
                    host = stack.enter_context(socket.create_connection(("127.0.0.1", host_port)))
                    break
                except ConnectionRefusedError:
                    if attempt == 49:
                        raise
                    time.sleep(0.02)
            sockets = [host, guest]
            for sock in sockets:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        with ThreadPoolExecutor(2) as pool:
            transfers = [pool.submit(relay, sockets[i], sockets[1-i], i == 1)
                         for i in range(len(sockets))]
            try:
                for game in games:
                    assert game.wait(timeout=80) == 0
            finally:
                for game in games:
                    if game.poll() is None:
                        game.kill()
                        game.wait()
            replayed = [transfer.result() for transfer in transfers]
            if faults:
                assert replayed == [0, 12], "loss burst and stale packet were not exercised"

    if mismatch:
        for role, cartridge in (("host", rom), ("guest", guest_rom)):
            lang = "en" if cartridge.stem.endswith("-en") else "fr"
            with Image.open(directory / (role + ".bmp")) as screen:
                assert_title(screen, CATALOG["link.mismatch"][lang])
        print("BGB Link: incompatible campaign reported on both consoles.")
        return

    clocks = []
    for role in ("host", "guest"):
        with Image.open(directory / (role + ".bmp")) as screen:
            assert read_digit(screen, 64, HUD_TEXT_Y) == 1, (role, "shared delivery")
            assert read_digit(screen, 80, HUD_TEXT_Y) == 5, (role, "ticket target")
            clocks.append(sum(read_digit(screen,x,HUD_TEXT_Y) * m for x,m in ((16,60),(32,10),(40,1))))
    assert 0 < min(clocks) <= max(clocks) < 75 and abs(clocks[0] - clocks[1]) <= 1, clocks
    print("BGB Link: J1 cooked, J2 served, both have 1/5 deliveries. Clocks:", clocks)


def incompatible_games(rom):
    for change in ("duration", "order"):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            story = read(EDITOR / "story.json")
            truck = story["restaurants"][1]["levels"]
            if change == "duration":
                truck[0]["seconds"] += 20
            else:
                truck.reverse()
            path = work / "changed.json"
            path.write_text(json.dumps(story), encoding="utf-8")
            copy_sources(work / "en", path)
            guest = build("en", work, compiler(None))
            linked_game(rom, work, guest_rom=guest, mismatch=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("--loss", action="store_true", help="inject one-way loss and corrupt bytes")
    parser.add_argument("--guest-rom", type=Path, help="use a second cartridge for player 2")
    parser.add_argument("--incompatible", action="store_true", help="also build a reordered and a retimed guest")
    args = parser.parse_args()
    level_access(args.rom)
    if args.guest_rom:
        level_access(args.guest_rom)
    with tempfile.TemporaryDirectory() as output:
        linked_game(args.rom, Path(output), args.loss, args.guest_rom)
    if args.incompatible:
        incompatible_games(args.rom)
