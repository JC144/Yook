"""Run Yook checks from any directory. ROMs and saves used by tests stay isolated."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from localization import ROOT


def run(script, *args):
    print("Checking", script, *args, flush=True)
    subprocess.run([sys.executable, ROOT / script, *args], cwd=ROOT, check=True)


def cartridges(folder, bgb):
    fr, en = (folder / f"Yook-{lang}.gbc" for lang in ("fr", "en"))
    for rom in (fr, en):
        run(".tools/check_campaign.py", rom)
        run(".tools/check_service.py", rom, *(["--bgb"] if bgb and rom == fr else []))
        run(".tools/check_workshop.py", rom)
        run("tests/check_music.py", rom)
    if bgb:
        run(".tools/check_link.py", fr, "--guest-rom", en, "--loss", "--incompatible")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=["quick", "roms", "bgb", "all"], default="quick", nargs="?")
    parser.add_argument("--rom-dir", type=Path, help="reuse a pair of existing Yook-fr/en.gbc cartridges")
    args = parser.parse_args()
    run("tests/check_contracts.py")
    if args.suite == "quick":
        return
    if args.rom_dir:
        cartridges(args.rom_dir.resolve(), args.suite in ("bgb", "all"))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(".tools/build_roms.py", "--output", tmp)
            cartridges(Path(tmp), args.suite in ("bgb", "all"))
    if args.suite == "all":
        run("tests/check_story_editor.py")
        run("tests/check_fixture_editor.py", "--rom")
        run("tests/check_wall_links.py")
        run("tests/check_capacity.py")
        run("tests/check_clean_build.py")


if __name__ == "__main__":
    main()
