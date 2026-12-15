"""Build the French and English cartridges from the same GB Studio project."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from localization import LANGUAGES, ROOT, load_catalog


def compiler(cli):
    if cli:
        path = shutil.which(cli) or str(Path(cli).resolve())
    else:
        kit = ROOT / ".tools/gb-studio-cli"
        candidates = [kit / folder / "cli/gb-studio-cli.js" for folder in (".webpack", "out")]
        path = next((str(p) for p in candidates if p.is_file()), shutil.which("gb-studio-cli"))
    if not path or not Path(path).is_file():
        raise SystemExit("Install GB Studio CLI 4.3.2 or pass --cli PATH (see README.md).")
    return ["node", path] if Path(path).suffix in (".js", ".cjs") else [path]


def copy_sources(project, story):
    project.mkdir()
    for name in ("Yook.gbsproj", "textes.json"):
        shutil.copy2(ROOT / name, project)
    for name in ("assets", "plugins", "project"):
        shutil.copytree(ROOT / name, project / name, ignore=shutil.ignore_patterns("*.mp3"))
    editor = project / "story-editor"
    editor.mkdir()
    shutil.copy2(ROOT / "story-editor/kitchens.json", editor)
    shutil.copy2(ROOT / "story-editor/fixture-overrides.json", editor)
    shutil.copy2(story, editor / "story.json")
    scripts = project / ".tools"
    scripts.mkdir()
    for script in (ROOT / ".tools").glob("*.py"):
        shutil.copy2(script, scripts)


def report_banks(temp, lang):
    for name in ("campaign", "story_kitchens", "terrain_tiles", "worktop_tiles", "full_worktop_tiles"):
        obj = next(temp.rglob(name + ".o"), None)
        if not obj:
            continue
        match = re.search(rb"^A _CODE_\d+ size ([0-9A-Fa-f]+)", obj.read_bytes(), re.M)
        if match:
            size = int(match[1], 16)
            print(f"{lang}: {obj.name} {size}/16384 bytes", flush=True)
            if size > 16384:
                raise ValueError(f"{lang}: {obj.name} exceeds a ROM bank by {size - 16384} bytes")


def verify_checksum(data):
    stored = int.from_bytes(data[0x14e:0x150], "big")
    computed = (sum(data[:0x14e]) + sum(data[0x150:])) & 0xffff
    if stored != computed:
        raise ValueError(f"Bad cartridge checksum {stored:04x}, expected {computed:04x}")


def build(lang, work, command, *, previews=False):
    project = work / lang
    print(f"Generating {lang} graphics", flush=True)
    subprocess.run([sys.executable, project / ".tools/draw_art.py", "--lang", lang, "--graphics-only",
                    *([] if previews else ["--rom-only"])], check=True)

    # GB Studio uses fixed directory names under its system temp directory.
    temp = project / "tmp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    rom = work / f"Yook-{lang}.gbc"
    print(f"Compiling {rom.name}", flush=True)
    try:
        subprocess.run([*command, "make:rom", str(project / "Yook.gbsproj"), str(rom)],
                       cwd=project, env=env, check=True)
    finally:
        report_banks(temp, lang)
    if not rom.is_file() or rom.stat().st_size < 32768:
        raise RuntimeError(f"GB Studio did not produce {rom.name}")
    verify_checksum(rom.read_bytes())
    return rom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="GB Studio CLI executable or JS entry point")
    parser.add_argument("--story", type=Path, default=ROOT / "story-editor/story.json",
                        help="campaign JSON exported by the web editor")
    parser.add_argument("--output", type=Path, default=ROOT / "build/rom", help="ROM output directory")
    parser.add_argument("--test-pair", type=Path, metavar="NEW_DIR",
                        help="also create a French cartridge and complete save in a new directory")
    args = parser.parse_args()
    if args.test_pair and (args.story.resolve() != (ROOT / "story-editor/story.json").resolve()
                           or args.test_pair.exists()):
        parser.error("--test-pair needs the project campaign and a new directory")
    load_catalog()
    command = compiler(args.cli)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="yook-", dir=output.parent) as tmp:
        work = Path(tmp)
        # Snapshot the working tree once, before compiling either language.
        source = work / LANGUAGES[0]
        copy_sources(source, args.story)
        for lang in LANGUAGES[1:]:
            shutil.copytree(source, work / lang)
        roms = [build(lang, work, command) for lang in LANGUAGES]
        for rom in roms:
            dest = output / rom.name
            rom.replace(dest)
            print(dest)
    if args.test_pair:
        args.test_pair.mkdir(parents=True)
        shutil.copy2(output / "Yook-fr.gbc", args.test_pair / "Yook-test.gbc")
        shutil.copy2(ROOT / "tests/saves/Yook.sav", args.test_pair / "Yook-test.sav")


if __name__ == "__main__":
    main()
