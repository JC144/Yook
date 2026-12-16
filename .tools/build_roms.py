"""Build the French and English cartridges from the same GB Studio project."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import rom_install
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
            raise ValueError(f"{lang}: missing {name}.o")
        match = re.search(rb"^A _CODE_\d+ size ([0-9A-Fa-f]+)", obj.read_bytes(), re.M)
        if not match:
            raise ValueError(f"{lang}: missing code section in {obj.name}")
        size = int(match[1], 16)
        print(f"{lang}: {obj.name} {size}/16384 bytes", flush=True)
        if size > 16384:
            raise ValueError(f"{lang}: {obj.name} exceeds a ROM bank by {size - 16384} bytes")


def check_map(mapping, symbols, rom_size):
    labels = {name: (int(bank, 16), int(addr, 16)) for bank, addr, name in
              re.findall(r"^([\da-fA-F]+):([\da-fA-F]+) (\S+)", symbols, re.M)}
    required = (".STACK", "s__HEAP", "s__GSFINAL", "l__GSFINAL", "_save_signature",
                "_title_init", "_service_state", "_coop_role", "_coop_incoming",
                "_coop_outgoing", "_coop_published", "_coop_head", "_coop_tail")
    for name in required:
        if name not in labels:
            raise ValueError(f"Missing linker symbol {name}")
    heap, stack = labels["s__HEAP"][1], labels[".STACK"][1]
    if not 0xc000 <= heap <= stack - 240 or stack > 0xe000:
        raise ValueError(f"Static WRAM/stack gap {stack-heap} bytes (minimum 240)")
    # ASlink repeats section headers across pages. Addresses of banked
    # sections encode the bank in the high word. ABS sizes are relative.
    sections = {}
    for line in mapping.splitlines():
        if " bytes (" not in line or ".ABS." in line:
            continue
        match = re.match(r"^(\S+)\s+([0-9A-Fa-f]+)\s+([0-9A-Fa-f]+)\s+=", line)
        if not match:
            raise ValueError(f"Unrecognized map section: {line}")
        name, start, size = match[1], int(match[2], 16), int(match[3], 16)
        if sections.setdefault(name, (start, size)) != (start, size):
            raise ValueError(f"Conflicting map entries for {name}")
    fixed_end = 0
    ranges = []
    for name, (start, size) in sections.items():
        if not size:
            continue
        bank, addr = divmod(start, 0x10000)
        end = addr + size
        if name.startswith(("_HEADER", "_CRASH_")):
            if end > 0x4000:
                raise ValueError(f"Oversize absolute section {name}")
            continue
        if name.startswith("_CODE_"):
            fits = 0 < bank < rom_size // 16384 and name == f"_CODE_{bank}" and 0x4000 <= addr < end <= 0x8000
        elif name in ("_DATA", "_INITIALIZED", "_BSS", "_HEAP"):
            fits = not bank and 0xc000 <= addr < end <= heap
        elif name == "_HRAM":
            fits = not bank and 0xff80 <= addr < end <= 0xffff
        elif name in ("_CODE", "_HOME", "_INITIALIZER", "_GSINIT", "_GSFINAL"):
            fits = not bank and end <= 0x4000
            fixed_end = max(fixed_end, end)
        else:
            raise ValueError(f"Unknown linker section {name}")
        if not fits:
            raise ValueError(f"{name} outside its bank at {start:#x} + {size}")
        ranges.append((start, start + size, name))
    ranges.sort()
    for previous, current in zip(ranges, ranges[1:]):
        if previous[1] > current[0]:
            raise ValueError(f"Overlapping sections {previous[2]} and {current[2]}")
    for name in ("_CODE", "_HOME", "_GSFINAL", "_DATA", "_INITIALIZED", "_HRAM", "_CODE_1"):
        if not sections.get(name, (0, 0))[1]:
            raise ValueError(f"Missing map section {name}")
    if sections["_GSFINAL"] != (labels["s__GSFINAL"][1], labels["l__GSFINAL"][1]):
        raise ValueError("Inconsistent fixed bank symbols")
    print(f"Fixed bank free: {0x4000-fixed_end} B, WRAM stack gap: {stack-heap} B, "
          f"banked code: {sum(n for k, (_, n) in sections.items() if k.startswith('_CODE_'))} B")
    return {name: labels[name] for name in required}


def verify_checksum(data):
    stored = int.from_bytes(data[0x14e:0x150], "big")
    computed = (sum(data[:0x14e]) + sum(data[0x150:])) & 0xffff
    if stored != computed:
        raise ValueError(f"Bad cartridge checksum {stored:04x}, expected {computed:04x}")


def source_digest(project):
    digest = hashlib.sha256()
    for path in sorted(p for p in project.rglob("*") if p.is_file()):
        digest.update(path.relative_to(project).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def build(lang, work, command, *, previews=False):
    project = work / lang
    inputs = source_digest(project)
    print(f"Generating {lang} graphics", flush=True)
    subprocess.run([sys.executable, project / ".tools/draw_art.py", "--lang", lang, "--graphics-only",
                    *([] if previews else ["--rom-only"])], check=True)

    # GB Studio uses fixed directory names under its system temp directory.
    temp = project / "tmp"
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
    rom = work / f"Yook-{lang}.gbc"
    print(f"Compiling {rom.name}", flush=True)
    subprocess.run([*command, "make:rom", str(project / "Yook.gbsproj"), str(rom)],
                   cwd=project, env=env, check=True)
    report_banks(temp, lang)
    if not rom.is_file() or rom.stat().st_size < 32768:
        raise RuntimeError(f"GB Studio did not produce {rom.name}")
    data = rom.read_bytes()
    verify_checksum(data)
    sym = next(temp.rglob("Yook.sym"), None)
    if not sym:
        raise ValueError(f"{lang}: missing Yook.sym")
    labels = check_map(sym.with_suffix(".map").read_text(errors="replace"), sym.read_text(), len(data))
    rom.with_suffix(".checks.json").write_text(json.dumps({
        "sha256": hashlib.sha256(data).hexdigest(), "source_sha256": inputs, "symbols": labels
    }, indent=2) + "\n")
    from rom_support import check_library_stack
    check_library_stack(rom)
    return rom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="GB Studio CLI executable or JS entry point")
    parser.add_argument("--story", type=Path, default=ROOT / "story-editor/story.json",
                        help="campaign JSON exported by the web editor")
    parser.add_argument("--output", type=Path, default=ROOT / "build/candidate", help="ROM output directory")
    parser.add_argument("--test-pair", type=Path, metavar="NEW_DIR",
                        help="also create a French cartridge and complete save in a new directory")
    args = parser.parse_args()
    if args.test_pair and (args.story.resolve() != (ROOT / "story-editor/story.json").resolve()
                           or args.test_pair.exists()):
        parser.error("--test-pair needs the project campaign and a new directory")
    output = args.output.resolve()
    rom_install.recover(output)
    load_catalog()
    command = compiler(args.cli)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="yook-", dir=output.parent) as tmp:
        work = Path(tmp)
        # Snapshot the working tree once, before compiling either language.
        source = work / LANGUAGES[0]
        copy_sources(source, args.story)
        for lang in LANGUAGES[1:]:
            shutil.copytree(source, work / lang)
        for lang in LANGUAGES:
            build(lang, work, command)
        files, _, _ = rom_install.read_pair(work)
        rom_install.install(output, files)
        for lang in LANGUAGES:
            print(output / f"Yook-{lang}.gbc")
    if args.test_pair:
        # This optional directory is new. Publish all three files in one rename.
        args.test_pair.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.test_pair.parent) as tmp:
            stage = Path(tmp) / "pair"
            stage.mkdir()
            for name, data in rom_install.test_files(files).items():
                (stage / name).write_bytes(data)
            shutil.copy2(ROOT / "tests/saves/Yook.sav", stage / "Yook-test.sav")
            stage.rename(args.test_pair)


if __name__ == "__main__":
    main()
