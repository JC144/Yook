"""Fast checks of gameplay IDs, generated files, campaign fingerprints and GBVM routing."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import re
import json
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from build_roms import ROOT, copy_sources, report_banks
from localization import load_catalog
from rom_support import route
from story_campaign import (EDITOR, check_layout, compile_story, expanded_levels, ordered, read,
                            rule_header, tool_list)

ENGINE = ROOT / "plugins/phare/engine"
RULES = read(EDITOR / "kitchens.json")
STORY = read(EDITOR / "story.json")
CATALOG = load_catalog()


def tables(story, lang="fr", rules=RULES):
    return compile_story(story, rules, CATALOG, lang)


def identity(story, lang="fr", rules=RULES):
    header = tables(story, lang, rules)
    link = re.search(r"#define STORY_FINGERPRINT (\w+)", header)[1]
    revisions = dict(re.findall(r'\{(\d+), "[^"]+", (0x\w+UL)\}', header))
    return link, revisions


class Campaign(unittest.TestCase):
    def test_identity(self):
        link, medals = identity(STORY)
        self.assertEqual(len(medals), 12)
        self.assertEqual((link, medals), identity(STORY, "en"))
        s = deepcopy(STORY)
        for place in s["restaurants"]:
            place["levels"] = expanded_levels(place)
        first = s["restaurants"][0]["levels"][0]
        first.update(name={"fr":"NOUVEAU", "en":"NEW"}, cabinetSkin="market",
                     wallVariations={"0":"wheel"}, wallSkin="market", floorSkin="food_truck")
        self.assertEqual((link, medals), identity(s))
        s["restaurants"].reverse()
        reordered, same = identity(s)
        self.assertNotEqual(link, reordered)
        self.assertEqual(same, medals)
        for field in ("threeStars", "twoStars", "seconds", "orders", "layout"):
            s = deepcopy(STORY)
            truck = s["restaurants"][1]
            first = truck["levels"][0]
            if field == "orders":
                first["orders"].pop()
            elif field == "layout":
                first["layout"] = truck["layout"][:-1] + ["##########"]
                first["floorVariations"] = {}
            else:
                first[field] += 1
            changed, after = identity(s)
            self.assertNotEqual(changed, link, field)
            self.assertEqual([k for k in medals if medals[k] != after[k]], ["12"])
        self.assertNotEqual(identity(STORY, rules=dict(RULES, rulesVersion=2))[0], link)

    def test_legacy_and_defaults(self):
        for lang in ("fr","en"):
            tables(read(EDITOR / "examples/legacy-v1.json"), lang)
            explicit = deepcopy(STORY)
            for place in explicit["restaurants"]:
                levels = expanded_levels(place)
                theme = place["theme"]
                place.clear()
                place.update(theme=theme, levels=levels)
            self.assertEqual(tables(explicit, lang), tables(STORY, lang))

    def test_masks_and_variants(self):
        self.assertEqual(ordered(RULES["recipes"]), ["SOUP","SALAD","BURGER","SIDE_SALAD","HOT_PANINI","WAFFLE"])
        self.assertEqual("".join(c for c, _ in tool_list(RULES)), ".#@GXIJTDMCBSAKNLURPFHVW")
        shuffled = deepcopy(RULES)
        for key in ("tools", "recipes", "wallVariations", "floorVariations", "themes"):
            shuffled[key] = dict(reversed(list(shuffled[key].items())))
        self.assertEqual(rule_header(shuffled), rule_header(RULES))
        self.assertEqual(tables(STORY, rules=shuffled), tables(STORY))
        for bad in (0, 1, 4):
            shuffled["variationIds"]["floorVariations"]["road"] = bad
            with self.assertRaisesRegex(ValueError, "two-bit"):
                tables(STORY, rules=shuffled)

    def test_plans(self):
        for case in read(ROOT / "tests/plans.json"):
            with self.subTest(case["name"]):
                if case["valid"]:
                    check_layout(case["rows"], ["HOT_PANINI"], RULES)
                else:
                    with self.assertRaises(ValueError):
                        check_layout(case["rows"], ["HOT_PANINI"], RULES)
        for start, goal, floor in [((9,0),(0,0),["#########@"]+["##########"]*6),
                                   ((0,0),(-1,0),["@########."]), ((0,0),(0,-1),["@"])]:
            with self.assertRaisesRegex(ValueError, "Unreachable"):
                route(start, goal, floor)

    def test_capacity_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "campaign.o").write_text("A _CODE_255 size 41F7 flags 0 addr 0")
            with redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "503 bytes"):
                report_banks(Path(tmp), "fr")


class Project(unittest.TestCase):
    def test_scene_contracts(self):
        header = (ENGINE / "include/campaign.h").read_text(encoding="utf-8")
        def enum(key):
            entries = re.search(r"enum " + key + r" \{([^}]+)\}", header)[1]
            return [entry.strip() for entry in entries.split(",")]

        scenes = {p.parent.name:read(p) for p in (ROOT / "project/scenes").glob("*/scene.gbsres")}
        scripts = {p.stem:read(p) for p in (ROOT / "project/scripts").glob("*.gbsres")}
        self.assertEqual(enum("restaurant_id"), ["PHARE","HALLES","FAST_FOOD","FOOD_TRUCK","CUSTOM_KITCHEN"])
        self.assertEqual(enum("service_state"), ["SERVICE_RUNNING","SERVICE_WON","SERVICE_EXPIRED","SERVICE_ABANDONED"])
        def destination(events, code):
            for event in events:
                if event["command"] == "EVENT_SWITCH_SCENE":
                    return event["args"]["sceneId"]
                if event["command"] == "EVENT_IF":
                    cond = event["args"]["condition"]
                    self.assertEqual(cond["type"], "eq")
                    branch = "true" if code == cond["valueB"]["value"] else "false"
                    result = destination(event["children"][branch], code)
                    if result:
                        return result

        for i, scene in enumerate(("cuisine","cuisine","fast_food","food_truck","atelier")):
            self.assertEqual(destination(scripts["entrer_en_cuisine"]["script"], i), scenes[scene]["id"])
            self.assertEqual(scenes[scene]["script"][0]["args"]["customEventId"], scripts["service"]["id"])
        service = scripts["service"]["script"]
        self.assertIn("VM_IF_CONST .EQ, VAR_NAVIGATION, 0", service[-2]["args"]["script"])
        switch = service[-1]
        cases = {switch["args"][f"value{i}"]["value"]:switch["children"][f"true{i}"] for i in range(2)}
        for i, name in enumerate(("victoire", "depart", "menu"), 1):
            self.assertEqual(destination(cases.get(i, switch["children"]["false"]), i), scenes[name]["id"])
        for scene in ("victoire", "depart"):
            self.assertEqual(scenes[scene]["script"][0]["args"]["customEventId"], scripts["bilan"]["id"])
        result = scripts["bilan"]["script"][-1]
        self.assertEqual(result["args"]["condition"]["valueB"]["value"], 1)
        self.assertEqual(result["children"]["true"][0]["args"]["customEventId"], scripts["entrer_en_cuisine"]["id"])
        self.assertEqual(destination(result["children"]["false"], 0), scenes["menu"]["id"])
        self.assertEqual(read(ROOT / "project/settings.gbsres")["defaultFontId"],
                         read(ROOT / "assets/fonts/gbs-var.png.gbsres")["id"])

    def test_regeneration(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "copy"
            copy_sources(project, EDITOR / "story.json")
            self.assertFalse(list(project.rglob("*.mp3")))
            subprocess.run([sys.executable, project / ".tools/draw_art.py"], check=True)
            for folder in ("project","assets","plugins","story-editor"):
                for file in (project / folder).rglob("*"):
                    if not file.is_file():
                        continue
                    target = ROOT / file.relative_to(project)
                    if file.suffix in (".h", ".gbsres", ".json"):
                        self.assertEqual(file.read_text(encoding="utf-8"), target.read_text(encoding="utf-8"), target)
                    else:
                        self.assertTrue(file.read_bytes() == target.read_bytes(), str(target))

    def test_shelf_edit(self):
        from fixture_art import original_drawings, pixel_rows
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "copy"
            copy_sources(project, EDITOR / "story.json")
            header = Path("plugins/phare/engine/include/worktop_tiles.h")
            def offsets(path):
                data = re.search(r"idle_frame\[\] = \{([^}]+)\}", path.read_text())[1]
                return data.split(",")[8:10]

            i, j = offsets(project / header)
            if read(EDITOR / "fixture-overrides.json") == {}:
                self.assertEqual(i, j)
            full = next(frame[3] for frame in original_drawings() if frame[:2] == ("J", 0))
            rows = pixel_rows(full)
            rows[0] = str((int(rows[0][0])+1)%4) + rows[0][1:]
            (project / "story-editor/fixture-overrides.json").write_text(json.dumps({"J.0.full":rows}))
            subprocess.run([sys.executable, project / ".tools/draw_art.py", "--graphics-only", "--rom-only"], check=True)
            i, j = offsets(project / header)
            self.assertNotEqual(i, j)
            self.assertFalse((project / "story-editor/worktops.png").exists())
            self.assertFalse((project / "story-editor/kitchen-asset-board.png").exists())


if __name__ == "__main__":
    unittest.main()
