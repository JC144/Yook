"""Run isolated Yook checks. Only the release suite updates build/rom."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from localization import ROOT, LANGUAGES

if not __debug__:
    raise SystemExit("Checks require assertions. Disable -O and PYTHONOPTIMIZE.")


class Checks:
    def __init__(self):
        self.failed = []
        self.skipped = []
        self.passed = 0

    def run(self, script, *args, skip=None):
        label = " ".join([script, *map(str, args)])
        if skip:
            self.skipped.append(f"{label} ({skip})")
            return False
        print("Checking", label, flush=True)
        try:
            subprocess.run([sys.executable, ROOT / script, *args], cwd=ROOT, check=True)
        except (OSError, subprocess.CalledProcessError) as error:
            print(error, file=sys.stderr)
            self.failed.append(label)
            return False
        self.passed += 1
        return True

    def cartridges(self, folder, bgb, ready):
        fr, en = (folder / f"Yook-{lang}.gbc" for lang in LANGUAGES)
        missing = {}
        for rom in (fr, en):
            if not ready:
                missing[rom] = "build failed"
            elif not rom.is_file() or not rom.with_suffix(".checks.json").is_file():
                missing[rom] = "missing ROM or matching .checks.json, rebuild with build_roms.py"
            for script in (".tools/check_campaign.py", ".tools/check_service.py",
                           ".tools/check_workshop.py", "tests/check_music.py"):
                extra = ["--bgb"] if bgb and rom == fr and script.endswith("service.py") else []
                self.run(script, rom, *extra, skip=missing.get(rom))
        reason = next(iter(missing.values()), None)
        self.run(".tools/check_link.py", fr, "--guest-rom", en, "--virtual", skip=reason)
        if bgb:
            self.run(".tools/check_link.py", fr, "--guest-rom", en, "--loss", "--incompatible", skip=reason)

    def finish(self):
        print(f"{self.passed} passed, {len(self.failed)} failed, {len(self.skipped)} skipped")
        for label in self.failed:
            print("FAILED", label)
        for label in self.skipped:
            print("SKIPPED", label)
        if self.failed or self.skipped:
            raise SystemExit(1)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install_test_pair(output):
    # Keep the optional full campaign battery separate from normal play.
    # Subsequent releases only refresh the cartridge, never player progress.
    test = output.parent / "test-verifie"
    test.mkdir(exist_ok=True)
    save = test / "Yook-test.sav"
    if not save.exists():
        battery = (ROOT / "tests/saves/Yook.sav").read_bytes()
        with save.open("xb") as file:
            file.write(battery)
    for suffix in (".gbc", ".checks.json"):
        shutil.copy2(output / ("Yook-fr" + suffix), test / ("Yook-test" + suffix))
    if digest(test / "Yook-test.gbc") != digest(output / "Yook-fr.gbc"):
        raise ValueError("Test cartridge differs from the verified French ROM")


def publish(folder, revision, dirty):
    # The candidate is already on the destination volume. Validate both
    # before replacing anything and limit publication to these named files.
    output = ROOT / "build/rom"
    output.mkdir(parents=True, exist_ok=True)
    hashes, sources = {}, set()
    files = []
    for lang in LANGUAGES:
        rom = folder / f"Yook-{lang}.gbc"
        meta = rom.with_suffix(".checks.json")
        hashes[rom.name] = digest(rom)
        info = json.loads(meta.read_text())
        sources.add(info["source_sha256"])
        if hashes[rom.name] != info["sha256"]:
            raise ValueError(f"{rom} changed during checks")
        files.extend([rom, meta])
    if len(sources) != 1:
        raise ValueError("Cartridges built from different sources")
    for save in [*output.glob("Yook-*.sav"), *(output.parent / "test-verifie").glob("Yook-test.sav")]:
        backup = output.parent / "save-backups" / digest(save) / save.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(save, backup)
        if digest(backup) != digest(save):
            raise ValueError(f"Save changed during backup: {save}")
    report = dict(commit=revision, working_tree_changes=dirty, source_sha256=sources.pop(), sha256=hashes)
    manifest = folder / "release.json"
    manifest.write_text(json.dumps(report, indent=2) + "\n")
    for path in [*files, manifest]:
        path.replace(output / path.name)
    install_test_pair(output)
    print("Published", output, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["quick", "roms", "bgb", "all", "release"], default="quick", nargs="?")
    parser.add_argument("--rom-dir", type=Path, help="reuse a pair of existing cartridges and their .checks.json files")
    args = parser.parse_args()
    release = args.suite == "release"
    if release and args.rom_dir:
        parser.error("release always builds a fresh pair")
    checks = Checks()
    checks.run("tests/check_contracts.py")
    if args.suite == "quick":
        return checks.finish()
    if release:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
        (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build" if release else None) as tmp:
        folder = args.rom_dir.resolve() if args.rom_dir else Path(tmp)
        ready = bool(args.rom_dir) or checks.run(".tools/build_roms.py", "--output", folder)
        checks.cartridges(folder, args.suite != "roms", ready)
        if args.suite in ("all", "release"):
            checks.run("tests/check_story_editor.py")
            checks.run("tests/check_fixture_editor.py", "--rom")
            checks.run("tests/check_wall_links.py")
            checks.run("tests/check_capacity.py")
            checks.run("tests/check_clean_build.py")
        checks.finish()
        if release:
            publish(folder, revision, dirty)


if __name__ == "__main__":
    main()
