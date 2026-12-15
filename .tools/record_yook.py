"""Record the title loop as signed 8-bit mono PCM."""
import argparse
from io import BytesIO
from pathlib import Path

import numpy as np
from pyboy import PyBoy

RATE = 192000
hz = RATE / 60 * (4194304 / 70224)


def capture(rom):
    gb = PyBoy(str(rom), window="null", sound_emulated=True, sound_sample_rate=RATE,
               ram_file=BytesIO(bytes(32768)))
    gb.set_emulation_speed(0)
    samples, changes = bytearray(), []
    try:
        for i in range(3770):
            gb.tick(1, False, True)
            samples.extend(gb.sound.ndarray[:gb.sound.raw_buffer_head//2, 0].tobytes())
            regs = tuple(gb.memory[p] for p in (0xff12,0xff17,0xff1c,0xff21,0xff22,0xff26))
            if not changes or changes[-1][1] != regs:
                changes.append((i, regs))
    finally:
        gb.stop(False)
    return np.frombuffer(samples, dtype=np.int8), changes


def downbeats(samples, block=65536):
    # Overlap by one sample to catch an onset at a block boundary.
    previous = None
    for start in range(0, len(samples), block):
        active = (samples[start:start+block+1] != 0).view(np.int8)
        for offset in np.flatnonzero(np.diff(active) > 0):
            onset = start + int(offset) + 1
            if previous is not None and onset - previous > 0.15 * hz:
                yield onset
            previous = onset


def record(rom, output):
    if output.exists():
        raise FileExistsError(output)
    print("Actual sample rate", hz)
    x, changes = capture(rom)
    print(len(changes), "register changes")
    print(changes[:19])
    print("sample percentiles", np.percentile(x, [0,1,25,50,75,99,100]))
    starts = list(downbeats(x))
    if not starts:
        raise ValueError("No title downbeat detected")
    print("active after silence:", np.array(starts[:20]) / hz)
    first = starts[0]
    print("first downbeat",first, first/hz)
    x=x[first:]
    with output.open("xb") as target:
        x.tofile(target)
    print("length",len(x)/hz)
    for t in (0,.25,.5,.75,1,1.25,2,14,28,42,55,55.75,56,56.25,56.5):
        a=x[int((t+.02)*hz):int((t+.12)*hz)]
        A=np.abs(np.fft.rfft((a-a.mean())*np.hanning(len(a))))/len(a)
        f=np.fft.rfftfreq(len(a),1/hz)
        loc=[k for k in range(3,240) if A[k]>A[k-1] and A[k]>A[k+1]]
        peaks=sorted(loc,key=lambda k:-A[k])[:4]
        print(t,' '.join(f'{f[k]:.0f}Hz/{A[k]:.2f}' for k in peaks))
    print("loop check:",np.corrcoef(x[:int(hz*1.6)],x[round(56*hz):round(56*hz)+int(hz*1.6)])[0,1])
    print("Last 6s")
    print([c for c in changes if c[0]>3350][:32])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    record(args.rom, args.output)
