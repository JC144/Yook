"""Compile a version 1 Story editor export into the cartridge's campaign tables."""
import json
from pathlib import Path
from localization import ROOT, c_literal, load_catalog, unique_keys, validate

EDITOR = ROOT / "story-editor"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def named(entry, fallback, lang):
    if "name" not in entry:
        return fallback
    names = entry["name"]
    for language in ("fr", "en"):
        value = names[language]
        if not isinstance(value, str) or not value.strip() or len(value.upper()) > 12:
            raise ValueError(f"{language} name must be 1–12 characters")
        validate("story.name", value.upper(), "title")
    return names[lang].upper()


def check_layout(rows, orders, rules):
    if not isinstance(rows, list) or len(rows) != 7 or any(
        not isinstance(row, str) or len(row) != 10 or set(row) - rules["tiles"].keys() for row in rows
    ):
        raise ValueError("the kitchen must have seven rows of ten known tiles")
    cells = "".join(rows)
    if cells.count("@") != 1 or any(cells.count(code) > 1 for code in rules["unique"]):
        raise ValueError("place one chef and at most one of each unique station")
    start = cells.index("@")
    floor, reached = [start], {start}
    for pos in floor:
        x, y = pos % 10, pos // 10
        for nx, ny in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
            cell = ny*10 + nx
            if 0 <= nx < 10 and 0 <= ny < 7 and cell not in reached:
                reached.add(cell)
                if cells[cell] == ".":
                    floor.append(cell)
    required = "G" + "".join(rules["recipes"][dish]["needs"] for dish in orders)
    missing = set(required) - {cells[i] for i in reached}
    if missing:
        raise ValueError("missing or unreachable: " + ", ".join(rules["tiles"][c] for c in sorted(missing)))


def skinned_layout(stage, rows, rules, inherited_skin):
    codes = {"original": "#", **rules["wallSkins"]}
    default = stage.get("wallSkin", inherited_skin)
    overrides = stage.get("wallSkins", {})
    if not isinstance(default, str) or default not in codes or not isinstance(overrides, dict):
        raise ValueError("invalid wall skin")
    cells = "".join(rows)
    wall_cells = {str(i) for i, tile in enumerate(cells) if tile == "#"}
    for cell, skin in overrides.items():
        if cell not in wall_cells or not isinstance(skin, str) or skin not in codes:
            raise ValueError(f"invalid wall skin at cell {cell}")
    return "".join(codes[overrides.get(str(i), default)] if tile == "#" else tile
                   for i, tile in enumerate(cells))


def theme_names(rules):
    # The cartridge also saves these style indices. The wall catalogue has
    # stable, one-based IDs independent of JSON object ordering.
    return sorted(rules["themes"], key=lambda name: int(rules["wallSkins"][name]))


def appearance(stage, rows, rules, theme):
    themes = theme_names(rules)
    styles = []
    for field in ("cabinetSkin", "floorSkin"):
        name = stage.get(field, theme)
        if name not in themes:
            raise ValueError(f"unknown {field}")
        styles.append(themes.index(name))
    details = [0] * ((len("".join(rows))+3)//4)
    cells = "".join(rows)
    for field, targets in (("wallVariations", "#"), ("floorVariations", ".@")):
        values = stage.get(field, {})
        if not isinstance(values, dict):
            raise ValueError(f"invalid {field}")
        allowed = {str(i) for i, tile in enumerate(cells) if tile in targets}
        names = list(rules[field])
        for cell, value in values.items():
            if cell not in allowed or value not in names:
                raise ValueError(f"invalid {field} at cell {cell}")
            index = int(cell)
            details[index//4] |= (names.index(value) + 1) << (2*(index%4))
    return styles[0], styles[1], tuple(details)


def compile_story(story, rules, catalog, lang):
    if not isinstance(story, dict) or type(story.get("version")) is not int or story["version"] != 1:
        raise ValueError("expected Story format version 1")
    places = story["restaurants"]
    if not isinstance(places, list) or not places:
        raise ValueError("the campaign needs a restaurant")
    restaurants, levels, layouts, slots = [], [], {}, set()
    decorations = {}
    for index, place in enumerate(places, 1):
        where = f"Restaurant {index}"
        try:
            theme = rules["themes"][place["theme"]]
            plan = rules["plans"][theme["plan"]]
            key = theme["text"]
            original = catalog["restaurant." + key][lang]
            name = named(place, original, lang)
            caption = catalog["restaurant.finish_" + key][lang].replace(original, name)
            if len(caption) > 20:
                caption = name
            stages = place["levels"]
            if not isinstance(stages, list) or not stages:
                raise ValueError("add at least one level")
            restaurants.append(f"    {{{len(levels)}, {len(stages)}, {theme['icon']}, "
                               f"{c_literal(name)}, {c_literal(caption)}}}")
            for number, stage in enumerate(stages, 1):
                where = f"Restaurant {index}, level {number}"
                slot = stage["slot"]
                if type(slot) is not int or not 0 <= slot < rules["maxLevels"] or slot in slots:
                    raise ValueError("invalid or duplicate save slot")
                slots.add(slot)
                title = named(stage, catalog["level.title"][lang].replace("{n}", str(number)), lang)
                validate("story.title", title, "title")
                seconds, three, two = (stage[field] for field in ("seconds", "threeStars", "twoStars"))
                if any(type(n) is not int for n in (seconds, three, two)) or not 1 <= three <= two <= seconds <= 255:
                    raise ValueError("expected 1 ≤ three stars ≤ two stars ≤ duration ≤ 255 seconds")
                orders = stage["orders"]
                if not isinstance(orders, list) or not 1 <= len(orders) <= 8 or any(
                    dish not in rules["recipes"] for dish in orders
                ):
                    raise ValueError("expected 1–8 known dishes")
                rows = stage.get("layout", plan)
                check_layout(rows, orders, rules)
                native = rows == plan
                cells = skinned_layout(stage, rows, rules, place["theme"])
                layout = layouts.setdefault(cells, f"story_plan_{len(layouts)}")
                scene = theme["scene"] if native else "CUSTOM_KITCHEN"
                cabinet, floor, details = appearance(stage, rows, rules, place["theme"])
                decor = decorations.setdefault(details, f"story_details_{len(decorations)}") if any(details) else "0"
                levels.append(f"    {{{slot}, {scene}, {cabinet}, {floor}, {decor}, {c_literal(title)}, {layout}, "
                              f"{{{seconds}, {three}, {two}, {len(orders)}, {{{', '.join(orders)}}}}}}}")
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"{where}: {error}") from error
    return "\n".join([
        "// Generated by .tools/story_campaign.py from story-editor/story.json.",
        f"#define STORY_RESTAURANTS {len(restaurants)}", f"#define STORY_LEVELS {len(levels)}",
        f"#define STORY_SAVE_BYTES {rules['maxLevels'] // 4}", "#ifdef STORY_TABLES",
        *(f"static const char {label}[] = {c_literal(rows)};" for rows, label in layouts.items()),
        *(f"static const UBYTE {label}[] = {{" + ",".join(map(str, data)) + "};"
          for data, label in decorations.items()),
        "static const struct { UBYTE first, count, icon; const char *name, *finish; } story_places[] = {",
        ",\n".join(restaurants), "};",
        "static const struct { UBYTE slot, scene, cabinet, floor; const UBYTE *details; const char *name, *layout; service_level_t service; } story_levels[] = {",
        ",\n".join(levels), "};", "#endif", ""
    ])


def generate(catalog, lang, path=EDITOR / "story.json"):
    rules = read(EDITOR / "kitchens.json")
    header = compile_story(read(path), rules, catalog, lang)
    include = ROOT / "plugins/phare/engine/include"
    (include / "story_data.h").write_text(header, encoding="ascii")
    lines = ["// Generated from story-editor/kitchens.json.", "#ifndef YOOK_KITCHEN_LAYOUTS_H",
             "#define YOOK_KITCHEN_LAYOUTS_H", ""]
    for key, rows in rules["plans"].items():
        lines += [f"static const char {key}_layout[] =",
                  *(f'    "{row}"' for row in rows)]
        lines[-1] += ";"
    (include / "kitchen_layouts.h").write_text("\n".join([*lines, "#endif", ""]), encoding="ascii")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story", type=Path, nargs="?", default=EDITOR / "story.json")
    parser.add_argument("--lang", choices=("fr", "en"), default="fr")
    args = parser.parse_args()
    generate(load_catalog(), args.lang, args.story)
