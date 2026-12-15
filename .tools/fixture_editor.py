"""Read fixture sources and apply a batch of pixel edits to the local project."""
import json
from functools import lru_cache

from draw_art import PALETTES
from fixture_art import OVERRIDES, original_drawings, pixel_rows, read_overrides, validate_rows
from wall_art import (BUN_PALETTE, CABINET_MARKER, EAST, WEST, bun_counter_shades,
                      cabinet_base, cabinet_colors, kitchen_palette)


class EditConflict(ValueError):
    pass


@lru_cache(maxsize=1)
def catalog(root):
    rules = json.loads((root / "story-editor/kitchens.json").read_text(encoding="utf-8"))
    fixtures = {}
    for code, stage, compact, full, color in original_drawings():
        if code not in fixtures:
            group = next(group for group, codes in rules["groups"].items() if code in codes)
            fixtures[code] = {"name": rules["tiles"][code], "group": group, "frames": []}
        frame = {
            "compact": pixel_rows(compact), "full": pixel_rows(full),
            "palette": None if color == CABINET_MARKER else PALETTES[kitchen_palette(color)][1],
        }
        if code == "S" and stage < 2:
            frame["finishes"] = {"fast_food": [PALETTES[BUN_PALETTE][1][i] for i in bun_counter_shades(stage)]}
        fixtures[code]["frames"].append(frame)
    return {"fixtures": fixtures, "drawers": pixel_rows(cabinet_base(EAST | WEST)),
            "cabinets": {theme: cabinet_colors(PALETTES, palette)
                         for theme, palette in rules["cabinetPalettes"].items()}}


def save_changes(root, changes):
    if not isinstance(changes, dict) or not changes:
        raise ValueError("Select at least one drawing to save.")
    for key, change in changes.items():
        if not isinstance(change, dict) or set(change) != {"before", "after"}:
            raise ValueError("Each drawing must include its previous and new pixels.")
        if change["after"] is None and change["before"] is None:
            raise ValueError("An empty drawing cannot be removed.")
        for rows in change.values():
            if rows is not None:
                validate_rows(key, rows)

    path = root / OVERRIDES
    pending = path.with_suffix(".pending")
    # Exclusive creation also serializes editors served from different ports.
    try:
        stream = pending.open("x", encoding="utf-8", newline="\n")
    except FileExistsError:
        raise EditConflict(f"Another save is in progress. Retry in a moment. If all editors are closed, remove {pending.name}.") from None
    try:
        with stream:
            edits = read_overrides(root)
            for key, change in changes.items():
                if edits.get(key) == change["after"]:
                    continue  # Retrying after a lost response.
                if edits.get(key) != change["before"]:
                    raise EditConflict(f"{key} changed on disk. Reload the editor before editing that drawing again.")
                if change["after"] is None:
                    edits.pop(key)
                else:
                    edits[key] = change["after"]
            json.dump(edits, stream, sort_keys=True, indent=2)
            stream.write("\n")
        pending.replace(path)
    except BaseException:
        pending.unlink(missing_ok=True)
        raise
    return edits
