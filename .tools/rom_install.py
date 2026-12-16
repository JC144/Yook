"""Install Yook cartridges as a set, or recover an interrupted installation."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re

from localization import LANGUAGES


PAIR = tuple(f"Yook-{lang}{suffix}" for lang in LANGUAGES for suffix in (".gbc", ".checks.json"))
TEST = ("Yook-test.gbc", "Yook-test.checks.json")
PENDING = ".yook-pending"


def read_pair(folder):
    """Validate both cartridges and their sidecars before installation or reuse."""
    files = {name: (folder / name).read_bytes() for name in PAIR}
    hashes, sources = {}, {}
    for lang in LANGUAGES:
        name = f"Yook-{lang}.gbc"
        sidecar = f"Yook-{lang}.checks.json"
        try:
            info = json.loads(files[sidecar])
        except ValueError as error:
            raise ValueError(f"{folder / sidecar}: {error}") from error
        source = info.get("source_sha256") if isinstance(info, dict) else None
        if not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{64}", source):
            raise ValueError(f"{folder / sidecar}: missing or invalid source_sha256")
        hashes[name] = hashlib.sha256(files[name]).hexdigest()
        if hashes[name] != info.get("sha256"):
            raise ValueError(f"{folder / name} changed or does not match the sha256 in {sidecar}")
        sources[lang] = source
    if len(set(sources.values())) != 1:
        detail = ", ".join(f"{lang}={source}" for lang, source in sources.items())
        raise ValueError(f"Cartridges built from different sources: {detail}")
    return files, hashes, sources[LANGUAGES[0]]


def test_files(files):
    return {name: files[name.replace("Yook-test", "Yook-fr")] for name in TEST}


def _targets(output):
    # Recovery never takes paths from disk. In particular, saves cannot be targets.
    return {**{name: output / name for name in (*PAIR, "release.json")},
            **{name: output.parent / "test-verifie" / name for name in TEST}}


@contextmanager
def _lock(output):
    # Another writer must not mistake a live update for an interrupted one.
    # Both locks are released by the OS even if the process is killed.
    if os.name == "nt":
        fd = os.open(output / ".yook-lock", os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY)
    else:
        import fcntl
        fd = os.open(output, os.O_RDONLY)
    try:
        if os.name != "nt":
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def _write(path, data):
    with path.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def _finish(output):
    pending = output / PENDING
    if not pending.exists():
        return
    targets = _targets(output)
    active = pending / "active"
    if active.exists():
        # A missing .new means its rename succeeded. Restoring an .old consumes
        # it, so a second interruption during rollback is safe to replay.
        for name, target in targets.items():
            if (pending / (name + ".new")).exists():
                continue
            old = pending / (name + ".old")
            if old.exists():
                old.replace(target)
            elif (pending / (name + ".absent")).exists():
                target.unlink(missing_ok=True)
        active.unlink()
        print("Restored previous cartridges in", output)

    # Staging and cleanup may also be interrupted. Neither requires rollback.
    for path in pending.iterdir():
        if path.stem in targets and path.suffix in (".old", ".new", ".absent"):
            path.unlink()
    pending.rmdir()


def recover(output):
    if (output / PENDING).exists():
        with _lock(output):
            _finish(output)


def install(output, files):
    """Stage bytes on the output volume and commit only after the last rename."""
    output.mkdir(parents=True, exist_ok=True)
    targets = _targets(output)
    pending = output / PENDING
    active = pending / "active"
    with _lock(output):
        _finish(output)
        pending.mkdir()
        try:
            for name, data in files.items():
                target = targets[name]
                _write(pending / (name + ".new"), data)
                if target.exists():
                    _write(pending / (name + ".old"), target.read_bytes())
                else:
                    _write(pending / (name + ".absent"), b"")

            # Only the existence of this marker decides whether to roll back.
            # It and the originals survive cleanup of the temporary build.
            _write(active, b"")
            for name in files:
                (pending / (name + ".new")).replace(targets[name])
            active.unlink()
        finally:
            _finish(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Roll back an interrupted Yook installation.")
    parser.add_argument("output", type=Path, help="candidate output directory or build/rom")
    recover(parser.parse_args().output.resolve())
