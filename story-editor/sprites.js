// Read the same 8 px palette assignments and background strips as the cartridge.
const ROOT = "../";
const shades = new Map([[7, 3], [48, 2], [134, 1], [224, 0]]);
const rgb = hex => [0, 2, 4].map(start => parseInt(hex.slice(start, start + 2), 16));

export async function json(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`Could not load ${path} (${response.status})`);
    return response.json();
}

function canvas(width, height) {
    const node = document.createElement("canvas");
    node.width = width;
    node.height = height;
    return node;
}

async function source(path) {
    const image = new Image();
    image.src = ROOT + path;
    await image.decode();
    const result = canvas(image.width, image.height);
    result.getContext("2d").drawImage(image, 0, 0);
    return result;
}

async function palette(name) {
    return (await json(ROOT + "project/palettes/" + name + ".gbsres")).colors.map(rgb);
}

async function background(name, palettes) {
    const path = "assets/backgrounds/" + name + ".png";
    const [image, meta] = await Promise.all([source(path), json(ROOT + path + ".gbsres")]);
    const colors = [];
    for (const match of meta.tileColors.matchAll(/([\da-f]{2})(?:!|([\da-f]+)\+)/gi)) {
        const index = parseInt(match[1], 16);
        colors.push(...Array(match[2] ? parseInt(match[2], 16) : 1).fill(index));
    }
    const ctx = image.getContext("2d");
    const pixels = ctx.getImageData(0, 0, image.width, image.height);
    for (let y = 0; y < image.height; y++) {
        for (let x = 0; x < image.width; x++) {
            const p = (y * image.width + x) * 4;
            const group = colors[(y >> 3) * meta.width + (x >> 3)];
            pixels.data.set(palettes[group][shades.get(pixels.data[p])], p);
        }
    }
    ctx.putImageData(pixels, 0, 0);
    return image;
}

function crop(source, x, y, size = 16) {
    const out = canvas(size, size);
    out.getContext("2d").drawImage(source, x, y, size, size, 0, 0, size, size);
    return out.toDataURL();
}

export async function loadSprites(rules) {
    const palettes = await Promise.all(Array.from({length: 8}, (_, i) => palette("quai_" + i)));
    const [fast, truck, quay, workshop, menu, chef, apron, wallSheet, worktopSheet] = await Promise.all([
        ...["fast_food", "food_truck", "cuisine", "atelier"].map(async name => {
            const colors = [...palettes];
            colors[6] = await palette("cabinet_" + (["cuisine","atelier"].includes(name) ? "lighthouse" : name));
            return background(name, colors);
        }),
        Promise.all(Array.from({length: 4}, (_, i) => palette("yook_" + i))).then(p => background("menu", p)),
        source("assets/sprites/chef.png"), palette("chef"), source("story-editor/walls.png"), source("story-editor/worktops.png")
    ]);
    const market = canvas(160, 112);
    const marketCtx = market.getContext("2d");
    marketCtx.drawImage(quay, 0, 0);
    for (const x of [2, 5, 8]) marketCtx.drawImage(quay, 144, 144, 16, 16, x*16, 96, 16, 16);
    const boards = {};
    for (const [theme, sheet] of Object.entries({fast_food: fast, food_truck: truck, lighthouse: quay, market})) {
        boards[theme] = Array.from({length: 70}, (_, i) => crop(sheet, i%10*16, Math.floor(i/10)*16));
    }
    const themes = Object.keys(rules.themes).sort((a,b) => Number(rules.wallSkins[a])-Number(rules.wallSkins[b]));
    const wallStyles = ["original", ...themes];
    const {frames, drawers, cabinetFrames, symbolHeight} = await json("fixture-frames.json");
    const cache = new Map();
    function cached(key, render) {
        if (!cache.has(key)) cache.set(key, render());
        return cache.get(key);
    }
    function wall(skin, mask, detail = null) {
        const row = wallStyles.indexOf(skin) + (Object.keys(rules.wallVariations).indexOf(detail)+1)*wallStyles.length;
        return cached("w/"+row+"/"+mask, () => crop(wallSheet, mask*16, row*16));
    }
    function floor(skin, detail = null) {
        const row = wallStyles.length*(1+Object.keys(rules.wallVariations).length) + themes.indexOf(skin) +
            (Object.keys(rules.floorVariations).indexOf(detail)+1)*themes.length;
        return cached("f/"+row, () => crop(wallSheet, 0, row*16));
    }
    function station(code, mask, skin, frame = 0) {
        const column = mask & 14;  // A solid neighbor to the south selects full-tile artwork.
        const base = frames[code][0]+frame;
        const row = cabinetFrames[base]?.[skin] ?? base;
        if (column & 4) return cached([row,column].join("/"), () => crop(worktopSheet,column*16,row*16));
        return cached([row,column,skin].join("/"), () => {
            const out = canvas(16, 16);
            const ctx = out.getContext("2d");
            ctx.drawImage(worktopSheet,column*16,row*16,16,symbolHeight,0,0,16,symbolHeight);
            ctx.drawImage(worktopSheet,column*16,drawers[skin]*16,16,16-symbolHeight,0,symbolHeight,16,16-symbolHeight);
            return out.toDataURL();
        });
    }
    const ctx = chef.getContext("2d");
    const pixels = ctx.getImageData(0, 0, 16, 16);
    for (let p = 0; p < pixels.data.length; p += 4) {
        const shade = shades.get(pixels.data[p]);
        if (shade === undefined) pixels.data[p+3] = 0;
        else pixels.data.set(apron[shade], p);
    }
    ctx.putImageData(pixels, 0, 0);
    const icons = {fast_food: crop(menu, 0, 400, 32), food_truck: crop(menu, 32, 400, 32),
        lighthouse: crop(menu, 64, 144, 32), market: crop(menu, 96, 144, 32)};
    const dishes = {BURGER: crop(workshop, 64, 240), SIDE_SALAD: crop(workshop, 80, 240),
        HOT_PANINI: crop(workshop, 112, 240), WAFFLE: crop(workshop, 0, 256),
        SOUP: crop(quay, 80, 144), SALAD: crop(quay, 96, 144)};
    return {boards, wall, floor, station, icons, dishes, chef: crop(chef, 0, 0)};
}
