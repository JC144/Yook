"""Editable palette-index drawings shared by the kitchen editor and the cartridge build."""
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image

from wall_art import FRONT_Y, cabinet_palette_y, fixture_drawings

OVERRIDES = Path("story-editor/fixture-overrides.json")
VIEWS = ("compact", "full")


@lru_cache(maxsize=1)
def original_drawings():
    from restaurant_art import workshop_tools
    return list(fixture_drawings(workshop_tools()))


def pixel_rows(image):
    pixels = "".join(str(shade) for shade in image.tobytes())
    return [pixels[i:i + 16] for i in range(0, len(pixels), 16)]


@lru_cache(maxsize=1)
def drawing_limits():
    limits = {}
    for code, stage, compact, full, _ in original_drawings():
        for view, image in zip(VIEWS, (compact, full)):
            cabinet_start = cabinet_palette_y(code, stage) if view == "compact" else image.height
            limits[f"{code}.{stage}.{view}"] = (image.height, cabinet_start)
    return limits


def validate_rows(key, rows):
    if key not in drawing_limits():
        raise ValueError(f"Unknown fixture drawing {key!r}.")
    height, cabinet_start = drawing_limits()[key]
    if not isinstance(rows, list) or len(rows) != height:
        raise ValueError(f"{key} must have {height} rows.")
    for y, row in enumerate(rows):
        shades = "0123" if y < cabinet_start else "013"
        if not isinstance(row, str) or len(row) != 16 or any(c not in shades for c in row):
            raise ValueError(f"{key}, row {y + 1} needs 16 pixels using shades {shades}.")


def read_overrides(root):
    value = json.loads((root / OVERRIDES).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("The fixture overrides must be a JSON object.")
    for key, rows in value.items():
        validate_rows(key, rows)
    return value


def project_drawings(root):
    edits = read_overrides(root)
    frames = []
    for code, stage, compact, full, palette in original_drawings():
        images = []
        for view, image in zip(VIEWS, (compact, full)):
            rows = edits.get(f"{code}.{stage}.{view}")
            if rows is not None:
                image = Image.frombytes("L", image.size, bytes(map(int, "".join(rows))))
            images.append(image)
        frames.append((code, stage, *images, palette))
    return frames
