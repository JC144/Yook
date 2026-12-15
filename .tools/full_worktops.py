"""Full-tile overhead drawings for fixtures with a solid neighbor to the south."""
from PIL import Image, ImageDraw


def supply(tile, code):
    from restaurant_art import bun_base, bun_crown, draw_patty

    d = ImageDraw.Draw(tile)
    if code == "T":
        d.ellipse((1, 3, 14, 15), fill=1, outline=0)
        d.ellipse((2, 3, 13, 13), fill=2)
        d.polygon([(3, 2), (7, 4), (8, 0), (10, 0), (9, 4), (13, 2),
                   (10, 6), (7, 5), (5, 6)], fill=0)
        d.line([(3, 9), (4, 7), (5, 7)], fill=3)
    elif code == "C":
        d.polygon([(1, 9), (9, 1), (12, 1), (14, 3), (14, 6), (6, 14),
                   (3, 14), (1, 12)], fill=1, outline=0)
        d.line((4, 10, 11, 3), fill=2, width=3)
        d.line((6, 9, 11, 4), fill=3)
        d.ellipse((1, 9, 7, 15), fill=2, outline=0)
        d.line((3, 11, 5, 13), fill=3)
        d.point((5, 11), fill=1)
    elif code == "L":
        d.polygon([(2, 10), (1, 7), (2, 5), (4, 5), (4, 2), (6, 1),
                   (8, 2), (10, 0), (13, 1), (13, 4), (15, 5), (14, 8),
                   (12, 9), (12, 11), (8, 13), (4, 13), (2, 15), (1, 14)],
                  fill=2, outline=0)
        d.line([(2, 14), (7, 9), (11, 4)], fill=1)
        d.line([(4, 6), (5, 8), (7, 9), (11, 8)], fill=1)
        d.line([(7, 3), (8, 5), (9, 6)], fill=3)
    elif code == "K":
        draw_patty(d, (1, 1, 12, 10))
        draw_patty(d, (3, 5, 14, 14))
    elif code == "N":
        bun_base(d, 3, 9)
        bun_crown(d, 1, 1)
    elif code == "P":
        d.polygon([(1, 9), (9, 1), (12, 1), (14, 3), (14, 6), (6, 14),
                   (3, 14), (1, 12)], fill=2, outline=0)
        d.line([(2, 11), (4, 12), (6, 12), (13, 5)], fill=1)
        d.polygon([(4, 6), (7, 3), (12, 8), (9, 11)], fill=3, outline=1)
    elif code == "F":
        d.polygon([(3, 1), (12, 1), (11, 5), (14, 10), (14, 13),
                   (12, 15), (2, 15), (1, 13), (2, 9), (5, 5)], fill=2, outline=0)
        d.line((5, 4, 11, 4), fill=1)
        d.rectangle((5, 7, 10, 12), fill=3, outline=1)
        d.line((7, 8, 7, 11), fill=2)
        d.line((6, 10, 9, 10), fill=2)
    elif code == "A":
        for y in (8, 5, 2):
            d.ellipse((1, y, 14, y + 7), fill=2, outline=0)
            d.ellipse((2, y, 13, y + 4), fill=3, outline=1)
    elif code == "B":
        for y in (8, 5, 2):
            d.polygon([(1, y + 1), (14, y + 1), (12, y + 5), (9, y + 7),
                       (6, y + 7), (3, y + 5)], fill=2, outline=0)
            d.ellipse((1, y - 1, 14, y + 3), fill=1, outline=0)
            d.line((4, y, 10, y), fill=3)


def cutting_board(tile, stage):
    from draw_art import object_art
    from restaurant_art import inlay

    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((1, 0, 14, 15), radius=2, fill=2, outline=0)
    d.line((3, 2, 7, 2), fill=3)
    if stage:
        progress = (stage - 1) % 4
        whole, cut = ("tomato", "cut_t") if stage <= 4 else ("cucumber", "cut_c")
        inlay(tile, object_art(cut if progress else whole), (13, 13), (1, 0))
        for i in range(progress + 1):
            d.line((2 + i * 3, 13, 3 + i * 3, 13), fill=0)
    else:
        d.polygon([(4, 9), (11, 2), (13, 2), (12, 6), (7, 11)], fill=3, outline=0)
        d.line((3, 13, 6, 10), fill=0, width=2)
        d.point((4, 12), fill=3)


def oven_surface(tile, code, stage):
    # Keep the original food, steam and warning animation on a deeper appliance.
    from restaurant_art import appliance, charcoal_grill

    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((0, 0, 15, 15), radius=2, fill=1, outline=0)
    if code == "R":
        source = charcoal_grill(stage).crop((1, 0, 15, 11))
    else:
        source = appliance("press" if code == "H" else "iron", stage).crop((1, 0, 15, 13))
    tile.paste(source.resize((14, 13), Image.Resampling.NEAREST), (1, 0))
    d.line((2, 13, 13, 13), fill=0)
    d.line((3, 14, 7, 14), fill=2)
    d.point((12, 14), fill=3)


def soup_pot(tile, stage):
    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((2, 4, 13, 15), radius=4, fill=1, outline=0)
    d.rectangle((0, 7, 2, 9), fill=0)
    d.rectangle((13, 7, 15, 9), fill=0)
    d.ellipse((2, 2, 13, 9), fill=0, outline=1)
    d.arc((2, 2, 13, 9), 5, 170, fill=3)
    d.line([(4, 10), (4, 12), (6, 13)], fill=2)
    if stage:
        d.ellipse((4, 4, 11, 7), fill=1 if stage == 5 else 2)
        if stage in (1, 2):
            d.point((4 + stage, 5), fill=3)
            d.point((10, 7 - stage), fill=3)
        elif stage in (3, 4):
            for x in (5, 9):
                d.line([(x, 5), (x + stage % 2, 3), (x - 1 + stage % 2, 1), (x, 0)], fill=1)
        else:
            d.line([(5, 6), (7, 4), (9, 6), (10, 5)], fill=0)


def full_worktop(code, stage, source, compact):
    from draw_art import object_art, trash_opening
    from restaurant_art import food, inlay

    tile = Image.new("L", (16, 16), 3)
    d = ImageDraw.Draw(tile)
    if code in "TCKNLPFAB":
        supply(tile, code)
    elif code == "D":
        cutting_board(tile, stage)
    elif code in "RHW":
        oven_surface(tile, code, stage)
    elif code == "M":
        soup_pot(tile, stage)
    elif code == "U":
        # Retain the knife and every burger layer together on the assembly slab.
        tile.paste(source.crop((1, 0, 15, 13)).resize((14, 16), Image.Resampling.NEAREST), (1, 0))
    elif code == "V":
        d.polygon([(1, 6), (14, 6), (13, 11), (10, 14), (5, 14), (2, 11)], fill=2, outline=0)
        d.ellipse((1, 3, 14, 9), fill=2 if stage == 4 else 1, outline=0)
        d.arc((2, 4, 13, 9), 10, 165, fill=3)
        d.line((6, 8, 12 - stage % 2 * 2, 0), fill=0, width=2)
        for i in range(stage):
            d.line((2 + i * 3, 15, 3 + i * 3, 15), fill=0)
    elif code == "S" and stage < 2:
        # Align the guide and the plate to the front edge in both views.
        tile.paste(2, (0, 0, tile.width, tile.height - compact.height))
        tile.paste(compact, (0, tile.height - compact.height))
    elif code == "S":
        d.ellipse((1, 1, 14, 14), fill=3, outline=0)
        d.ellipse((3, 3, 12, 12), outline=1)
        d.arc((3, 3, 12, 12), 10, 170, fill=2, width=2)
        toppings = {2: "cut_t", 3: "cut_c", 4: "salad", 5: "lettuce", 6: "side"}
        if stage in toppings:
            item = toppings[stage]
            image = food(item) if item in ("lettuce", "side") else object_art(item)
            inlay(tile, image, (14, 14), (1, 0))
    elif code in "IJ":
        d.rounded_rectangle((1, 1, 14, 14), radius=2, fill=2, outline=0)
        d.rounded_rectangle((2, 2, 13, 13), radius=2, fill=1, outline=3)
        if stage:
            dish = (None, "soup", "salad", "burger", "side", "panini", "waffle")[stage]
            image = object_art(dish) if stage <= 2 else food(dish)
            inlay(tile, image, (14, 14), (1, 1))
    elif code == "G":
        # Lower the bell onto the deeper counter at its original pixel size.
        from wall_art import FRONT_Y
        tile.paste(source.crop((0, 0, 16, FRONT_Y)), (0, 3))
    elif code == "X":
        tile.paste(trash_opening(12), (2, 2))
    else:
        raise ValueError(f"No full-tile artwork for {code!r}")
    return tile
