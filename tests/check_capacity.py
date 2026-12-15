"""Build the two maximum-size campaigns in each language without touching release files."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from build_roms import build, compiler, copy_sources
from rom_support import CARD_STARS_Y, COMPLETE_SAVE, Editor, medals
from story_campaign import EDITOR, read


def stress(prefix):
    read_plan = read(EDITOR / "kitchens.json")["plans"]["quay"]
    places = []
    for i in range(64):
        rows = read_plan.copy()
        rows[-1] = "".join("#" if (i >> b) & 1 else "." for b in range(6)) + "####"
        details = {str(11+b): "scuff" for b in range(6) if ((i+1) >> b) & 1}
        title, name = f"LEVEL NO {i:03}", f"{prefix} {i:03}"
        stage = dict(slot=(i+8)%64, layout=rows, floorVariations=details, seconds=250,
                     threeStars=70, twoStars=120, orders=["SOUP", "SALAD"]*4,
                     name=dict(fr=title, en=title))
        places.append(dict(theme="lighthouse", name=dict(fr=name, en=name), levels=[stage]))
    return dict(version=1, restaurants=places)


def inspect(rom, prefix):
    with COMPLETE_SAVE.open("rb") as battery:
        p = Editor(rom, save=battery)
        try:
            p.frames(230)
            p.keys("start","a")
            p.expect_title(f"{prefix} 000")
            p.keys("a")
            p.expect_title("LEVEL NO 000")
            medals(p, CARD_STARS_Y, 0)  # Legacy slot 8 belonged to Fast-food.
            p.keys("b","b","right","a","a", *(["right"]*63), "a")
            p.expect_title("LEVEL NO 063")
            p.expect(None,15,p.text("stats.dishes", n=8)+"  4:10")
        finally:
            p.gb.stop(False)


if __name__ == "__main__":
    command = compiler(None)
    for prefix in ("RESTO N", "RESTO NO"):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            story = work / "stress.json"
            story.write_text(json.dumps(stress(prefix)), encoding="utf-8")
            for lang in ("fr", "en"):
                print(prefix, lang, flush=True)
                copy_sources(work / lang, story)
                inspect(build(lang, work, command), prefix)
    print("Both lengths and languages fit. First and last cards verified.")
