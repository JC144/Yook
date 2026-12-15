const root = document.documentElement;
const byId = id => document.getElementById(id);
const book = byId("book");
const pages = [...document.querySelectorAll(".page")];
const compact = matchMedia("(max-width: 899px)");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const prev = byId("prev");
const next = byId("next");
const position = byId("position");
const music = byId("music");
const audio = document.querySelector("audio");
let views = [];
let current = 0;

function updateNavigation() {
  const count = views.length;
  const number = current + 1;
  const label = compact.matches ? "Page" : root.lang === "fr" ? "Vue" : "View";
  prev.disabled = current === 0;
  next.disabled = number === count;
  position.setAttribute("aria-label", label + " " + number + " / " + count);
  position.replaceChildren();
  for (let i = 1; i <= count; i++) {
    const dot = document.createElement("i");
    if (i === number) dot.className = "current";
    position.append(dot);
  }
}

function show(index, animate = true) {
  const target = views.findIndex(view => view.includes(pages[index]));
  if (target < 0) return;
  const old = current;
  current = target;
  const visible = views[current];
  document.body.classList.toggle("closed", visible.length === 1 && !compact.matches);
  for (const animation of book.getAnimations()) animation.cancel();
  book.classList.remove("turning");
  for (const page of pages) {
    for (const animation of page.getAnimations()) animation.cancel();
    page.classList.remove("leaving");
    page.classList.toggle("open", visible.includes(page));
  }
  updateNavigation();
  if (!animate || reduced.matches || old === current) return;

  const forward = current > old;
  const previous = views[old];
  if (compact.matches || (previous.length === 1 && visible.length === 1)) {
    visible[0].animate([{ opacity: .65, transform: "translateX(" + (forward ? 4 : -4) + "%)" },
      { opacity: 1, transform: "none" }], 180);
    return;
  }

  // The travelling leaf shows the old face until it passes the spine.
  const front = forward ? previous.at(-1) : previous[0];
  const back = forward ? visible[0] : visible.at(-1);
  const base = previous.find(page => page !== front);
  const edge = angle => ({ transform: "rotateY(" + angle + "deg)", filter: "brightness(.75)", zIndex: 3 });
  const flat = { transform: "rotateY(0deg)", filter: "brightness(1)", zIndex: 3 };
  base?.classList.add("leaving");
  front.classList.add("leaving");
  if (previous.length === 1 || visible.length === 1) {
    // Centre a closed cover, then move its binding to the middle as it opens.
    const offset = view => view.length === 2 ? "0%" : view[0] === pages[0] ? "-25%" : "25%";
    book.classList.add("turning");
    book.animate([previous, visible].map(view => ({ transform: "translateX(" + offset(view) + ")" })),
      { duration: 380, easing: "ease-in-out" }).onfinish = () => book.classList.remove("turning");
  }
  front.animate([flat, edge(forward ? -90 : 90)], { duration: 190, easing: "ease-in" })
    .onfinish = () => front.classList.remove("leaving");
  back.animate([edge(forward ? 90 : -90), flat], { delay: 190, duration: 190, fill: "backwards", easing: "ease-out" })
    .onfinish = () => base?.classList.remove("leaving");
}

function pageFromHash() {
  return Math.max(0, pages.findIndex(page => "#" + page.id === location.hash));
}

function go(index) {
  if (!pages[index]) return;
  history.replaceState(null, "", "#" + pages[index].id);
  show(index);
  window.scrollTo(0, 0);
}

function layout() {
  // The covers are single leaves. The first open spread is pages 1 and 2.
  views = [[pages[0]]];
  const step = compact.matches ? 1 : 2;
  for (let i = 1; i < pages.length; i += step) views.push(pages.slice(i, i + step));
  document.body.classList.toggle("single", compact.matches);
  show(pageFromHash(), false);
}

function turn(direction) {
  const view = views[current + direction];
  if (view) go(pages.indexOf(view[0]));
}

function language(lang) {
  root.lang = lang;
  const french = lang === "fr";
  document.title = french ? "Yook · Notice de jeu" : "Yook · Instruction Booklet";
  byId("en").setAttribute("aria-pressed", !french);
  byId("fr").setAttribute("aria-pressed", french);
  prev.setAttribute("aria-label", french ? "Page précédente" : "Previous page");
  next.setAttribute("aria-label", french ? "Page suivante" : "Next page");
  document.querySelector(".cover a").setAttribute("aria-label", french ? "Ouvrir la notice Yook" : "Open the Yook booklet");
  const editor = document.querySelector("#editor img");
  editor.alt = french ? editor.dataset.fr : "Editor";
  ratings.forEach(drawRating);
  updateNavigation();
}

prev.onclick = () => turn(-1);
next.onclick = () => turn(1);
byId("en").onclick = () => language("en");
byId("fr").onclick = () => language("fr");
for (const link of document.querySelectorAll('a[href^="#"]')) {
  link.onclick = event => {
    event.preventDefault();
    go(pages.indexOf(byId(link.hash.slice(1))));
  };
}
compact.addEventListener("change", layout);
window.addEventListener("hashchange", () => show(pageFromHash()));
document.addEventListener("keydown", event => {
  if (event.altKey || event.ctrlKey || event.metaKey || document.querySelector("dialog[open]")) return;
  switch (event.key) {
    case "ArrowLeft": turn(-1); break;
    case "ArrowRight": turn(1); break;
    case "Home": go(0); break;
    case "End": go(pages.length - 1); break;
    default: return;
  }
  event.preventDefault();
});

let start;
book.addEventListener("pointerdown", event => {
  start = event.isPrimary && event.pointerType !== "mouse" ? event : null;
});
book.addEventListener("pointerup", event => {
  if (!start || event.pointerId !== start.pointerId) return;
  const dx = event.clientX - start.clientX;
  if (Math.abs(dx) > 55 && Math.abs(dx) > 2 * Math.abs(event.clientY - start.clientY)) {
    turn(-Math.sign(dx));
  }
  start = null;
});

music.onclick = () => audio.paused ? audio.play() : audio.pause();
audio.onplay = () => music.setAttribute("aria-pressed", true);
audio.onpause = () => music.setAttribute("aria-pressed", false);

// Pencil marks belong to this reader only. Local file storage can be disabled.
const ratings = [...document.querySelectorAll(".scores button")];
const storageKey = "yook.booklet.stars";
let saved = "";
try { saved = localStorage.getItem(storageKey) || ""; } catch {}
const scores = ratings.map((_, i) => /^[1-3]$/.test(saved[i]) ? Number(saved[i]) : 0);

function drawRating(button, index) {
  const title = button.closest("section").querySelector("h3");
  const name = title.querySelector("[lang=" + root.lang + "]") || title;
  const level = root.lang === "fr" ? "Niveau " : "Level ";
  const count = scores[index];
  button.setAttribute("aria-label", name.textContent + ", " + level + (index % 3 + 1) + ", " + count + "/3");
  button.replaceChildren();
  for (let n = 1; n <= 3; n++) {
    const star = document.createElement("span");
    star.textContent = n <= count ? "★" : "☆";
    star.dataset.value = n;
    button.append(star);
  }
}

ratings.forEach((button, index) => {
  button.onclick = event => {
    const chosen = Number(event.target.dataset.value) || (scores[index] + 1) % 4;
    scores[index] = chosen === scores[index] ? 0 : chosen;
    drawRating(button, index);
    try { localStorage.setItem(storageKey, scores.join("")); } catch {}
  };
});

const dialog = document.querySelector("dialog");
byId("print").onclick = () => {
  dialog.returnValue = "";
  dialog.showModal();
};
dialog.onclose = () => {
  if (!["fold", "pages"].includes(dialog.returnValue)) return;
  // Outer sheet first, front and reverse. Fold on the centre line.
  [11, 0, 1, 10, 9, 2, 3, 8, 7, 4, 5, 6].forEach((index, order) => {
    pages[index].style.setProperty("--order", order);
  });
  document.body.classList.toggle("fold", dialog.returnValue === "fold");
  window.print();
};
window.addEventListener("afterprint", () => document.body.classList.remove("fold"));

layout();
language(new URLSearchParams(location.search).get("lang") === "fr" ? "fr" : "en");
document.body.classList.add("reading");
