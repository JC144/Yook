"""Fast checks of gameplay IDs, generated files, campaign fingerprints and GBVM routing."""
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch
from copy import deepcopy
from io import StringIO
from pathlib import Path
import hashlib
import re
import json
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
import build_roms
import check
import check_link
import rom_install
from build_roms import ROOT, check_map, copy_sources, report_banks
from localization import MENU_ALPHABET, load_catalog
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
                orders = case.get("orders", ["HOT_PANINI"])
                if case["valid"]:
                    check_layout(case["rows"], orders, RULES)
                else:
                    with self.assertRaises(ValueError):
                        check_layout(case["rows"], orders, RULES)
        for start, goal, floor in [((9,0),(0,0),["#########@"]+["##########"]*6),
                                   ((0,0),(-1,0),["@########."]), ((0,0),(0,-1),["@"])]:
            with self.assertRaisesRegex(ValueError, "Unreachable"):
                route(start, goal, floor)

    def test_capacity_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "campaign.o").write_text("A _CODE_255 size 41F7 flags 0 addr 0")
            with redirect_stdout(StringIO()), self.assertRaisesRegex(ValueError, "503 bytes"):
                report_banks(Path(tmp), "fr")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "missing campaign.o"):
            report_banks(Path(tmp), "fr")

    def test_map_limits(self):
        labels = """.STACK df00
s__HEAP de09
s__GSFINAL 3e64
l__GSFINAL 0001
_title_init 4567
_save_signature 0240
_service_state c000
_coop_role c001
_coop_incoming c002
_coop_outgoing c042
_coop_published c060
_coop_head c061
_coop_tail c062"""
        symbols = "\n".join(f"00:{addr} {name}" for name, addr in (line.split() for line in labels.splitlines()))
        sections = ["_CODE 0200 0fc9", "_HOME 11c9 2c59", "_GSFINAL 3e64 01",
                    "_DATA c0a0 1d68", "_INITIALIZED de08 01", "_HRAM ff80 1a", "_CODE_1 014000 4000"]
        mapping = "\n".join(item+" = 1. bytes (REL,CON)" for item in sections)
        check_map(mapping, symbols, 32768)
        for area, bad in [("2c59","3000"), ("4000 4000","4000 4001"), ("1d68","1d80"), ("ff80","fff0")]:
            with self.assertRaises(ValueError):
                check_map(mapping.replace(area, bad), symbols, 32768)
        for bad in (symbols.replace("de09","def0"), symbols.replace("_title_init","_missing")):
            with self.assertRaises(ValueError):
                check_map(mapping, bad, 32768)

    def test_glyph_limits(self):
        header = (ENGINE / "include/menu_card.h").read_text()
        self.assertIn(f"#define MENU_GLYPHS {len(MENU_ALPHABET)}", header)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            entries = read(ROOT / "textes.json")
            steps = entries["recipe.waffle.steps"]
            steps["fr"] = steps["fr"].replace("Cuire au gaufrier", "Cuire au gaufrier!")
            path.write_text(json.dumps(entries))
            load_catalog(path)
            steps["fr"] = "ABCDEFGHIJKLMNOPQR\nSTUVWXYZabcdefghij\nklmnopqrstuvwxyz"
            path.write_text(json.dumps(entries))
            with self.assertRaisesRegex(ValueError, "52 recipe glyphs"):
                load_catalog(path)

    def test_composer(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "score.uge"
            cmd = [sys.executable, ROOT / ".tools/compose_yook.py", output]
            subprocess.run(cmd, check=True)
            # The original composition is reproducible even after editing the live score in GB Studio.
            expected = "39bfaabd74256290bdc2e5037e78e15ba183e5604adbd8d5693722485211d62f"
            self.assertEqual(check.digest(output), expected)
            refused = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(b"FileExistsError", refused.stderr)
            self.assertEqual(check.digest(output), expected)


def revision_digest(revision):
    return hashlib.sha256(revision.encode()).hexdigest()


def write_cartridge(folder, lang, revision, *, source=None):
    rom = folder / f"Yook-{lang}.gbc"
    rom.write_bytes(f"{lang}-{revision}".encode())
    info = {"sha256": check.digest(rom), "source_sha256": source or revision_digest(revision)}
    rom.with_suffix(".checks.json").write_text(json.dumps(info))
    return rom


def locked(target, *, after_replace=False):
    replace = Path.replace

    def fail(source, dest):
        nonlocal after_replace
        if dest == target:
            if after_replace:
                # The rename completed, but the file is now locked for rollback.
                after_replace = False
                replace(source, dest)
            raise PermissionError(f"Locked {target}")
        return replace(source, dest)

    return patch.object(Path, "replace", fail)


class Project(unittest.TestCase):
    def test_runner(self):
        optimized = subprocess.run([sys.executable, "-O", ROOT / ".tools/check.py"], capture_output=True)
        self.assertNotEqual(optimized.returncode, 0)
        self.assertIn(b"require assertions", optimized.stderr)
        report = StringIO()
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(report):
            suite = check.Checks()
            suite.cartridges(Path(tmp), True, ready=False)
            with self.assertRaises(SystemExit):
                suite.finish()
        self.assertIn("12 skipped", report.getvalue())
        for case in ("--virtual", "--loss", "--mismatch duration", "--mismatch order"):
            self.assertRegex(report.getvalue(), rf"SKIPPED .tools/check_link.py .*{case} ")

    def test_reused_roms(self):
        def run(*options, error=None):
            args = ["check.py", "roms", "--rom-dir", str(folder), *options]
            report = StringIO()
            with patch.object(sys, "argv", args), patch.object(subprocess, "run") as child, \
                    redirect_stdout(report), redirect_stderr(report):
                if error:
                    with self.assertRaises(SystemExit) as stopped:
                        check.main()
                    self.assertEqual(stopped.exception.code, 2)
                    child.assert_not_called()
                    self.assertIn(error, report.getvalue())
                else:
                    check.main()
                    self.assertIn("--virtual", child.call_args.args[0])
                return report.getvalue()

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            snapshot = folder / "snapshot"
            copy_sources(snapshot, EDITOR / "story.json")
            current = build_roms.source_digest(snapshot)
            for lang in ("fr", "en"):
                write_cartridge(folder, lang, "A", source=current)
            self.assertIn(f"match current sources ({current})", run())

            old = revision_digest("B")
            select = ("--historical-source", old)
            en = write_cartridge(folder, "en", "B")
            run(error="different sources")
            run(*select, error="different sources")
            write_cartridge(folder, "fr", "B")
            report = run(error="Stale FR/EN ROMs")
            self.assertIn(current, report)
            self.assertIn(f"--historical-source {old}", report)
            run("--historical-source", current, error="does not match")
            self.assertIn("Testing historical", run(*select))

            # Even the second cartridge must be checked before starting the first.
            sidecar = en.with_suffix(".checks.json")
            sidecar.write_bytes((folder / "Yook-fr.checks.json").read_bytes())
            run(*select, error="Yook-en.gbc changed")
            sidecar.write_text("{}")
            run(*select, error="source_sha256")
            sidecar.write_text("{")
            run(error="Yook-en.checks.json")
            sidecar.unlink()
            run(error="Yook-en.checks.json")

    def test_link_diagnostics(self):
        games = {"host": Mock(), "guest": Mock()}
        games["host"].poll.return_value = None
        games["guest"].poll.return_value = 0
        last = {}
        source = Mock()
        # A split serial message followed by a clock message.
        source.recv.side_effect = [bytes([104, 0x59]), bytes(6) + bytes([106]) + bytes(7), b""]
        with patch.object(check_link.time, "monotonic", return_value=15):
            check_link.relay(source, Mock(), False, last, "host")
        report = StringIO()
        with patch.object(check_link.time, "monotonic", return_value=90), redirect_stdout(report):
            with self.assertRaises(TimeoutError):
                check_link.wait_for_games(games, 90)
            check_link.report_link("duration mismatch", 10, games, last)
        self.assertIn("duration mismatch elapsed=80.000s", report.getvalue())
        self.assertIn("host running, last transfer sent: #1 at 5.000s (75.000s ago) 68 59", report.getvalue())
        self.assertIn("guest exit=0, last transfer sent: none", report.getvalue())
        games["guest"].poll.return_value = 7
        with self.assertRaisesRegex(RuntimeError, "guest exited with status 7"):
            check_link.wait_for_games(games, 0)

    def test_link_startup_timeout(self):
        report = StringIO()
        host, guest = Mock(), Mock()
        host.poll.return_value = None
        guest.poll.return_value = 3
        host.kill.side_effect = lambda: self.assertIn("host running", report.getvalue())
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(report), \
                patch.object(subprocess, "Popen", side_effect=[host, guest]), \
                patch.object(check_link.socket, "socket") as create:
            create.return_value.__enter__.return_value.accept.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                check_link.linked_game(Path("fr.gbc"), Path(tmp), faults=True)
        self.assertIn("loss + stale packet", report.getvalue())
        self.assertIn("guest exit=3, last transfer sent: none", report.getvalue())
        host.kill.assert_called_once()
        guest.kill.assert_not_called()
        for game in (host, guest):
            game.wait.assert_called_once()

    def test_link_release_gate(self):
        # A timed-out child exits nonzero. A missing guest only produces skips.
        for missing_guest in (False, True):
            def run(command, **kwargs):
                if "--output" in command:
                    write_cartridge(Path(command[-1]), "fr", "A")
                    if not missing_guest:
                        write_cartridge(Path(command[-1]), "en", "A")
                if "--loss" in command:
                    raise subprocess.CalledProcessError(1, command)

            report = StringIO()
            with self.subTest(missing_guest=missing_guest), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(check, "ROOT", Path(tmp)), patch.object(check, "publish") as publish, \
                    patch.object(sys, "argv", ["check.py", "release"]), \
                    patch.object(subprocess, "check_output", return_value="revision"), \
                    patch.object(subprocess, "run", run), redirect_stdout(report), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as stopped:
                    check.main()
                self.assertEqual(stopped.exception.code, 1)
                publish.assert_not_called()
                summary = report.getvalue()
                if missing_guest:
                    self.assertIn("0 failed, 6 skipped", summary)
                else:
                    self.assertIn("1 failed, 0 skipped", summary)
                    self.assertRegex(summary, r"FAILED .tools/check_link.py .*--loss")
                for change in ("duration", "order"):
                    self.assertRegex(summary, rf"PASSED .tools/check_link.py .*--mismatch {change}")

    def assert_pair(self, output, revision):
        self.assertFalse((output / rom_install.PENDING).exists())
        hashes = {}
        for lang in ("fr", "en"):
            rom = output / f"Yook-{lang}.gbc"
            self.assertEqual(rom.read_bytes(), f"{lang}-{revision}".encode())
            hashes[rom.name] = check.digest(rom)
            self.assertEqual(read(rom.with_suffix(".checks.json")),
                             {"sha256": hashes[rom.name], "source_sha256": revision_digest(revision)})
        return hashes

    def test_release(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(check, "ROOT", Path(tmp)), redirect_stdout(StringIO()):
            folder, output = Path(tmp) / "candidate", Path(tmp) / "build/rom"
            folder.mkdir()
            output.mkdir(parents=True)
            fixture = Path(tmp) / "tests/saves/Yook.sav"
            fixture.parent.mkdir(parents=True)
            fixture.write_bytes(b"complete")
            test = output.parent / "test-verifie/Yook-test.gbc"
            saves = {output / "Yook-fr.sav": b"French progress", output / "Yook-en.sav": b"English progress"}
            for save, data in saves.items():
                save.write_bytes(data)
            for lang in ("fr", "en"):
                rom = write_cartridge(folder, lang, "A")
            rom.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed"):
                check.publish(folder, "A", True)
            write_cartridge(folder, "en", "B")
            with self.assertRaisesRegex(ValueError, "different sources"):
                check.publish(folder, "A", True)
            self.assertEqual(set(output.iterdir()), set(saves))
            write_cartridge(folder, "en", "A")
            check.publish(folder, "A", True)
            self.assertEqual(test.with_suffix(".sav").read_bytes(), b"complete")
            test.with_suffix(".sav").write_bytes(b"progress")
            saves[test.with_suffix(".sav")] = b"progress"

            def verify(revision):
                hashes = self.assert_pair(output, revision)
                self.assertEqual(read(output / "release.json"), dict(
                    commit=revision, working_tree_changes=revision == "A",
                    source_sha256=revision_digest(revision), sha256=hashes))
                for suffix in (".gbc", ".checks.json"):
                    self.assertEqual(test.with_suffix(suffix).read_bytes(),
                                     (output / ("Yook-fr" + suffix)).read_bytes())
                for save, data in saves.items():
                    self.assertEqual(save.read_bytes(), data)
                    backup = output.parent / "save-backups" / check.digest(save) / save.name
                    self.assertEqual(backup.read_bytes(), data)

            for lang in ("fr", "en"):
                write_cartridge(folder, lang, "B")
            targets = [output / name for name in rom_install.PAIR]
            targets.extend([test, test.with_suffix(".checks.json"), output / "release.json"])
            for target in targets:
                with self.subTest(target.name), locked(target):
                    with self.assertRaisesRegex(PermissionError, "Locked"):
                        check.publish(folder, "B", False)
                    verify("A")

            # Exit without unwinding Python's exception handlers or temporary
            # directories. Both the release and the test pair have changed.
            crash = """
import os, sys
from pathlib import Path
sys.path.insert(0, ".tools")
import check
check.ROOT = Path(sys.argv[1])
replace = Path.replace
def interrupt(source, dest):
    if dest.name == "release.json":
        os._exit(42)
    return replace(source, dest)
Path.replace = interrupt
check.publish(check.ROOT / "candidate", "B", False)
"""
            result = subprocess.run([sys.executable, "-c", crash, tmp], cwd=ROOT)
            self.assertEqual(result.returncode, 42)
            self.assertEqual(read(output / "release.json")["commit"], "A")
            self.assertEqual(test.read_bytes(), b"fr-B")
            self.assertEqual((output / "Yook-en.gbc").read_bytes(), b"en-B")
            with locked(output / "Yook-en.gbc"), self.assertRaises(PermissionError):
                rom_install.recover(output)
            self.assertTrue((output / rom_install.PENDING).is_dir())
            subprocess.run([sys.executable, ROOT / ".tools/rom_install.py", output], check=True)
            rom_install.recover(output)
            verify("A")
            check.publish(folder, "B", False)
            verify("B")

    def test_candidate(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            output = Path(tmp) / "candidate"
            args = ["build_roms.py", "--output", str(output)]

            def build(revision):
                def compile_rom(lang, work, command):
                    return write_cartridge(work, lang, revision)

                with patch.object(sys, "argv", args), patch.object(build_roms, "compiler"), \
                        patch.object(build_roms, "copy_sources", lambda folder, story: folder.mkdir()), \
                        patch.object(build_roms, "build", compile_rom):
                    build_roms.main()

            with locked(output / "Yook-en.gbc"), self.assertRaises(PermissionError):
                build("A")
            self.assertEqual(list(output.iterdir()), [])
            build("A")
            save = output / "Yook-en.sav"
            save.write_bytes(b"keep")
            for name in rom_install.PAIR:
                with self.subTest(name), locked(output / name):
                    with self.assertRaisesRegex(PermissionError, "Locked"):
                        build("B")
                    self.assert_pair(output, "A")
                    self.assertEqual(save.read_bytes(), b"keep")

            with locked(output / "Yook-en.gbc", after_replace=True), self.assertRaises(PermissionError):
                build("B")
            self.assertEqual((output / "Yook-en.gbc").read_bytes(), b"en-B")
            refused = subprocess.run([sys.executable, ROOT / ".tools/check.py", "roms", "--rom-dir", output],
                                     capture_output=True)
            self.assertEqual(refused.returncode, 2)
            self.assertIn(b"rom_install.py", refused.stderr)
            # The next invocation must recover even if the compiler cannot start.
            with patch.object(sys, "argv", args), patch.object(build_roms, "compiler", side_effect=OSError), \
                    self.assertRaises(OSError):
                build_roms.main()
            self.assert_pair(output, "A")

            pair = Path(tmp) / "playtest"
            args.extend(["--test-pair", str(pair)])
            build("B")
            self.assert_pair(output, "B")
            self.assertEqual(save.read_bytes(), b"keep")
            self.assertEqual((pair / "Yook-test.gbc").read_bytes(), b"fr-B")
            self.assertEqual(read(pair / "Yook-test.checks.json"), read(output / "Yook-fr.checks.json"))
            self.assertEqual((pair / "Yook-test.sav").read_bytes(), (ROOT / "tests/saves/Yook.sav").read_bytes())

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
