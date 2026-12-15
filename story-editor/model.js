export function rowsFor(place, stage, rules) {
    return stage.layout ?? rules.plans[rules.themes[place.theme].plan];
}

export function usesRestaurantPlan(place, stage, rules) {
    const plan = rules.plans[rules.themes[place.theme].plan];
    return !stage.layout || stage.layout.every((row, i) => row === plan[i]);
}

export function levelWallSkin(place, stage, rules) {
    return stage.wallSkin ?? place.theme;
}

export const isWorktop = code => code >= "A" && code <= "Z";
const isSolid = code => code === "#" || isWorktop(code);

// Both atlases use N/E/S/W in bits 0..3. Missing neighbors leave an exposed edge.
export function neighborMask(rows, index) {
    const x = index % 10, y = Math.floor(index / 10);
    return (isSolid(rows[y-1]?.[x]) ? 1 : 0) | (isSolid(rows[y][x+1]) ? 2 : 0) |
        (isSolid(rows[y+1]?.[x]) ? 4 : 0) | (isSolid(rows[y][x-1]) ? 8 : 0);
}

function checkWallSkins(place, stage, rules) {
    const known = skin => typeof skin === "string" && (skin === "original" || Object.hasOwn(rules.wallSkins, skin));
    if ("wallSkin" in stage && !known(stage.wallSkin)) throw new Error("Unknown level wall skin.");
    if (!("wallSkins" in stage)) return;
    if (!stage.wallSkins || typeof stage.wallSkins !== "object" || Array.isArray(stage.wallSkins))
        throw new Error("Expected wall skins keyed by cell number.");
    const cells = rowsFor(place, stage, rules).join("");
    for (const [index, skin] of Object.entries(stage.wallSkins)) {
        if (!/^(0|[1-9]\d?)$/.test(index) || cells[Number(index)] !== "#" || !known(skin))
            throw new Error(`Invalid wall skin at cell ${index}.`);
    }
}

function checkAppearance(place, stage, rules) {
    for (const field of ["cabinetSkin", "floorSkin"]) {
        if (field in stage && (typeof stage[field] !== "string" || !Object.hasOwn(rules.themes, stage[field])))
            throw new Error("Unknown level " + field + ".");
    }
    const cells = rowsFor(place, stage, rules).join("");
    for (const [field, targets] of [["wallVariations", "#"], ["floorVariations", ".@"]]) {
        if (!(field in stage)) continue;
        const values = stage[field];
        if (!values || typeof values !== "object" || Array.isArray(values))
            throw new Error("Expected " + field + " keyed by cell number.");
        for (const [cell, detail] of Object.entries(values)) {
            if (!/^(0|[1-9]\d?)$/.test(cell) || !targets.includes(cells[cell]) ||
                typeof detail !== "string" || !Object.hasOwn(rules[field], detail))
                throw new Error("Invalid " + field + " at cell " + cell + ".");
        }
    }
}

export function nameIssue(name) {
    if (typeof name !== "string" || !name.trim() || name.toUpperCase().length > 12 ||
        !/^[A-Z0-9 /:ÉÈÀÂÔ-]+$/.test(name.toUpperCase())) {
        return "Use 1–12 letters, numbers, spaces or menu punctuation ( / : - ).";
    }
    return "";
}

function checkNames(entry) {
    if (!Object.hasOwn(entry, "name")) return;
    for (const lang of ["en", "fr"]) {
        const error = nameIssue(entry.name?.[lang]);
        if (error) throw new Error(`Invalid ${lang.toUpperCase()} name. ${error}`);
    }
}

// Expand once at the file boundary. Editing one level cannot mutate another
// level's inherited map. Exports remain standalone version 1 campaigns.
export function expandStory(data, rules) {
    const fields = ["layout","cabinetSkin","wallSkin","floorSkin","wallSkins","wallVariations","floorVariations"];
    if (Array.isArray(data?.restaurants)) for (const place of data.restaurants) {
        if (!Array.isArray(place?.levels)) continue;
        for (const key of fields) {
            if (!Object.hasOwn(place, key)) continue;
            for (const level of place.levels) {
                if (level && !Object.hasOwn(level, key)) level[key] = structuredClone(place[key]);
            }
            delete place[key];
        }
    }
    checkStructure(data, rules);
    return data;
}

// Drafts may have unfinished kitchens. Reject malformed files before adopting any of their data.
export function checkStructure(story, rules) {
    if (story?.version !== 1 || !Array.isArray(story.restaurants) || !story.restaurants.length)
        throw new Error("Expected a version 1 Story campaign with at least one restaurant.");
    for (const field of ["wallVariations","floorVariations"]) {
        const ids = rules.variationIds[field];
        const codes = Object.keys(rules[field]).map(name => ids[name]).sort();
        if (codes.length > 3 || codes.length !== Object.keys(ids).length || codes.some((n, i) => n !== i+1))
            throw new Error("Invalid two-bit IDs for " + field);
    }
    const slots = new Set();
    for (const place of story.restaurants) {
        if (!place || typeof place.theme !== "string" || !Object.hasOwn(rules.themes, place.theme) || !Array.isArray(place.levels) || !place.levels.length)
            throw new Error("Each restaurant needs a known kitchen theme and at least one level.");
        checkNames(place);
        for (const stage of place.levels) {
            if (!stage || !Number.isInteger(stage.slot) || stage.slot < 0 ||
                stage.slot >= rules.maxLevels || slots.has(stage.slot)) throw new Error("Invalid or duplicate level save slot.");
            slots.add(stage.slot);
            checkNames(stage);
            if (["seconds", "threeStars", "twoStars"].some(k => !(Object.hasOwn(stage, k) &&
                (stage[k] === null || typeof stage[k] === "number")))) throw new Error("Invalid service times.");
            if (!Array.isArray(stage.orders) || stage.orders.length > 8 ||
                stage.orders.some(code => typeof code !== "string" || !Object.hasOwn(rules.recipes, code))) throw new Error("Invalid ticket queue.");
            if ("layout" in stage && (!Array.isArray(stage.layout) || stage.layout.length !== 7 ||
                stage.layout.some(row => typeof row !== "string" || row.length !== 10 ||
                    [...row].some(c => !Object.hasOwn(rules.tiles, c))))) throw new Error("Invalid 10 × 7 kitchen layout.");
            checkWallSkins(place, stage, rules);
            checkAppearance(place, stage, rules);
        }
    }
}

export function issuesFor(place, stage, rules) {
    const issues = [];
    if ([stage.seconds, stage.threeStars, stage.twoStars].some(n => !Number.isInteger(n) || n < 1 || n > 255))
        issues.push("Enter whole times from 1 to 255 seconds.");
    else if (stage.threeStars > stage.twoStars || stage.twoStars > stage.seconds)
        issues.push("Set the three-star time at or below two stars, and both within the time limit.");
    if (!stage.orders.length) issues.push("Add at least one ticket.");
    const cells = rowsFor(place, stage, rules).join("");
    const start = cells.indexOf("@");
    if (start < 0) return [...issues, "Place a chef start."];
    for (const code of rules.unique) {
        if (cells.indexOf(code) !== cells.lastIndexOf(code))
            issues.push(`Keep only one ${rules.tiles[code].toLowerCase()}.`);
    }
    const walk = [start], seen = new Set([start]);
    for (const pos of walk) {
        const x = pos%10, y = Math.floor(pos/10);
        for (const [nx, ny] of [[x-1,y],[x+1,y],[x,y-1],[x,y+1]]) {
            const neighbor = ny*10 + nx;
            if (nx < 0 || nx >= 10 || ny < 0 || ny >= 7 || seen.has(neighbor)) continue;
            seen.add(neighbor);
            if (cells[neighbor] === ".") walk.push(neighbor);
        }
    }
    const reachable = new Set([...seen].map(i => cells[i]));
    const required = new Set("G" + stage.orders.map(d => rules.recipes[d].needs).join(""));
    for (const code of required) {
        if (!reachable.has(code)) issues.push(`${rules.tiles[code]} — ${cells.includes(code) ? "clear a path from the chef" : "place this tile"}.`);
    }
    return issues;
}

function setCellValue(stage, key, index, value) {
    if ((stage[key]?.[index] ?? null) === value) return false;
    if (value !== null) {
        stage[key] ??= {};
        stage[key][index] = value;
    } else {
        delete stage[key][index];
        if (!Object.keys(stage[key]).length) delete stage[key];
    }
    return true;
}

export function paintCell(place, stage, rules, index, brush, skin = null, variation = null) {
    const cells = [...rowsFor(place, stage, rules).join("")];
    const previous = cells[index];
    const changedTile = previous !== brush;
    if (changedTile) {
        if (rules.unique.includes(brush)) {
            const old = cells.indexOf(brush);
            if (old >= 0) cells[old] = ".";
        }
        cells[index] = brush;
        const plan = rules.plans[rules.themes[place.theme].plan];
        if (cells.join("") === plan.join("")) delete stage.layout;
        else stage.layout = cells.join("").match(/.{10}/g);
    }
    const wall = brush === "#";
    const defaultSkin = levelWallSkin(place, stage, rules);
    const changedSkin = setCellValue(stage, "wallSkins", index, wall && skin !== defaultSkin ? skin : null);
    const changedWall = setCellValue(stage, "wallVariations", index, wall ? variation : null);
    // Moving the start marker preserves the floor finish under both chef positions.
    const changedFloor = brush !== "@" && setCellValue(stage, "floorVariations", index, brush === "." ? variation : null);
    return changedTile || changedSkin || changedWall || changedFloor;
}
