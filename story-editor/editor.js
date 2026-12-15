import {json, loadSprites} from "./sprites.js";
import {DraftStore} from "./drafts.js";
import {expandStory, issuesFor, isWorktop, levelWallSkin, nameIssue, neighborMask, paintCell, rowsFor, usesRestaurantPlan} from "./model.js";

const $ = id => document.getElementById(id);
const make = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
};
function button(cls, label, action) {
    const node = make("button", cls, label);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
}
function image(url) {
    const node = make("img");
    node.alt = "";
    node.src = url;
    node.draggable = false;
    return node;
}
function option(value, label) { return new Option(label, value); }
function labelled(label, control) {
    const node = make("label", "", label);
    control.setAttribute("aria-label", label);
    node.append(control);
    return node;
}
function notice(message = "") {
    $("notice").textContent = message;
    $("notice").hidden = !message;
}

const drafts = new DraftStore();
let pending = 0, saveFailed = false;
let rules, art, catalog, story, project, projectId, sourceId;
let r = 0, l = 0, group = "Kitchen", brush = ".", focusCell = 0;
let wallBrush = null;
const detailBrush = {"#": null, ".": null};
const cabinetSkin = () => stage().cabinetSkin ?? place().theme;
const floorSkin = () => stage().floorSkin ?? place().theme;
const undo = [], redo = [];
const place = () => story.restaurants[r];
const stage = () => place().levels[l];
const stages = () => story.restaurants.flatMap(p => p.levels);
const levelName = (s, i) => s.name?.en ?? "Level " + (i + 1);
const themeName = theme => catalog["restaurant." + rules.themes[theme].text].en.toLowerCase()
    .replace(/(^| )\p{L}/gu, letter => letter.toUpperCase());
const restaurantName = p => p.name?.en ?? themeName(p.theme);

function snapshot() { return JSON.stringify({story, r, l, sourceId}); }
function remember(before) {
    undo.push(before);
    if (undo.length > 60) undo.shift();
    redo.length = 0;
    notice();
}
function updateDraftStatus() {
    $("source-change").hidden = sourceId === projectId;
    try {
        $("restore-draft").hidden = !drafts.hasBackup();
        $("draft-conflict").hidden = !drafts.stale;
        $("open-latest").disabled = pending > 0 || saveFailed;
        if (drafts.stale && !pending && !saveFailed) $("saved").textContent = "Newer draft available";
        const copies = drafts.versions();
        $("draft-copies").hidden = !copies.length || drafts.stale;
        const list = $("copy-list"), selected = list.value;
        list.replaceChildren(...copies.map(({id, saved}) => option(id, new Date(saved).toLocaleString())));
        if (copies.some(c => c.id === selected)) list.value = selected;
    } catch { $("saved").textContent = "Local save unavailable"; }
}
async function persist(previous = null) {
    drafts.select(stage().slot);
    pending++;
    $("saved").textContent = "Saving…";
    $("open-latest").disabled = true;
    try {
        const shared = await drafts.save(JSON.parse(snapshot()), previous);
        saveFailed = false;
        pending--;
        updateDraftStatus();
        if (!pending) $("saved").textContent = shared ? "Saved locally" : "Separate copy saved";
    } catch {
        pending--;
        saveFailed = true;
        $("saved").textContent = "Local save unavailable";
        notice("Could not save locally. Export your campaign before leaving.");
    }
}
function historyButtons() {
    $("undo").disabled = !undo.length;
    $("redo").disabled = !redo.length;
}
function change(fn, backup = false) {
    const before = snapshot();
    fn();
    if (before !== snapshot()) { remember(before); persist(backup ? before : null); }
    render();
}
function restore(from, to) {
    if (!from.length) return;
    to.push(snapshot());
    ({story, r, l, sourceId} = JSON.parse(from.pop()));
    persist();
    notice();
    render();
}
function select(restaurant, level) {
    r = restaurant;
    l = level;
    drafts.select(stage().slot);
    notice();
    render();
}

function renderTree() {
    const tree = $("tree");
    tree.replaceChildren();
    story.restaurants.forEach((p, index) => {
        const row = button("restaurant-row", "", () => select(index, index === r ? l : 0));
        row.setAttribute("aria-expanded", String(index === r));
        row.append(image(art.icons[p.theme]), make("span", "", restaurantName(p)),
            make("span", "", index === r ? "⌄" : "›"));
        tree.append(row);
        if (index !== r) return;
        const list = make("div", "level-list");
        p.levels.forEach((s, j) => {
            const item = button("level-row" + (j === l ? " active" : ""), levelName(s, j), () => select(r, j));
            if (j === l) item.setAttribute("aria-current", "page");
            list.append(item);
        });
        const add = button("add-level", "＋ New level", () => details("newLevel"));
        add.disabled = stages().length >= rules.maxLevels;
        list.append(add);
        tree.append(list);
    });
    $("restaurant-count").textContent = story.restaurants.length;
    $("library-summary").textContent = `${story.restaurants.length} restaurants · ${stages().length} levels`;
    $("new-restaurant").disabled = stages().length >= rules.maxLevels;
}

function renderBoard(indices = null) {
    const rows = rowsFor(place(), stage(), rules);
    const native = usesRestaurantPlan(place(), stage(), rules);
    const defaultSkin = levelWallSkin(place(), stage(), rules);
    const cells = $("board").children;
    for (const i of indices ?? Array.from(cells).keys()) {
        const node = cells[i];
        const code = rows[Math.floor(i/10)][i%10];
        const skin = code === "#" ? (stage().wallSkins?.[i] ?? defaultSkin) : "original";
        let url;
        const detail = code === "#" ? stage().wallVariations?.[i] : stage().floorVariations?.[i];
        if (isWorktop(code)) url = art.station(code, neighborMask(rows,i), cabinetSkin());
        else if (code !== "#") url = art.floor(floorSkin(), detail);
        else if (native && skin === "original" && !detail) url = art.board(place().theme, i);
        else url = art.wall(skin,neighborMask(rows,i),detail);
        node.style.setProperty("--tile", `url("${url}")`);
        node.replaceChildren();
        if (code === "@") node.append(image(art.chef));
        const position = String.fromCharCode(65 + i%10) + (1 + Math.floor(i/10));
        node.title = `${position} · ${rules.tiles[code]}`;
        if (skin !== "original") node.title += " · " + themeName(skin);
        if (detail) node.title += " · " + (rules.wallVariations[detail] ?? rules.floorVariations[detail]);
        node.setAttribute("aria-label", node.title);
        node.tabIndex = focusCell === i ? 0 : -1;
    }
}

function selectedWallSkin() { return wallBrush ?? levelWallSkin(place(), stage(), rules); }

function renderPalette() {
    const skin = selectedWallSkin();
    const original = usesRestaurantPlan(place(), stage(), rules) && !detailBrush["#"] ?
        art.board(place().theme, 0) : art.wall("original",0,detailBrush["#"]);
    const field = brush === "#" ? "wallVariations" : "floorVariations";
    $("detail-options").hidden = group !== "Kitchen" || !(brush in detailBrush);
    if (!$("detail-options").hidden) {
        $("detail-brush").replaceChildren(option("", "Plain"),
            ...Object.entries(rules[field]).map(([value,label]) => option(value,label)));
        $("detail-brush").value = detailBrush[brush] ?? "";
    }
    $("brush-label").textContent = brush === "#" && skin !== "original" ? themeName(skin) + " wall" : rules.tiles[brush];
    $("wall-options").hidden = brush !== "#" || group !== "Kitchen";
    if (!$("wall-options").hidden) {
        $("wall-swatches").replaceChildren(...["original", ...Object.keys(rules.wallSkins)].map(value => {
            const name = value === "original" ? "Original" : themeName(value);
            const swatch = button("brush", "", () => {
                wallBrush = value;
                renderPalette();
                $("wall-swatches").querySelector('[aria-pressed="true"]').focus();
            });
            swatch.setAttribute("aria-pressed", String(value === skin));
            swatch.append(image(value === "original" ? original : art.wall(value,0,detailBrush["#"])), make("span", "", name));
            return swatch;
        }));
        $("all-walls").disabled = skin === levelWallSkin(place(), stage(), rules) && !stage().wallSkins;
    }
    $("groups").replaceChildren(...Object.keys(rules.groups).map(name => {
        const tab = button("", name, () => { group = name; renderPalette(); });
        tab.setAttribute("aria-pressed", String(group === name));
        return tab;
    }));
    $("palette").replaceChildren(...[...rules.groups[group]].map(code => {
        const item = button("brush", "", () => {
            brush = code;
            renderPalette();
            if (code === "#") $("palette").querySelector('[aria-controls="wall-options"]').focus();
        });
        item.setAttribute("aria-pressed", String(brush === code));
        if (code === "#") {
            item.title = "Choose a wall skin";
            item.setAttribute("aria-controls", "wall-options");
            item.setAttribute("aria-expanded", String(brush === "#"));
        }
        const preview = code === "#" ? (skin === "original" ? original : art.wall(skin,0,detailBrush["#"]))
            : isWorktop(code) ? art.station(code,0,cabinetSkin()) : art.floor(floorSkin(),detailBrush["."]);
        item.append(image(code === "@" ? art.chef : preview), make("span", "", rules.tiles[code]));
        return item;
    }));
}

function dishPicker(value) {
    const select = make("select", "ticket-select");
    for (const [code, recipe] of Object.entries(rules.recipes)) select.add(option(code, recipe.label));
    select.value = value;
    return select;
}
function renderTickets() {
    $("ticket-count").textContent = `${stage().orders.length} / 8`;
    $("add-ticket").disabled = stage().orders.length === 8;
    $("tickets").replaceChildren(...stage().orders.map((dish, i) => {
        const row = make("li", "ticket"), select = dishPicker(dish);
        select.setAttribute("aria-label", "Dish for ticket " + (i+1));
        select.onchange = () => change(() => { stage().orders[i] = select.value; });
        const edit = button("icon", "⋯", () => ticketDialog(i));
        edit.title = "Edit ticket " + (i+1);
        edit.setAttribute("aria-label", edit.title);
        row.append(make("span", "ticket-index", String(i+1).padStart(2, "0")), image(art.dishes[dish]), select, edit);
        return row;
    }));
}
function renderIssues() {
    const issues = issuesFor(place(), stage(), rules);
    $("problems").hidden = !issues.length;
    const list = make("ul");
    list.append(...issues.map(msg => make("li", "", msg)));
    $("problems").replaceChildren(make("strong", "", "Before exporting"), list);
}
function render() {
    renderTree();
    $("restaurant-settings").textContent = restaurantName(place());
    $("restaurant-settings").title = "Edit restaurant details";
    $("level-name").textContent = levelName(stage(), l);
    $("level-position").textContent = `Level ${l+1} of ${place().levels.length}`;
    for (const field of ["seconds","threeStars","twoStars"]) $(field).value = stage()[field] ?? "";
    for (const field of ["cabinetSkin","wallSkin","floorSkin"]) {
        const control = $(field);
        control.replaceChildren(option("", "Restaurant default · " + themeName(place().theme)),
            ...Object.keys(rules.themes).map(theme => option(theme, themeName(theme))));
        if (field === "wallSkin") control.add(option("original","Original scenery"));
        control.value = stage()[field] ?? "";
    }
    renderBoard();
    renderPalette();
    renderTickets();
    renderIssues();
    historyButtons();
}

let stroke, animation, refreshAll = false;
const dirty = new Set();
function markCell(i) {
    dirty.add(i);
    if (i%10) dirty.add(i-1);
    if (i%10 < 9) dirty.add(i+1);
    if (i >= 10) dirty.add(i-10);
    if (i < 60) dirty.add(i+10);
}
function flushStroke() {
    if (!animation) return;
    cancelAnimationFrame(animation);
    animation = null;
    renderBoard(refreshAll ? null : dirty);
    renderIssues();
    dirty.clear();
    refreshAll = false;
}
function draw(i) {
    const wasNative = usesRestaurantPlan(place(), stage(), rules);
    const old = rules.unique.includes(brush) ? rowsFor(place(), stage(), rules).join("").indexOf(brush) : -1;
    if (!paintCell(place(), stage(), rules, i, brush, wallBrush, detailBrush[brush] ?? null)) return;
    markCell(i);
    if (old >= 0) markCell(old);
    if (wasNative !== usesRestaurantPlan(place(), stage(), rules)) refreshAll = true;
    animation ??= requestAnimationFrame(flushStroke);
}
function finishStroke() {
    flushStroke();
    if (stroke !== undefined && stroke !== snapshot()) {
        remember(stroke);
        persist();
        historyButtons();
        renderPalette();
    }
    stroke = undefined;
}
function initBoard() {
    const board = $("board");
    document.querySelector(".ruler-x").append(...[..."ABCDEFGHIJ"].map(c => make("span", "", c)));
    document.querySelector(".ruler-y").append(...[..."1234567"].map(c => make("span", "", c)));
    for (let i = 0; i < 70; i++) {
        const cell = make("button", "cell");
        cell.dataset.cell = i;
        cell.onfocus = () => { board.children[focusCell].tabIndex = -1; focusCell = i; cell.tabIndex = 0; };
        cell.onclick = e => { if (!e.detail) change(() => paintCell(place(), stage(), rules, i, brush, wallBrush, detailBrush[brush] ?? null)); };
        board.append(cell);
    }
    board.onpointerdown = e => {
        const cell = e.target.closest(".cell");
        if (!cell || e.button !== 0 || !e.isPrimary) return;
        e.preventDefault();
        cell.focus({preventScroll: true});
        board.setPointerCapture(e.pointerId);
        stroke = snapshot();
        draw(Number(cell.dataset.cell));
    };
    board.onpointermove = e => {
        if (stroke === undefined || !e.isPrimary) return;
        const cell = document.elementFromPoint(e.clientX, e.clientY)?.closest(".cell");
        if (cell) draw(Number(cell.dataset.cell));
    };
    board.onlostpointercapture = board.onpointerup = board.onpointercancel = finishStroke;
    board.onkeydown = e => {
        const delta = {ArrowLeft:-1, ArrowRight:1, ArrowUp:-10, ArrowDown:10}[e.key];
        if (!delta) return;
        e.preventDefault();
        if ((delta === -1 && focusCell%10 === 0) || (delta === 1 && focusCell%10 === 9)) return;
        board.children[focusCell + delta]?.focus();
    };
}

function dialog(title, confirmText, contents, submit) {
    const error = make("p", "form-error");
    error.setAttribute("role", "alert");
    error.hidden = true;
    $("dialog-title").textContent = title;
    $("confirm").textContent = confirmText;
    $("dialog-body").replaceChildren(...contents, error);
    $("dialog-form").onsubmit = e => {
        e.preventDefault();
        try {
            submit();
            $("dialog").close();
        } catch (err) {
            error.textContent = err.message;
            error.hidden = false;
        }
    };
    if (!$("dialog").open) $("dialog").showModal();
    $("dialog-body").querySelector("input,select")?.focus();
}
function positionPicker(count, current) {
    const select = make("select");
    for (let i = 0; i < count; i++) select.add(option(i, String(i + 1)));
    select.value = current;
    return select;
}
function move(items, from, to) {
    items.splice(to, 0, items.splice(from, 1)[0]);
}
function ticketDialog(i) {
    const adding = i === undefined;
    const picker = dishPicker(adding ? rules.themes[place().theme].orders[0] : stage().orders[i]);
    const fields = [labelled("Dish", picker)];
    let position;
    if (!adding) {
        position = positionPicker(stage().orders.length, i);
        fields.push(labelled("Queue position", position), button("", "Remove ticket", () => {
            change(() => stage().orders.splice(i, 1));
            $("dialog").close();
        }));
    }
    dialog(adding ? "Add ticket" : "Ticket " + (i+1), adding ? "Add ticket" : "Save ticket", fields, () => change(() => {
        if (adding) stage().orders.push(picker.value);
        else { stage().orders[i] = picker.value; move(stage().orders, i, Number(position.value)); }
    }));
}

function freshLevel(theme) {
    const used = new Set(stages().map(s => s.slot));
    let slot = 0;
    while (used.has(slot)) slot++;
    if (slot >= rules.maxLevels) throw new Error(`The cartridge holds ${rules.maxLevels} levels.`);
    return {slot, seconds:120, threeStars:80, twoStars:100, orders:[...rules.themes[theme].orders]};
}
function details(kind) {
    const creating = kind.startsWith("new");
    const restaurant = kind === "restaurant" || kind === "newRestaurant";
    const current = restaurant ? place() : stage();
    const noun = restaurant ? "restaurant" : "level";
    const en = make("input"), fr = make("input");
    en.maxLength = fr.maxLength = 12;
    if (!creating && current.name) { en.value = current.name.en; fr.value = current.name.fr; }
    en.placeholder = restaurant ? (creating ? "Restaurant name" : themeName(place().theme)) :
        "Level " + (creating ? place().levels.length + 1 : l + 1);
    en.required = kind === "newRestaurant";
    fr.placeholder = "Use default or English name";
    const fields = [labelled("English name", en), labelled("French name", fr)];
    let template, position;
    if (kind === "newRestaurant") {
        template = make("select");
        for (const theme of Object.keys(rules.themes)) template.add(option(theme, themeName(theme)));
        fields.push(labelled("Kitchen template", template), make("p", "hint", "Your restaurant starts with one editable level."));
    } else if (kind === "newLevel") {
        template = make("select");
        template.add(option("theme", restaurantName(place()) + " template"));
        template.add(option("copy", "Copy current level"));
        template.add(option("blank", "Blank kitchen"));
        fields.push(labelled("Starting layout and service", template));
    } else {
        const items = restaurant ? story.restaurants : place().levels;
        position = positionPicker(items.length, restaurant ? r : l);
        fields.push(labelled(restaurant ? "Campaign position" : "Level position", position));
        if (items.length > 1) fields.push(button("", "Delete " + noun, () => {
            const label = restaurant ? restaurantName(place()) : levelName(stage(), l);
            dialog("Delete " + label + "?", "Delete " + noun, [make("p", "", restaurant ?
                "This removes the restaurant and all its levels from this campaign." : "This removes the level from this restaurant.")],
                () => change(() => {
                    if (restaurant) { story.restaurants.splice(r, 1); r = Math.min(r, story.restaurants.length - 1); l = 0; }
                    else { place().levels.splice(l, 1); l = Math.min(l, place().levels.length - 1); }
                }));
        }));
    }
    dialog((creating ? "New " : "Edit ") + noun, creating ? "Create " + noun : "Save changes", fields, () => {
        const english = en.value.trim(), french = fr.value.trim();
        if (french && !english) throw new Error("Enter an English name for this translation.");
        const name = english ? {en: english, fr: french || english} : null;
        if (name) for (const value of Object.values(name)) {
            const issue = nameIssue(value);
            if (issue) throw new Error(issue);
        }
        change(() => {
            let target = current;
            if (kind === "newRestaurant") {
                target = {theme: template.value, levels:[freshLevel(template.value)]};
                story.restaurants.push(target);
                r = story.restaurants.length - 1;
                l = 0;
            } else if (kind === "newLevel") {
                target = freshLevel(place().theme);
                if (template.value === "copy") target = {...structuredClone(stage()), slot:target.slot};
                if (template.value === "blank") {
                    target.layout = Array(7).fill("..........");
                    target.layout[3] = "....@.....";
                    target.orders = [];
                }
                place().levels.push(target);
                l = place().levels.length - 1;
            } else if (restaurant) {
                move(story.restaurants, r, Number(position.value));
                r = Number(position.value);
            } else {
                move(place().levels, l, Number(position.value));
                l = Number(position.value);
            }
            if (name) target.name = name;
            else delete target.name;
        });
    });
}

function firstIssue(data) {
    for (const [ri, p] of data.restaurants.entries()) for (const [li, s] of p.levels.entries()) {
        const issues = issuesFor(p, s, rules);
        if (issues.length) return {ri, li, message: `${restaurantName(p)} / ${levelName(s, li)} — ${issues[0]}`};
    }
}
function exportStory() {
    const issue = firstIssue(story);
    if (issue) {
        select(issue.ri, issue.li);
        notice("Export needs a correction. " + issue.message);
        return;
    }
    const url = URL.createObjectURL(new Blob([JSON.stringify(story, null, 2) + "\n"], {type:"application/json"}));
    const a = make("a");
    a.href = url;
    a.download = "story.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    notice("Exported story.json. Import it here to edit again, or pass it to the ROM build with --story.");
}
async function importFile(e) {
    const file = e.target.files[0];
    if (!file) return;
    try {
        const data = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
        expandStory(data, rules);
        const issue = firstIssue(data);
        if (issue) throw new Error(issue.message);
        const count = data.restaurants.reduce((sum, p) => sum + p.levels.length, 0);
        dialog("Import campaign?", "Import campaign", [make("p", "",
            `${file.name} contains ${data.restaurants.length} restaurants and ${count} levels. Importing replaces the open campaign. Undo restores it.`)],
            () => change(() => { story = data; r = l = 0; wallBrush = null; }));
    } catch (err) { notice("Import failed. " + err.message); }
    finally { e.target.value = ""; }
}
async function start() {
    [rules, story, catalog] = await Promise.all([json("kitchens.json"), json("story.json"), json("../textes.json")]);
    const bytes = new TextEncoder().encode(JSON.stringify([story, rules]));
    projectId = sourceId = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
        n => n.toString(16).padStart(2, "0")).join("");
    project = structuredClone(expandStory(story, rules));
    art = await loadSprites(rules);
    let saved = false;
    try {
        const draft = await drafts.open();
        if (draft) {
            expandStory(draft.story, rules);
            sourceId = draft.sourceId ?? null;
            story = draft.story;
            r = Number.isInteger(draft.r) && story.restaurants[draft.r] ? draft.r : 0;
            l = Number.isInteger(draft.l) && place().levels[draft.l] ? draft.l : 0;
            saved = true;
        }
        const slot = drafts.selected();
        story.restaurants.forEach((restaurant, index) => {
            const level = restaurant.levels.findIndex(item => String(item.slot) === slot);
            if (level >= 0) { r = index; l = level; }
        });
    } catch { notice("The local draft could not be opened. Loaded the project campaign."); }
    $("saved").textContent = saved ? "Local draft" : "Project campaign";
    window.addEventListener("storage", updateDraftStatus);
    window.addEventListener("beforeunload", e => {
        if (pending || saveFailed) { e.preventDefault(); e.returnValue = ""; }
    });
    $("open-latest").onclick = () => location.reload();
    $("keep").onclick = () => { sourceId = projectId; persist(); };
    $("reload-project").onclick = () => {
        change(() => {
            story = structuredClone(project);
            sourceId = projectId;
            r = l = 0;
            wallBrush = null;
        }, true);
    };
    function restoreDraft(id) {
        try {
            const draft = drafts.read(id);
            expandStory(draft.story, rules);
            change(() => {
                ({story, r = 0, l = 0, sourceId} = draft);
                wallBrush = null;
            }, Boolean(id));
        } catch { notice("This backup could not be opened."); }
    }
    $("restore-draft").onclick = () => restoreDraft();
    $("restore-copy").onclick = () => restoreDraft($("copy-list").value);
    updateDraftStatus();
    $("brand-chef").src = art.chef;
    $("export").disabled = $("import").disabled = false;
    $("export").onclick = exportStory;
    $("import").onclick = () => $("file").click();
    $("file").onchange = importFile;
    $("new-restaurant").onclick = () => details("newRestaurant");
    $("restaurant-settings").onclick = () => details("restaurant");
    $("edit-level").onclick = () => details("level");
    $("cancel").onclick = $("dialog-close").onclick = () => $("dialog").close();
    $("add-ticket").onclick = () => ticketDialog();
    $("detail-brush").onchange = e => { detailBrush[brush] = e.target.value || null; renderPalette(); };
    for (const field of ["cabinetSkin","wallSkin","floorSkin"]) {
        $(field).onchange = e => change(() => {
            if (e.target.value) stage()[field] = e.target.value;
            else delete stage()[field];
            if (field === "wallSkin") wallBrush = null;
        });
    }
    $("all-walls").onclick = () => change(() => {
        if (wallBrush !== null) stage().wallSkin = wallBrush;
        delete stage().wallSkins;
        wallBrush = null;
    });
    $("undo").onclick = () => restore(undo, redo);
    $("redo").onclick = () => restore(redo, undo);
    $("grid-toggle").onclick = () => {
        $("grid-toggle").setAttribute("aria-pressed", String($("board").classList.toggle("show-grid")));
    };
    for (const field of ["seconds","threeStars","twoStars"]) {
        const input = $(field);
        let before;
        input.onfocus = () => { before = snapshot(); };
        input.oninput = () => {
            if (before) { remember(before); before = null; }
            stage()[field] = input.value === "" ? null : Number(input.value);
            persist();
            renderIssues();
            historyButtons();
        };
    }
    document.addEventListener("keydown", e => {
        if (!(e.ctrlKey || e.metaKey) || e.altKey || $("dialog").open || e.target.matches("input,select,textarea")) return;
        if (e.key.toLowerCase() === "z" || e.key.toLowerCase() === "y") {
            e.preventDefault();
            if (e.shiftKey || e.key.toLowerCase() === "y") restore(redo, undo);
            else restore(undo, redo);
        }
    });
    initBoard();
    render();
    $("workspace").hidden = false;
}
start().catch(err => { $("saved").textContent = "Load failed"; notice("Could not open the editor. " + err.message); });
