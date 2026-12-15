"""Exercise the cartridge's music switch, service cues and last-ten-second tempo."""
import argparse
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from rom_support import COMPLETE_SAVE, Editor, Pad


def recording(rom):
    import numpy as np
    from record_yook import record, downbeats, hz
    # Two onsets exactly on block boundaries, separated by silence.
    samples = np.zeros(65537, dtype=np.int8)
    samples[32768::32768] = 1
    assert list(downbeats(samples, 32768)) == [65536]
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "title.s8"
        tracemalloc.start()
        try:
            record(rom, output)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        print(f"Recorder peak {peak/2**20:.1f} MiB in traced allocations")
        assert peak < 64 * 2**20
        data = output.read_bytes()
        assert 56*hz < len(data) < 64*hz and data[0] != 0
        try:
            record(rom, output)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Overwrote an existing recording")
        assert output.read_bytes() == data


def audible_frames(p, count):
    audible = 0
    for _ in range(count):
        p.gb.tick(1, True, True)
        sound = p.gb.sound
        samples = sound.ndarray[:sound.raw_buffer_head // 2, 0]
        if len(samples) and samples.max() != samples.min():
            audible += 1
    return audible


def switch_music(rom, battery, was_on):
    p = Editor(rom, audio=True, save=BytesIO(battery))
    updated = BytesIO()
    try:
        p.frames(155)  # Past the emulator boot sound.
        audible = audible_frames(p, 90)
        assert (audible > 0) == was_on
        p.keys("start", "right", "right", "right", "a")
        p.expect_title(p.text("settings.music"))
        p.expect(None, 13, p.text("settings.music_on" if was_on else "settings.music_off"))
        assert p.gb.screen.image.crop((0, 120, 160, 144)).getcolors(1), "Music footer should be blank"
        p.tap("a")
        p.expect(None, 13, p.text("settings.music_off" if was_on else "settings.music_on"))
        audible = audible_frames(p, 90)
        assert (audible > 0) != was_on
    finally:
        p.gb.stop(ram_file=updated)
    return updated.getvalue()


def service_cues(rom, battery, enabled):
    p = Pad(rom, audio=True, save=BytesIO(battery))
    try:
        p.start()  # Still able to select the unlocked lighthouse on a legacy save.
        audible = audible_frames(p, 90)
        assert (audible > 0) == enabled
        p.tap("a")  # Rejected action on an empty tile, pulse 2.
        assert p.gb.memory[0xff17] == 0xe2
        audible = audible_frames(p, 18)
        assert audible == 18
        assert p.gb.memory[0xff17] == 0xe2
        p.start_soup()
        p.frames(480)
        p.collect_soup()
        p.go("pass")
        p.tap("a")  # Two delivery notes on pulse 1.
        assert p.gb.memory[0xff12] == 0xd2
        audible = audible_frames(p, 21)
        assert audible == 21
        assert p.gb.memory[0xff12] == 0xd2
        p.frames(45)
        audible = audible_frames(p, 90)
        assert (audible > 0) == enabled
        p.tap("start")
        audible = audible_frames(p, 90)
        assert audible == 0
        p.tap("start")
        audible = audible_frames(p, 90)
        assert (audible > 0) == enabled
    finally:
        p.gb.stop(False)


def tempo(rom, battery):
    p = Pad(rom, audio=True, save=BytesIO(battery))
    try:
        p.start()
        p.frames(45 * 60)
        # Compare the instruments on both pulse channels to the same passage
        # one 56-second loop earlier. This checks the actual driver, not a flag.
        notes = []
        change = None
        for frame in range(75 * 60):
            p.frames(1)
            notes.append((p.gb.memory[0xff12], p.gb.memory[0xff17]))
            if frame > 60 * 60 and change is None and p.clock() == 10:
                change = frame
            if change and frame == change + 580:
                break
        assert change and p.clock() == 1
        loop = round(56 * 59.7275)
        for interval, speed in ((range(-420, 0), 1), (range(580), 4/3)):
            matches = sum(notes[change+i] == notes[change-loop+round(i*speed)] for i in interval)
            assert matches > len(interval)*0.90, (speed, matches)
        p.frames(60)
        audible = audible_frames(p, 60)
        assert audible == 0  # Timeout screen.
        p.tap("b")
        p.frames(60)
        audible = audible_frames(p, 90)
        assert audible > 0
    finally:
        p.gb.stop(False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    rom = parser.parse_args().rom
    original = COMPLETE_SAVE.read_bytes()
    muted = switch_music(rom, original, True)
    service_cues(rom, muted, False)
    restored = switch_music(rom, muted, False)
    assert restored == original
    service_cues(rom, restored, True)
    tempo(rom, restored)
    recording(rom)
    print("Music preference, cold boot, effects, pause, final ten seconds and menu return verified.")
