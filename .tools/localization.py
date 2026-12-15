"""Validate the bilingual catalog and generate the cartridge's selected strings."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("fr", "en")
MENU_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 /:É-ÈÀÂÔ"
TICKET_FONT = {
    "A":"25755", "B":"65656", "C":"74447", "D":"65556", "E":"74647",
    "F":"74644", "G":"74557", "H":"55755", "I":"72227", "J":"11152",
    "K":"55655", "L":"44447", "M":"57755", "N":"57775", "O":"75557",
    "P":"75744", "Q":"75573", "R":"65655", "S":"74617", "T":"72222",
    "U":"55557", "V":"55552", "W":"55575", "X":"55255", "Y":"55222",
    "Z":"71247",
}
FIELDS = {
    "level.title": {"n"}, "stats.dish": {"n"}, "stats.dishes": {"n"},
    "editor.default_name": {"n"}, "editor.slots": {"n"},
    "editor.position": {"n", "total"},
}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key}")
        result[key] = value
    return result


def validate(key, text, fit):
    fields = re.findall(r"{(\w+)}", text)
    if set(fields) != FIELDS.get(key, set()):
        raise ValueError("unexpected or missing placeholders")
    sample = re.sub(r"{\w+}", "8", text)
    limit, rows = 20, 1
    alphabet = MENU_ALPHABET
    if fit == "title":
        if sum(6 if ch == " " else 10 for ch in sample) > 128:
            raise ValueError("large title exceeds 128 pixels")
    elif fit == "name":
        alphabet, limit = MENU_ALPHABET[:36] + " ", 12
    elif fit == "ticket":
        alphabet, limit = TICKET_FONT, 8
    elif fit.startswith("px"):
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 /:+->!ÉÈÊÀ"
        if sum(4 if ch == " " else 6 for ch in sample) - 1 > int(fit[2:]):
            raise ValueError(f"art label exceeds {fit[2:]} pixels")
    elif fit in ("book", "steps"):
        # The GB Studio font maps printable ASCII and Latin-1 glyphs.
        alphabet = {chr(i) for i in (*range(32, 127), *range(160, 256))}
        limit, rows = 18, 11 if fit == "steps" else 1
    else:
        limit = int(fit)
    lines = sample.split("\n")
    if len(lines) > rows or any(len(line) > limit for line in lines):
        raise ValueError(f"text exceeds its {limit} × {rows} area")
    missing = set("".join(lines)).difference(alphabet)
    if missing:
        raise ValueError(f"unsupported glyphs {sorted(missing)}")


def resolve_text(entries, key, lang, parents=()):
    if key in parents:
        raise ValueError("circular reference: " + " -> ".join((*parents, key)))
    text = entries[key][lang]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty translation")
    return re.sub(r"{([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+)}",
                  lambda match: resolve_text(entries, match[1], lang, (*parents, key)), text)


def load_catalog(path=ROOT / "textes.json"):
    entries = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    resolved = {}
    for key, entry in entries.items():
        resolved[key] = dict(entry)
        for lang in LANGUAGES:
            try:
                value = resolve_text(entries, key, lang)
                resolved[key][lang] = value
                validate(key, value, entry.get("fit", "20"))
                if key.startswith("recipe.") and key.endswith(".name"):
                    validate(key, value.upper(), "16")
                if key in ("recipe.burger.name", "recipe.waffle.name"):
                    validate(key, value.upper(), "ticket")
            except (KeyError, ValueError) as error:
                raise ValueError(f"{key} [{lang}]: {error}") from error
    # draw_page clears the whole window and starts a fresh tile cache.
    # Reserve both arrows, all operators and any possible page counter.
    for key in resolved:
        if key.startswith("recipe.") and key.endswith(".steps"):
            for lang in LANGUAGES:
                page = resolved[key[:-5] + "name"][lang] + resolved[key][lang]
                glyphs = set(page + "<>+=/123456") - {" ", "\n"}
                if len(glyphs) > 52:
                    raise ValueError(f"{key} [{lang}]: {len(glyphs)}/52 recipe glyphs")
    return resolved


def c_literal(text):
    text = text.replace("{n}", "\x01").replace("{total}", "\x02")
    return '"' + "".join(chr(b) if 32 <= b < 127 and chr(b) not in '\\"'
                         else f"\\{b:03o}" for b in text.encode("latin-1")) + '"'


def write_header(entries, lang, root):
    lines = ["// Generated from textes.json. Edit the catalog and run .tools/draw_art.py.",
             "#ifndef YOOK_UI_TEXT_H", "#define YOOK_UI_TEXT_H", ""]
    for key, entry in entries.items():
        name = "TXT_" + key.upper().replace(".", "_")
        value = entry[lang]
        lines.append(f"#define {name} {c_literal(value)}")
        if key.startswith("recipe.") and key.endswith(".name"):
            lines.append(f"#define {name}_UPPER {c_literal(value.upper())}")
    lines.append("#endif\n")
    (root / "plugins/phare/engine/include/ui_text.h").write_text("\n".join(lines), encoding="ascii")
