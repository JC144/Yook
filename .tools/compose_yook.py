"""Deux tabliers / Yook. Concert pitches, one column per swung eighth."""
import argparse
from pathlib import Path
from struct import pack
import math
import re

# Hooks are shared by the two cooks: short flutes up top, low reed/strums below.
# . clipped, - singing, ^ bell, , ghost, ~ round, : dry chord chop, / two sixteenths
#      lead                             response                           bass                       kit
score = [
# A. Turn on the lights. F6 | D7 | Gm7 | C7
("C5. F5 A5- _ _ G5. F5 D5.",      "_ A4: _ C5: _ C4. F4. A4",      "F2 _ _ C3. F3 _ C3 A2.", "K h t h K h t g"),
("E5. F#5 A5. _ C6^ _ A5. F#5.",    "_ A4: _ D4:36 F#4. A4. C5 _",   "D2 _ A2. _ D3 _ A2 F#2.", "K h T g K h t h"),
("G5- _ D5. Bb4 _ D5 F5. G5.",     "_ Bb4: _ F4: G4. Bb4 _ D5:",    "G2 _ D3 Bb2. G2 _ D3. B2.", "K h t h K h T g"),
("E5- _ _ _ _ C5. D5. E5.",         "_ G4: Bb4. A4. G4 E4: _ G4:",    "C3 _ G2. _ C3 E3. G3. Bb2.", "K h T h k K t/t o"),
# Am7  D7 | Gm7 C7 | F6 D7 | Gm7 C7
("G5. E5. C5 _ _ D5. F#5 A5.",      "_ C5: _ G4: F#4. A4. C5 _",     "A2 _ E3. Eb3. D3 _ A2. F#2.", "K h t h K h t g"),
("Bb5^ _ A5. G5. _ E5 C5. G4.",     "D5. _ _ Bb4: E4. G4. Bb4 E4:",  "G2 _ D3. Db3. C3 _ G2. E2.", "K h T g K h t h"),
("A4. C5. F5- _ _ E5. D5. C5.",     "_ F4: _ A4: F#4. A4. _ F#4:",    "F2 _ C3. E3. D3 _ A2. F#2.", "K h t h K h t g"),
("Bb4 G4. _ Bb4. C5. _ _ _",        "_ D4:37 F4. _ E4. G4. Bb4. B4.", "G2 _ D3. G2. C3. _ G2. C3.", "K h T h X _ t/g t/T"),
# A'. Same question, then a different kitchen. F6 | A7 | Dm9 | Cm7 F7
("C5. F5 A5- _ _ G5. F5 D5.",      "A4. _ C5. _ D5, C5, A4. F4.",    "F2 _ C3. _ F3 _ C3. Bb2.", "X h t h K h t g"),
("E5. G5 A5 _ C#6^ _ B5. A5.",     "_ C#5: _ E4:37 G4. A4. C#5 _",    "A2 _ E3. _ A3. _ E3. C#3.", "K h T h g K t h"),
("D6^ _ _ C6. A5 _ F5. E5.",        "F5 _ A4. C5. _ E5. _ A4:",       "D3 _ A2. _ D2 F2. A2. B2.", "K h t g K h T h"),
("Eb5- _ G5. Bb5. _ A5 G5. F5.",    "_ G4: _ Eb4:37 A4. C5. Eb5. _",   "C3 _ G2. C3. F2 _ C3. A2.", "K h T h k K t/g T"),
# Bbmaj7 | Bbm6 | F/A D7 | Gm7 C7 -> F7
("D5- _ _ F5. Bb5 _ A5. F5.",       "_ F4: Bb4. D5. _ D5: _ A4:",      "Bb2 _ F3. _ Bb3. _ F3. D3.", "K g t h K h t g"),
("Db5- _ _ F5. G5 _ F5. Db5.",      "_ F4: Bb4. Db5. _ Db5: _ G4:",    "Bb2 _ F3. _ G3 _ F3. Bb2.", "K h t h K h T h"),
("C5. F5. A5 _ _ F#5. E5. D5.",     "A4. _ C5. _ A4. C5. A4 F#4.",     "A2 _ C3. E3. D3 _ A2. F#2.", "K h T h K g t h"),
("Bb4. D5. E5 _ F5- _ _ _",         "G4. Bb4. C5. Bb4. A4. C5. Eb5. C5.", "G2. _ C3. _ F2+ _ _ A2.", "K _ T _ X g t/t t/g"),
# B. A quieter half-time bridge, second chef leads in the lower octave.
# Bbmaj7 | Bbm6 | Am7 | D7b9
("_ _ _ _ F5, A5, D6, _",           "D4~ F4~ A4- _ _ G4~ F4~ D4~",   "Bb2+ _ _ _ F2 _ A2. Bb2.", "k _ g h t _ g _"),
("_ _ _ _ F5, G5, Db6, _",          "Db4~ F4~ G4- _ _ F4~ Db4~ Bb3~", "Bb2+ _ _ _ F2 _ G2. Bb2.", "k _ g h t _ g h"),
("_ _ _ _ E5, G5, C6, _",           "C4~ E4~ G4- _ _ A4~ C5~ E5~",   "A2+ _ _ _ E2 _ G2. A2.", "k _ g h t _ g _"),
("F#5 _ _ Eb5. D5 _ C5. A4.",      "D5- _ _ C5. A4~ _ F#4. Eb4.",   "D3+ _ _ _ A2 _ F#2. D2.", "k _ h g T h t g"),
# Gm9 | G9 | C9sus4 | C7
("Bb4~ D5~ F5- _ _ A5. G5. F5.",   "_ _ _ _ D4~ F4~ G4~ Bb4~",      "G2 _ D3. _ G3 _ F3. D3.", "K g t h K g t h"),
("B4~ D5~ F5- _ _ G5. F5. D5.",    "_ _ _ _ D4~ F4~ G4~ B4~",       "G2 _ D3. _ G3 _ F3. B2.", "K h T h K g t h"),
("C5. D5. F5 _ G5. A5. Bb5 _",     "G4. Bb4. D5 _ E5. F5. G5 _",     "C3 _ G2. C3. Bb2 _ G2. Bb2.", "K h t h K h t/t o"),
("A5. G5. E5. _ _ _ G4. Bb4/B4",   "F5. E5. C5. _ _ E4. G4. _",      "A2. Bb2. C3. _ _ _ G2. E2.", "T t K _ _ g t/g t/T"),
# A''. Both cooks. F6 | D7 | Gm7 | C7
("C5. F5 A5- _ _ G5. F5 D5.",      "A4. C5. F5 _ D5. C5. A4. F4.",    "F2 _ _ C3. F3 _ C3 A2.", "X h t h K h t g"),
("E5. F#5 A5. _ C6^ _ A5. F#5.",    "C5. D5. F#5. _ A5. _ F#5. D5.",  "D2 _ A2. _ D3 _ A2 F#2.", "K h T h g K t h"),
("G5- _ D5. Bb4 _ D5 F5. G5.",     "Bb4 _ _ F4: G4. Bb4 D5. Bb4.",    "G2 _ D3 Bb2. G2 _ D3. B2.", "K h t h K h T g"),
("E5- _ _ _ _ G5. A5. Bb5.",        "_ G4: Bb4. A4. G4 E5. F5. G5.",   "C3 _ G2. _ C3 D3. E3. G3.", "K h T h k K t/g T"),
# Am7 D7 | Gm7 C7 | F6 | F6 C7
("C6^ _ A5. E5. _ F#5 G5. A5.",    "E5 _ C5. A4. C5. D5. _ F#5.",     "A2 _ E3. Eb3. D3 _ A2. F#2.", "K h T g K h t g"),
("Bb5^ _ G5. D5. _ E5 F5. G5.",    "D5 _ Bb4. G4. Bb4. C5. _ E5.",    "G2 _ D3. Db3. C3 _ G2. E2.", "K h T g K h t h"),
("A5. G5 F5 _ C5. D5 A4. C5.",   "F5. E5. D5 _ A4. Bb4. F4. G4.",   "F2 _ C3. _ A2. Bb2. C3. E3.", "K h t h K h t/t g"),
("F5- _ _ _ _ _ G4. Bb4/B4",       "A4- _ C5, F5, _ E4. G4. _",       "F3+ _ _ _ _ C3. G2. E2.", "X _ _ _ _ g t/g t/T"),
]
out = bytearray()
def put(fmt, *data):
    out.extend(pack('<' + fmt, *data))

def label(s):
    put('256p', s.encode())

put('I',6)
label("Deux tabliers")
label("Yook")
label("Title & menus / F major / 32 bars. I. Red apron  II. Blue apron  III. After hours  IV. Together")

def instrument(kind, name="", vol=0, step=0, duty=0, length=0, level=0, wave=0, short=False, bend=(), soften=False):
    put("I",kind)
    label(name)
    put("IBBIB", (256 if kind==1 else 64)-length if length else 0, bool(length), vol, int(step!=0), step)
    put("IIIBIIIB",0,0,0,duty,level,wave,short,bool(bend or soften))
    for k in range(64):
        v=bend[k] if k<len(bend) else None
        if soften:
            put("IIIIB",90,0,5 if k==4 else 0,9 if k==3 else 0,128 if k==3 else 0)
        else:
            put("IIIIB",90 if v is None else v+36,0,k+1 if k==len(bend) else 0,0,0)

instrument(0,"Rouge",9,3,1,soften=True)              # 1
instrument(0,"Pique",9,3,1,46)           # 2
instrument(0,"Chant",9,5,1,soften=True)              # 3
instrument(0,"Cloche",10,4,0)             # 4
instrument(0,"Bleu",6,3,2)                # 5
instrument(0,"Pas",6,2,2,39)              # 6
instrument(0,"Pompe",7,2,1,29)            # 7
instrument(0,"Echo",5,2,0)                # 8
instrument(0,"Rond",8,3,2)                # 9
instrument(0,"Souffle",8,5,2)             # 10
instrument(0,"Grace",8,1,1,19)            # 11
for _ in range(4): instrument(0)
instrument(1,"Basse",level=1,length=87)
instrument(1,"Rebond",level=1,length=42)
instrument(1,"Tenue",level=1,length=157)
for _ in range(12): instrument(1)
instrument(2,"Casserole",9,1,length=38,bend=(0,-6,-10,-12))
instrument(2,"Planche",8,1,length=20,short=True,bend=(0,-4))
instrument(2,"Brosse",7,1,length=30,bend=(0,-6,-8))
instrument(2,"Sel",5,1,length=10)
instrument(2,"Poivre",4,1,length=6)
instrument(2,"Vapeur",6,2,length=49)
instrument(2,"Bol",7,1,length=28,bend=(0,-5,-9))
instrument(2,"Feu",6,2,length=48,bend=(0,-2,-4))
for _ in range(7): instrument(2)
for i in range(32):
    t = math.tau*i/32
    put('B', round(7.5+5.0*math.sin(t)+1.7*math.sin(2*t)+1.0*math.sin(3*t)+0.35*math.sin(5*t)))
out.extend(bytes(15*32))
assert len(score)==32
put("IBII",8,0,0,len(score))
kits = {'K':(32,1),'t':(38,2),'T':(46,3),'h':(49,4),'g':(47,5),'o':(51,6),'k':(31,7),'X':(50,8)}
def note(s, ch):
    if s=='_':return 90,0,0
    if ch==3:return (*kits[s],0)
    m=re.fullmatch(r'([A-G])([b#]?)([0-9])([.,~:^+-]?)([0-9a-f]{2})?',s)
    n,acc,o,t,arp=m.groups()
    p=12*(int(o)-2)+(0,2,4,5,7,9,11)['CDEFGAB'.index(n)]+{'b':-1,'#':1,'':0}[acc]+(12 if ch==2 else 0)
    assert 0<=p<=71
    ins=[{'':1,'.':2,'-':3,'^':4,',':8,'~':9},{'':5,'.':6,':':7,',':8,'~':9,'-':10},{'':1,'.':2,'+':3}][ch][t]
    return p,ins,int(arp or '0',16)
for pattern in range(32):
    put("I",pattern)
    ch=pattern%4
    for bar in range(pattern//4*4,pattern//4*4+4):
        beat=score[bar][ch].split()
        assert len(beat)==8, (bar,ch,beat)
        for j,s in enumerate(beat):
            notes=s.split('/')
            for r in range(2):
                n,ins,fx=note(notes[r] if r<len(notes) else '_',ch)
                if ch==0 and len(notes)>1:ins=11
                if ch==3 and r==0:
                    if 16<=bar<22:
                        if bar==16 and j==0:fx=0xf07
                    else:fx=0xf06 if j%2 else 0xf08
                if ch<2 and r==1 and j>0 and beat[j-1].endswith('-') and s=='_':
                    fx=0x422 if ch==0 else 0x423
                put("IIIIB",n,ins,0,fx>>8,fx&255)
for ch in range(4):
    put("10I",9,*range(ch,32,4),0)
out.extend(bytes(64))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path, help="new .uge file for the original score")
with parser.parse_args().output.open("xb") as target:
    target.write(out)
print(len(out),"bytes")
