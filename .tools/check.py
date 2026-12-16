"""Run isolated Yook checks. Only the release suite updates build/rom."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import build_roms
import rom_install
from localization import ROOT, LANGUAGES

if not __debug__:
    raise SystemExit("Checks require assertions. Disable -O and PYTHONOPTIMIZE.")


class Checks:
    def __init__(self):
        self.failed = []
        self.skipped = []
        self.passed = []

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
        self.passed.append(label)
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
            self.bgb_link(fr, en, missing=missing)

    def bgb_link(self, host, guest, *, loss=True, missing=None):
        # A failed replay or guest build must not hide either of the other cases.
        missing = missing or {}
        args = ["--guest-rom", guest] if guest else []
        if loss:
            args.append("--loss")
        self.run(".tools/check_link.py", host, *args, skip=missing.get(host) or missing.get(guest))
        for change in ("duration", "order"):
            self.run(".tools/check_link.py", host, "--mismatch", change, skip=missing.get(host))

    def finish(self):
        print(f"{len(self.passed)} passed, {len(self.failed)} failed, {len(self.skipped)} skipped")
        for label in self.passed:
            print("PASSED", label)
        for label in self.failed:
            print("FAILED", label)
        for label in self.skipped:
            print("SKIPPED", label)
        if self.failed or self.skipped:
            raise SystemExit(1)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_rom_pair(folder, historical_source):
    _, _, source = rom_install.read_pair(folder)
    # Hash the same inputs as build(), before either language generates assets.
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "source"
        build_roms.copy_sources(snapshot, ROOT / "story-editor/story.json")
        current = build_roms.source_digest(snapshot)

    if historical_source is not None and historical_source != source:
        raise ValueError(f"--historical-source {historical_source} does not match FR/EN source {source}")
    if source == current:
        print(f"FR/EN ROMs match current sources ({current})", flush=True)
    elif historical_source is None:
        raise ValueError(f"Stale FR/EN ROMs (source {source}, current {current}). "
                         f"Rebuild with build_roms.py or select this historical pair explicitly "
                         f"with --historical-source {source}.")
    else:
        print(f"Testing historical FR/EN ROMs (source {source}, current {current})", flush=True)


def copy_once(source, target):
    # Expose only a complete save. Never overwrite a save that appeared
    # while we were copying it, even when seeding the test cartridge.
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        shutil.copy2(source, staged)
        try:
            if os.name == "nt":
                staged.rename(target)
            else:
                os.link(staged, target)
        except FileExistsError:
            pass


def publish(folder, revision, dirty):
    output = ROOT / "build/rom"
    rom_install.recover(output)
    files, hashes, source = rom_install.read_pair(folder)
    test = output.parent / "test-verifie"
    for save in [*output.glob("Yook-*.sav"), *test.glob("Yook-test.sav")]:
        original = digest(save)
        backup = output.parent / "save-backups" / original / save.name
        copy_once(save, backup)
        if digest(backup) != original or digest(save) != original:
            raise ValueError(f"Save changed during backup: {save}")
    copy_once(ROOT / "tests/saves/Yook.sav", test / "Yook-test.sav")
    report = dict(commit=revision, working_tree_changes=dirty, source_sha256=source, sha256=hashes)
    files.update(rom_install.test_files(files))
    files["release.json"] = (json.dumps(report, indent=2) + "\n").encode()
    rom_install.install(output, files)
    print("Published", output, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["quick", "roms", "bgb", "all", "release"], default="quick", nargs="?")
    parser.add_argument("--rom-dir", type=Path, help="reuse a pair of existing cartridges and their .checks.json files")
    parser.add_argument("--historical-source", metavar="SHA256",
                        help="select an older --rom-dir pair by its shared source_sha256")
    args = parser.parse_args()
    release = args.suite == "release"
    if release and args.rom_dir:
        parser.error("release always builds a fresh pair")
    if args.historical_source is not None and not args.rom_dir:
        parser.error("--historical-source requires --rom-dir")
    if release:
        rom_install.recover(ROOT / "build/rom")
    if args.rom_dir:
        if (args.rom_dir / rom_install.PENDING).exists():
            parser.error(f"Interrupted update. Run python .tools/rom_install.py \"{args.rom_dir}\" first.")
        try:
            check_rom_pair(args.rom_dir, args.historical_source)
        except (OSError, ValueError) as error:
            parser.error(f"--rom-dir {args.rom_dir}: {error}")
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
