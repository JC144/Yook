"""Assemble the public Yook site from the booklet and editor sources."""
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".tools"))
from fixture_editor import catalog, read_overrides


def public_files():
    yield from ("LICENSE.md", "THIRD_PARTY_NOTICES.md", "textes.json",
                "site/burger.svg", "site/home.css", "site/nav.css", "site/site.js",
                "docs/assets/deux_tabliers.mp3", "assets/sprites/chef.png")
    for folder, files in {
        "docs/manual": ("cover.webp", "illustrations.webp", "LilitaOne-Regular.ttf",
                        "OFL.txt", "reader.js", "style.css"),
        "docs/screenshots": ("title.png", "fast-food.png", "link.png", "editor.png"),
        "story-editor": ("download.js", "drafts.js", "editor.js", "editor.css", "model.js", "sprites.js",
                         "kitchens.json", "story.json", "fixture-frames.json", "walls.png",
                         "worktops.png", "sprites/editor.js", "sprites/style.css"),
    }.items():
        for name in files:
            yield f"{folder}/{name}"

    # Keep the relative paths used by story-editor/sprites.js.
    for name in ("fast_food", "food_truck", "cuisine", "atelier", "menu"):
        yield f"assets/backgrounds/{name}.png"
        yield f"assets/backgrounds/{name}.png.gbsres"
    for name in ("chef", "cabinet_fast_food", "cabinet_food_truck", "cabinet_lighthouse"):
        yield f"project/palettes/{name}.gbsres"
    for group, count in (("quai", 8), ("yook", 4)):
        for i in range(count):
            yield f"project/palettes/{group}_{i}.gbsres"


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError(f"Choose a new or empty output directory. {output} contains files.")
    for name in public_files():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)

    shutil.copyfile(ROOT / "site/index.html", output / "index.html")
    nav = (ROOT / "site/nav.html").read_text(encoding="utf-8")
    for folder in ("docs", "story-editor", "story-editor/sprites"):
        path = Path(folder) / "index.html"
        prefix = "../" * len(path.parent.parts)
        html = (ROOT / path).read_text(encoding="utf-8")
        if html.count("<!-- site-nav -->") != 1:
            raise ValueError(f"Missing site navigation slot in {path}")
        links = nav.replace("@root@", prefix)
        active = f'href="{prefix}{folder}/"'
        links = links.replace(active, active + ' aria-current="page"')
        html = html.replace("<!-- site-nav -->", links.strip())
        html = html.replace("</head>", f'  <link rel="icon" href="{prefix}site/burger.svg">\n'
                                       f'  <link rel="stylesheet" href="{prefix}site/nav.css">\n'
                                       f'  <script defer src="{prefix}site/site.js"></script>\n</head>')
        html = html.replace("<body>", "<body data-static>")
        (output / path).write_text(html, encoding="utf-8")

    # The local editor serves this snapshot on demand at /api/fixtures.
    snapshot = {**catalog(ROOT), "overrides": read_overrides(ROOT)}
    (output / "story-editor/sprites/fixtures.json").write_text(json.dumps(snapshot), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/site",
                        help="new or empty directory (default: build/site)")
    args = parser.parse_args()
    try:
        build(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Built Yook in {args.output}")
