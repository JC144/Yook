"""Compare builds from tracked source files and the normal build snapshot."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".tools"))
from build_roms import ROOT, build, compiler, copy_sources


def normalized(rom, project):
    # build() already validated the global checksum. The linker moves the
    # per-build signature, including between different sizes of campaign.
    symbols = next((project / "tmp").rglob("Yook.sym"))
    match = re.search(r"^00:([0-9a-fA-F]+) _save_signature$", symbols.read_text(), re.M)
    assert match, symbols
    offset = int(match[1], 16)
    assert 0x150 <= offset < 0x4000-3
    data = bytearray(rom.read_bytes())
    data[offset:offset+4] = bytes(4)
    data[0x14e:0x150] = bytes(2)
    return data


def check():
    command = compiler(None)
    paths = subprocess.check_output(["git","ls-files","-z"], cwd=ROOT).decode("utf-8").split("\0")
    # A deleted document is not a compiler input. Missing game sources
    # still fail the copy, even if a stale generated asset could mask it.
    deleted = set(subprocess.check_output(
        ["git","ls-files","--deleted","-z","--","*.md"], cwd=ROOT).decode("utf-8").split("\0"))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        tracked = work / "tracked"
        for name in paths:
            if not name or name in deleted:
                continue
            target = tracked / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        for lang in ("fr","en"):
            # External CLI, with no installed tools or ignored assets in the project.
            clean, usual = work / "clean", work / "usual"
            shutil.copytree(tracked, clean / lang)
            usual.mkdir(exist_ok=True)
            copy_sources(usual / lang, ROOT / "story-editor/story.json")
            reference = normalized(build(lang, clean, command, previews=True), clean / lang)
            actual = normalized(build(lang, usual, command), usual / lang)
            assert actual == reference, f"{lang}: cartridges differ beyond signature and checksum"
            print(f"{lang}: clean and working-tree builds match.")


if __name__ == "__main__":
    check()
