"""Render the README's kitchen asset board from the story editor's fixture atlas."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont


@lru_cache(maxsize=None)
def board_font(face, size):
    families = {
        "body": ("segoeui.ttf", "DejaVuSans.ttf"),
        "bold": ("segoeuib.ttf", "DejaVuSans-Bold.ttf"),
        "code": ("consola.ttf", "DejaVuSansMono.ttf"),
        "key": ("consolab.ttf", "DejaVuSansMono-Bold.ttf"),
    }
    for filename in families[face]:
        try:
            return ImageFont.truetype(filename, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def draw_asset_board(sheet, frames, drawers, symbol_height, labels):
    board = Image.new("RGB", (1904, 1152), "#fbf9f1")
    d = ImageDraw.Draw(board)
    ink, muted, line = "#173e35", "#46645a", "#b6c7bb"
    cream, mint = "#f9f6e8", "#bbdbc3"

    def label(x, y, text, face, size, color=ink, anchor="la"):
        d.text((x, y), text, font=board_font(face, size), fill=color, anchor=anchor)

    def pair(code, skin, x, y, scale, gap):
        row = frames[code][0] * 16
        compact = sheet.crop((0, row, 16, row + 16))
        drawer = drawers[skin] * 16
        compact.paste(sheet.crop((0, drawer, 16, drawer + 16 - symbol_height)), (0, symbol_height))
        # Atlas column 4 is the full tile with a solid neighbor to the south.
        full = sheet.crop((64, row, 80, row + 16))
        size = scale * 16
        for tile, left in ((compact, x), (full, x + size + gap)):
            board.paste(tile.resize((size, size), Image.Resampling.NEAREST), (left, y))

    d.rectangle((0, 0, board.width - 1, 237), fill="#133d34")
    label(64, 45, "YOOK  /  STORY EDITOR", "code", 22, mint)
    label(59, 94, "Kitchen asset board", "bold", 76, cream)
    label(64, 190, "Each pair shows the tile with a drawer (left) and without a drawer (right).",
          "body", 25, mint)
    d.line((1057, 37, 1057, 200), fill="#477166", width=2)
    label(1100, 34, "CABINET FINISHES", "code", 22, mint)
    names = {"fast_food": "Fast-food", "food_truck": "Food Truck", "lighthouse": "Lighthouse", "market": "Market"}
    for i, skin in enumerate(drawers):
        left = 1121 + i * 181
        pair("D", skin, left, 86, 4, 10)
        label(left + 69, 171, names[skin], "body", 20, cream, "ma")

    def section(title, unit, rows, x, y, width, height, heading_y, tile_y, paper, badge):
        label(x, heading_y, title, "bold", 44)
        count = sum(map(len, rows))
        right = x + len(rows[0]) * width
        label(right, heading_y + 22, f"{count:02d} {unit}", "code", 22, muted, "ra")
        for r, codes in enumerate(rows):
            top = y + r * height
            for col, code in enumerate(codes):
                left = x + col * width
                d.rectangle((left, top, left + width - 1, top + height - 1), fill=paper)
                d.line((left, top + height - 1, left, top, left + width - 1, top), fill=line)
                d.rounded_rectangle((left + 14, top + 10, left + 47, top + 38), radius=5, fill=badge)
                label(left + 31, top + 13, code, "key", 22, ink, "ma")
                pair(code, "lighthouse", left + (width - 206) // 2, top + tile_y, 6, 14)
                label(left + width // 2, top + tile_y + 101, labels[code], "bold", 26, ink, "ma")
        d.rectangle((x, y, right - 1, y + len(rows) * height - 1), outline=line)

    section("Equipment", "STATIONS", ("DVMS", "URHW"), 64, 351, 244, 192, 272, 46, "#e8efe5", "#ccdccf")
    section("Service fixtures", "FIXTURES", ("GIJX",), 64, 838, 244, 207, 761, 53, "#e9eeea", "#d0ded6")
    section("Supplies", "TYPES", ("TCL", "KNP", "FAB"), 1096, 351, 248, 231, 272, 65, "#f5ecda", "#eadaad")
    d.line((64, 1084, 1839, 1084), fill=line, width=2)
    label(64, 1100, "Letter keys match the story editor map codes.", "body", 23, muted)
    label(1840, 1100, "16 × 16 px tiles  /  idle state  /  Lighthouse cabinets", "body", 23, muted, "ra")
    return board
