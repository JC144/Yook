from io import BytesIO
from pathlib import Path
import numpy as np
from pyboy import PyBoy
import argparse
RATE = 192000
hz = RATE / 60 * (4194304 / 70224)
print("Actual sample rate",hz)
parser = argparse.ArgumentParser(description="Record the title loop as signed 8-bit mono PCM.")
parser.add_argument("rom", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
rom = args.rom
gb=PyBoy(str(rom),window="null",sound_emulated=True, sound_sample_rate=RATE,ram_file=BytesIO(bytes(32768)))
gb.set_emulation_speed(0)
try:
    chunks=[]
    changes=[]
    old=None
    for i in range(3770):
        gb.tick(1,False,True)
        a=gb.sound.ndarray[:gb.sound.raw_buffer_head//2]
        chunks.append(a[:,0].copy())
        regs=tuple(gb.memory[p] for p in (0xff12,0xff17,0xff1c,0xff21,0xff22,0xff26))
        if old!=regs:
            changes.append((i,regs))
        old=regs
    print(len(changes), "register changes")
    print(changes[:19])
    x=np.concatenate(chunks)
    print("first samples",np.flatnonzero(x)[:10],np.percentile(x,[0,1,25,50,75,99,100]))
    starts=np.flatnonzero(np.diff((x!=0).astype(int))>0)
    print("active after silence:",starts[1:][np.diff(starts)>0.15*hz][:20] / hz)
    first=starts[1:][np.diff(starts)>0.15*hz][0]+1
    print("first downbeat",first, first/hz)
    x=x[first:]
    with args.output.open("xb") as target:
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
finally:
    gb.stop(False)
