"""Play a Food Truck service on two BGB instances connected by a local Link cable."""
import argparse
import json
from binascii import crc_hqx
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from io import BytesIO
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from PIL import Image
from build_roms import build, compiler, copy_sources
from rom_support import (BGB_MASK, CATALOG, COMPLETE_SAVE, HUD_TEXT_Y, ROOT, Editor,
                         assert_title, battery_after, read_digit)
from story_campaign import EDITOR, read

OVERLAY_Y = {"select": 0, "start": 88}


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


def exchange(sender, receiver):
    # PyBoy emulates disconnected serial ports. Bridge the published packet
    # to the peer's RX ring, leaving CRC, sequencing and gameplay on the ROM.
    tx, rx = sender.gb, receiver.gb
    start = tx.address("_coop_outgoing") + 12 * tx.memory[tx.address("_coop_published")]
    head = rx.memory[rx.address("_coop_head")]
    tail = rx.memory[rx.address("_coop_tail")]
    if (tail - head - 1) % 64 < 12:
        return
    for byte in tx.memory[start:start+12]:
        rx.memory[rx.address("_coop_incoming") + head] = byte
        head = (head + 1) % 64
    rx.memory[rx.address("_coop_head")] = head
    # Game Boy J_A in the pressed byte of a host/guest input packet.
    if tx.memory[start+1] in (0x43, 0x44) and tx.memory[start+7] & 0x10:
        return tx.memory[start+4] | tx.memory[start+5] << 8


def linked_frames(players, count, presses=None):
    for i in range(count):
        if not i % 4:
            for j, sender in enumerate(players):
                sequence = exchange(sender, players[1-j])
                if presses is not None and sequence is not None:
                    presses[j].add(sequence)
        for pad in players:
            pad.frames(1)


@contextmanager
def truck_service(rom, guest_rom):
    original = bytearray(COMPLETE_SAVE.read_bytes())
    original[7] &= 0xfc  # Slot 12 must be eligible to earn solo medals.
    host, guest = players = [Editor(path, save=BytesIO(original)) for path in (rom, guest_rom)]
    try:
        for p in players:
            p.frames(230)
            p.keys("start", "right", "a")
        guest.keys("right", "a")
        host.keys("a", "right", "a", "a")
        linked_frames(players, 110)
        for p in players:
            assert 70 <= p.clock() <= 75
        yield players
    finally:
        saves = [battery_after(p).getvalue() for p in players]
    assert saves == [original, original], "Link changed solo data"


def expect_window(p, y):
    actual = p.gb.memory[0xff4a]
    assert actual == y, (p.lang, "window Y", actual, "expected", y)


def wait_for_link(p):
    p.frames(125)  # No packets from the peer.
    expect_window(p, 104)


def check_lobby(players):
    for p, title in zip(players, ("link.host", "link.join")):
        assert p.gb.memory[p.gb.address("_coop_role")] == 0
        expect_window(p, 144)
        p.expect_title(p.text(title))


def interrupted_exit(rom, guest_rom, key, quitter, *, peer_waits):
    with truck_service(rom, guest_rom) as players:
        local, peer = players[quitter], players[1-quitter]
        local.gb.button(key, 1)
        linked_frames(players, 32)
        for p in players:
            expect_window(p, OVERLAY_Y[key])
        wait_for_link(local)
        if peer_waits:
            wait_for_link(peer)

        # Only the cancelling console gets B. Deliver its GOODBYE to the peer.
        local.keys("b")
        assert local.gb.memory[local.gb.address("_coop_role")] == 0
        exchange(local, peer)
        for p in players:
            p.frames(96)
        check_lobby(players)
        for p in players:
            p.keys("b", "left", "a", "a", "a")  # Story, Food Truck, level 1
            p.frames(40)
            assert p.gb.memory[p.gb.address("_coop_role")] == 0
            assert p.number(64, HUD_TEXT_Y) == 0 and p.number(80, HUD_TEXT_Y) == 5
            before = p.clock()
            p.frames(60)
            assert 74 <= before <= 75 and p.clock() < before, (p.lang, key, before)


def full_service(rom, guest_rom):
    for key in OVERLAY_Y:
        for quitter in (0, 1):
            interrupted_exit(rom, guest_rom, key, quitter, peer_waits=True)
            interrupted_exit(rom, guest_rom, key, quitter, peer_waits=False)
    print("Link: book and pause exits via B and peer goodbye, solo restart and saves verified.")

    def press(key, held=1, rest=24, chefs=(0,), presses=None):
        for i in chefs:
            players[i].gb.button_press(key)
        linked_frames(players, held, presses)
        for i in chefs:
            players[i].gb.button_release(key)
        linked_frames(players, rest, presses)

    def panini(chef):
        press("left", 80, chefs=(chef,))
        press("up", chefs=(chef,))
        press("a", chefs=(chef,))
        press("down", chefs=(chef,))
        press("a", rest=260, chefs=(chef,))
        press("a", chefs=(chef,))
        press("right", 80, chefs=(chef,))

    def waffle():
        # Walk from the pass to the mix one block at a time.
        for _ in range(3):
            press("left")
        press("down")
        press("a")
        press("left")
        press("up")
        press("a")
        press("b", 72)
        press("a")
        press("right")
        press("right")
        press("right")
        press("up")
        press("a", rest=380)
        press("a")
        press("right", 32)

    with truck_service(rom, guest_rom) as players:
        for key, y in OVERLAY_Y.items():
            paused = [p.clock() for p in players]
            press(key, chefs=(1,))
            rect = (0, y, 160, 144)
            windows = [p.snap(rect) for p in players]
            for p in players:
                expect_window(p, y)
                wait_for_link(p)
            linked_frames(players, 100)
            for p, window in zip(players, windows):
                expect_window(p, y)
                assert p.snap(rect) == window, (p.lang, key, "Overlay changed after reconnect")
            press(key)
            for p, before in zip(players, paused):
                assert before - p.clock() in (0, 1)
        for n in range(1, 5):
            if n % 2:
                panini(0)
            else:
                waffle()
            press("a", rest=48)
            for p in players:
                assert p.number(64, HUD_TEXT_Y) == n, (p.lang, n, p.clock())
        # Both chefs bring a matching panini to the last ticket.
        panini(0)
        panini(1)
        for p in players:
            assert not p.gb.screen.image.crop((144,128,160,144)).getcolors(1)
        presses = [set(), set()]
        press("a", rest=72, chefs=(0,1), presses=presses)
        assert len(presses[0] & presses[1]) == 1, "Final presses landed on different input blocks"
        for p in players:
            assert p.number(112, 96) == p.number(128, 96) == 5
        press("a", rest=100, chefs=(1,))
        for p in players:
            assert p.number(64, HUD_TEXT_Y) == 0 and p.clock() >= 72
        press("start")
        press("down")
        press("down")
        press("a", rest=96)
        check_lobby(players)
    print("Link: wait, reconnect, pause, 5/5, simultaneous final delivery, replay, quit and solo saves verified.")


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
                    status = game.wait(timeout=80)
                    assert status == 0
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
    parser.add_argument("--virtual", action="store_true", help="only run the complete PyBoy session")
    parser.add_argument("--guest-rom", type=Path, help="use a second cartridge for player 2")
    parser.add_argument("--incompatible", action="store_true", help="also build a reordered and a retimed guest")
    args = parser.parse_args()
    level_access(args.rom)
    if args.guest_rom:
        level_access(args.guest_rom)
    if args.virtual:
        full_service(args.rom, args.guest_rom or args.rom)
        raise SystemExit(0)
    with tempfile.TemporaryDirectory() as output:
        linked_game(args.rom, Path(output), args.loss, args.guest_rom)
    if args.incompatible:
        incompatible_games(args.rom)
