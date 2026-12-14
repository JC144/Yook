"""Build the French and English cartridges from the same GB Studio project."""
import argparse
import os
from pathlib import Path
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
        shutil.copytree(ROOT / name, project / name)
    editor = project / "story-editor"
    editor.mkdir()
    shutil.copy2(ROOT / "story-editor/kitchens.json", editor)
    shutil.copy2(ROOT / "story-editor/fixture-overrides.json", editor)
    shutil.copy2(story, editor / "story.json")
    scripts = project / ".tools"
    scripts.mkdir()
    for name in ("localization.py", "draw_art.py", "menu_art.py", "restaurant_art.py", "story_campaign.py",
                 "wall_art.py", "full_worktops.py", "kitchen_asset_board.py", "fixture_art.py"):
        shutil.copy2(ROOT / ".tools" / name, scripts)


def build(lang, work, command):
    project = work / lang
    subprocess.run([sys.executable, project / ".tools/draw_art.py", "--lang", lang, "--graphics-only"],
                   check=True)

    # GB Studio uses fixed directory names under its system temp directory.
    temp = project / "tmp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    rom = work / f"Yook-{lang}.gbc"
    print(f"Compiling {rom.name}", flush=True)
    subprocess.run([*command, "make:rom", str(project / "Yook.gbsproj"), str(rom)],
                   cwd=project, env=env, check=True)
    if not rom.is_file() or rom.stat().st_size < 32768:
        raise RuntimeError(f"GB Studio did not produce {rom.name}")
    return rom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="GB Studio CLI executable or JS entry point")
    parser.add_argument("--story", type=Path, default=ROOT / "story-editor/story.json",
                        help="campaign JSON exported by the web editor")
    args = parser.parse_args()
    load_catalog()
    command = compiler(args.cli)
    output = ROOT / "build/rom"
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


if __name__ == "__main__":
    main()
