import {downloadJSON} from "../download.js";

const $ = id => document.getElementById(id);
const hosted = document.body.hasAttribute("data-static");
let cleanStatus = hosted ? "Project artwork" : "All changes saved";
const supplies = {Equipment: "Equipment", Supplies: "Supplies", Kitchen: "Service fixtures"};
const cook = ["Idle", "Cooking 1", "Cooking 2", "Ready 1", "Ready 2", "Burnt"];
const shelf = ["Empty", "Soup", "Garden salad", "Burger", "Lettuce salad", "Panini", "Waffle"];
const stages = {
  M: cook, H: cook, W: cook, R: [...cook, "Burn warning 1", "Burn warning 2"],
  I: shelf, J: shelf, U: ["Idle", "Open bun", "With steak", "With tomato", "Complete"],
  S: ["Bare counter", "Plate", "Tomato", "Cucumber", "Garden salad", "Lettuce", "Lettuce salad"],
  V: ["Idle", "Mix added", "Mixing 1", "Mixing 2", "Batter ready"],
  D: ["Idle", "Whole tomato", "Chopping tomato 1", "Chopping tomato 2", "Cut tomato",
    "Whole cucumber", "Chopping cucumber 1", "Chopping cucumber 2", "Cut cucumber"],
};
const shadeNames = ["Ink", "Shadow", "Midtone", "Highlight"];
const libraryButtons = new Map();
const histories = new Map();
const historyLimit = 200;
const retained = new Set();
let catalog, saved, edits;
let code = "R", stage = 0, view = "compact", shade = 0, tool = "pencil";
let stroke = null, busy = false, focusPixel = [0, 0];

const frame = () => catalog.fixtures[code].frames[stage];
const key = (c = code, s = stage, v = view) => [c, s, v].join(".");
const rowsFor = (c = code, s = stage, v = view) => edits[key(c, s, v)] ?? catalog.fixtures[c].frames[s][v];
const same = (a, b) => a === b || (a != null && b != null && a.join("") === b.join(""));
const dirtyKeys = () => [...new Set([...Object.keys(saved), ...Object.keys(edits)])].filter(k => !same(saved[k], edits[k]));
const label = (c, s) => stages[c]?.[s] ?? (s ? "Frame " + (s + 1) : "Idle");
const finish = () => catalog.cabinets[$("skin").value];
const surfaceColors = art => art.finishes?.[$("skin").value] ?? art.palette ?? finish();

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function history() {
  if (!histories.has(key())) histories.set(key(), {undo: [], redo: []});
  return histories.get(key());
}

function assign(rows) {
  if (same(rows, frame()[view])) delete edits[key()];
  else edits[key()] = rows;
}

function remember(before) {
  if (same(before, rowsFor())) return;
  const h = history();
  discard(h.redo);
  push(h.undo, before);
}

function discard(stack) {
  for (const entry of stack) retained.delete(entry);
  stack.length = 0;
}

// Both stacks of every drawing share one budget. The oldest entry is
// always at the bottom of its stack, including after undo or redo.
function push(stack, rows) {
  const entry = {stack, rows};
  stack.push(entry);
  retained.add(entry);
  if (retained.size > historyLimit) {
    const oldest = retained.values().next().value;
    retained.delete(oldest.stack.shift());
  }
}

function step(direction) {
  const h = history();
  if (!h[direction].length) return;
  const entry = h[direction].pop();
  retained.delete(entry);
  push(h[direction === "undo" ? "redo" : "undo"], rowsFor());
  assign(entry.rows);
  refresh();
}

function draw(canvas, c, s, v, composite = false, sides = 0) {
  const art = catalog.fixtures[c].frames[s];
  const rows = rowsFor(c, s, v);
  const height = composite ? 16 : rows.length;
  if (canvas.height !== height) canvas.height = height;
  const ctx = canvas.getContext("2d");
  for (let y = 0; y < height; y++) {
    const drawer = y >= rows.length;
    const colors = drawer ? finish() : surfaceColors(art);
    for (let x = 0; x < 16; x++) {
      const edge = composite && ((x === 0 && !(sides & 8)) || (x === 15 && !(sides & 2)));
      const pixel = drawer ? catalog.drawers[y - rows.length][x] : rows[y][x];
      ctx.fillStyle = "#" + colors[edge ? 0 : pixel];
      ctx.fillRect(x, y, 1, 1);
    }
  }
}

function thumb() {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 16;
  canvas.setAttribute("aria-hidden", "true");
  return canvas;
}

function updatePixels() {
  draw($("drawing"), code, stage, view);
  const sides = Number($("edges").value);
  for (const id of ["preview", "native"]) draw($(id), code, stage, view, true, sides);
}

function setPressed(button, value) {
  button.setAttribute("aria-pressed", String(value));
}

function select(c, s, v) {
  if (stroke) endStroke({pointerId: stroke.id});
  code = c;
  stage = s;
  view = v;
  focusPixel = [0, 0];
  hideCursor();
  buildFrames();
  refresh();
}

function buildLibrary() {
  const library = $("library");
  library.replaceChildren();
  libraryButtons.clear();
  for (const [group, title] of Object.entries(supplies)) {
    if ($("group").value && $("group").value !== group) continue;
    const heading = document.createElement("h3");
    heading.textContent = title;
    library.append(heading);
    for (const [c, item] of Object.entries(catalog.fixtures)) {
      if (item.group !== group) continue;
      const button = document.createElement("button");
      button.className = "asset";
      button.dataset.code = c;
      const name = document.createElement("span");
      name.textContent = item.name;
      const letter = document.createElement("small");
      letter.textContent = c;
      button.append(thumb(), name, letter);
      button.onclick = () => select(c, 0, view);
      library.append(button);
      libraryButtons.set(c, button);
    }
  }
}

function buildFrames() {
  const strip = $("frames");
  const item = catalog.fixtures[code];
  if (strip.dataset.code === code) return;
  strip.dataset.code = code;
  strip.replaceChildren();
  item.frames.forEach((_, i) => {
    const button = document.createElement("button");
    button.title = button.ariaLabel = label(code, i);
    button.append(thumb(), String(i + 1).padStart(2, "0"));
    button.onclick = () => select(code, i, view);
    strip.append(button);
  });
}

function updateBrush() {
  const colors = surfaceColors(frame());
  for (const [i, button] of [...$("swatches").children].entries()) {
    button.firstChild.style.background = "#" + colors[i];
    setPressed(button, i === shade);
  }
  $("palette-note").textContent = frame().palette
    ? "Keys 1–4 select a shade." : "Surface colors follow the cabinet style.";
  for (const button of $("brushes").children) setPressed(button, tool === button.dataset.tool);
}

function refresh() {
  const item = catalog.fixtures[code];
  $("category").textContent = supplies[item.group] + " / " + code;
  $("name").textContent = item.name;
  for (const b of $("views").children) setPressed(b, b.dataset.view === view);
  $("stage-name").textContent = label(code, stage);
  $("frame-count").textContent = (stage + 1) + " / " + item.frames.length;
  $("dimension").textContent = "16 × " + rowsFor().length + " px";
  $("surface").style.setProperty("--row-height", (100 / rowsFor().length) + "%");
  $("skin").disabled = view === "full" && frame().palette !== null;
  $("restore").disabled = same(rowsFor(), frame()[view]);
  $("undo").disabled = !history().undo.length;
  $("redo").disabled = !history().redo.length;
  for (const [c, button] of libraryButtons) {
    setPressed(button, c === code);
    draw(button.firstChild, c, 0, "full", true);
  }
  [...$("frames").children].forEach((button, s) => {
    setPressed(button, s === stage);
    draw(button.firstChild, code, s, view, true, Number($("edges").value));
  });
  const count = dirtyKeys().length;
  $("save-state").textContent = count ? count + " unsaved drawing" + (count === 1 ? "" : "s") : cleanStatus;
  $("save").disabled = (!hosted && !count) || busy;
  updateBrush();
  updatePixels();
}

function paint(points) {
  const rows = rowsFor().slice();
  for (const [x, y] of points) {
    rows[y] = rows[y].slice(0, x) + shade + rows[y].slice(x + 1);
  }
  assign(rows);
  updatePixels();
}

function flood(x, y) {
  const rows = rowsFor();
  const target = rows[y][x];
  if (target === String(shade)) return;
  const todo = [[x, y]], seen = new Set(), area = [];
  while (todo.length) {
    const [px, py] = todo.pop();
    const index = py * 16 + px;
    if (px < 0 || px >= 16 || py < 0 || py >= rows.length || seen.has(index)) continue;
    seen.add(index);
    if (rows[py][px] !== target) continue;
    area.push([px, py]);
    todo.push([px - 1, py], [px + 1, py], [px, py - 1], [px, py + 1]);
  }
  paint(area);
}

function dab(x, y) {
  if (tool === "fill") flood(x, y);
  else if (tool === "pick") {
    shade = Number(rowsFor()[y][x]);
    tool = "pencil";
    updateBrush();
  } else paint([[x, y]]);
}

function coords(e) {
  const box = $("drawing").getBoundingClientRect();
  const x = Math.floor((e.clientX - box.left) * 16 / box.width);
  const y = Math.floor((e.clientY - box.top) * rowsFor().length / box.height);
  return x >= 0 && x < 16 && y >= 0 && y < rowsFor().length ? [x, y] : null;
}

function cursorAt([x, y]) {
  focusPixel = [x, y];
  const cursor = $("cursor");
  cursor.style.left = (x * 100 / 16) + "%";
  cursor.style.top = (y * 100 / rowsFor().length) + "%";
  cursor.hidden = false;
  $("position").textContent = (x + 1) + ", " + (y + 1);
}

function hideCursor() {
  $("cursor").hidden = true;
  $("position").textContent = "";
}

function move(e) {
  if (stroke && stroke.id !== e.pointerId) return;
  const point = coords(e);
  if (!point) {
    hideCursor();
    if (stroke) stroke.last = null;
    return;
  }
  cursorAt(point);
  if (!stroke || !stroke.drag) return;
  const [x, y] = stroke.last || point;
  const dx = point[0] - x, dy = point[1] - y;
  const steps = Math.max(1, Math.abs(dx), Math.abs(dy));
  const line = [];
  for (let i = 1; i <= steps; i++) line.push([x + Math.round(dx * i / steps), y + Math.round(dy * i / steps)]);
  paint(line);
  stroke.last = point;
}

function endStroke(e) {
  if (!stroke || stroke.id !== e.pointerId) return;
  remember(stroke.before);
  stroke = null;
  refresh();
}

async function importDrawings() {
  const file = $("file").files[0];
  if (!file) return;
  try {
    const drawings = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
    if (!drawings || typeof drawings !== "object" || Array.isArray(drawings)) {
      throw new Error("Choose a fixture-overrides.json file.");
    }
    for (const [id, rows] of Object.entries(drawings)) {
      const [c, s, v] = id.split(".");
      if (!/^[A-Z]\.\d+\.(compact|full)$/.test(id) || !catalog.fixtures[c]?.frames[s] ||
          !Array.isArray(rows) || rows.length !== catalog.fixtures[c].frames[s][v].length ||
          !rows.every(row => typeof row === "string" && /^[0-3]{16}$/.test(row))) {
        throw new Error("Invalid drawing " + id);
      }
    }
    if (dirtyKeys().length && !confirm("Replace all unsaved drawings with this file?")) return;
    histories.clear();
    retained.clear();
    saved = drawings;
    edits = {...saved};
    cleanStatus = "Imported artwork";
    showError("");
    refresh();
  } catch (error) {
    showError("Import failed. " + error.message);
  } finally {
    $("file").value = "";
  }
}

async function save() {
  if (busy || stroke) return;
  if (hosted) {
    downloadJSON("fixture-overrides.json", edits);
    saved = {...edits};
    cleanStatus = "Exported artwork";
    showError("");
    refresh();
    return;
  }
  const keys = dirtyKeys();
  if (!keys.length) return;
  busy = true;
  $("workspace").inert = true;
  $("save").disabled = true;
  $("save-state").textContent = "Saving…";
  showError("");
  try {
    const changes = Object.fromEntries(keys.map(k => [k, {before: saved[k] ?? null, after: edits[k] ?? null}]));
    const response = await fetch("/api/fixtures", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(changes)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    for (const k of histories.keys()) {
      if (!same(edits[k], result.overrides[k])) {
        const h = histories.get(k);
        discard(h.undo);
        discard(h.redo);
        histories.delete(k);
      }
    }
    saved = result.overrides;
    edits = {...saved};
  } catch (e) {
    showError("Could not save your drawings. " + e.message);
  } finally {
    busy = false;
    $("workspace").inert = false;
    refresh();
  }
}

function bindControls() {
  $("skin").onchange = $("edges").onchange = refresh;
  $("group").onchange = () => {
    buildLibrary();
    if (!libraryButtons.has(code)) select(libraryButtons.keys().next().value, 0, view);
    else refresh();
  };
  for (const button of $("views").children) button.onclick = () => select(code, stage, button.dataset.view);
  for (const button of $("brushes").children) button.onclick = () => { tool = button.dataset.tool; updateBrush(); };
  $("undo").onclick = () => step("undo");
  $("redo").onclick = () => step("redo");
  $("restore").onclick = () => {
    const before = rowsFor();
    assign(frame()[view]);
    remember(before);
    refresh();
  };
  $("grid").onchange = () => $("surface").classList.toggle("grid", $("grid").checked);
  $("save").onclick = save;
  const drawing = $("drawing");
  drawing.onpointerdown = e => {
    if (e.button !== 0 || stroke) return;
    const point = coords(e);
    if (!point) return;
    drawing.focus({preventScroll: true});
    drawing.setPointerCapture(e.pointerId);
    stroke = {id: e.pointerId, before: rowsFor(), last: point, drag: tool === "pencil"};
    cursorAt(point);
    dab(...point);
  };
  drawing.onpointermove = move;
  drawing.onpointerup = e => { if (stroke?.drag) move(e); endStroke(e); };
  drawing.onpointercancel = drawing.onlostpointercapture = endStroke;
  drawing.onpointerleave = drawing.onblur = hideCursor;
  drawing.onkeydown = e => {
    if (stroke || e.ctrlKey || e.metaKey || e.altKey) return;
    const [x, y] = focusPixel;
    const arrows = {ArrowLeft: [x - 1, y], ArrowRight: [x + 1, y], ArrowUp: [x, y - 1], ArrowDown: [x, y + 1]};
    if (arrows[e.key]) {
      e.preventDefault();
      cursorAt([Math.max(0, Math.min(15, arrows[e.key][0])), Math.max(0, Math.min(rowsFor().length - 1, arrows[e.key][1]))]);
    } else if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      const before = rowsFor();
      dab(x, y);
      remember(before);
      refresh();
      cursorAt(focusPixel);
    }
  };
  document.addEventListener("keydown", e => {
    if (busy || stroke) return;
    const letter = e.key.toLowerCase();
    if (e.ctrlKey || e.metaKey) {
      if (!["s", "z", "y"].includes(letter)) return;
      e.preventDefault();
      if (letter === "s") save();
      else step(letter === "y" || e.shiftKey ? "redo" : "undo");
    } else if (!e.altKey && !e.target.matches("input, select")) {
      if ("1234".includes(letter) && letter.length === 1) $("swatches").children[Number(letter) - 1].click();
      else if (["p", "f", "i"].includes(letter)) {
        tool = {p: "pencil", f: "fill", i: "pick"}[letter];
        updateBrush();
      }
    }
  });
  window.addEventListener("beforeunload", e => {
    if (dirtyKeys().length) { e.preventDefault(); e.returnValue = ""; }
  });
}

async function init() {
  if (location.protocol === "file:") throw new Error("Run python .tools/story_editor.py --sprites from the project folder.");
  if (hosted) {
    $("save").textContent = "Export JSON";
    $("import").hidden = false;
    $("import").onclick = () => $("file").click();
    $("file").onchange = importDrawings;
  }
  const response = await fetch(hosted ? "fixtures.json" : "/api/fixtures");
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error(hosted ? "Could not load fixtures.json." : "Start the project server with python .tools/story_editor.py --sprites.");
  }
  catalog = await response.json();
  if (!response.ok) throw new Error(catalog.error);
  saved = catalog.overrides;
  edits = {...saved};
  for (const theme of Object.keys(catalog.cabinets)) {
    const name = theme.replaceAll("_", " ").replace(/\b\w/g, c => c.toUpperCase());
    $("skin").add(new Option(name, theme));
  }
  $("skin").value = "lighthouse";
  shadeNames.forEach((name, i) => {
    const b = document.createElement("button");
    b.className = "swatch";
    b.title = b.ariaLabel = name + " (" + (i + 1) + ")";
    b.append(document.createElement("i"), String(i + 1));
    b.onclick = () => { shade = i; updateBrush(); };
    $("swatches").append(b);
  });
  buildLibrary();
  bindControls();
  select(code, stage, view);
  draw($("brand-icon"), "N", 0, "full");
  $("workspace").hidden = false;
}

init().catch(e => { $("save-state").textContent = "Artwork unavailable"; showError(e.message); });
