// The editors have English controls. Carry the reader's language through their links.
(() => {
  const french = new URLSearchParams(location.search).get("lang") === "fr";
  const root = document.documentElement;
  if (document.body.classList.contains("home")) {
    // Older links point at a booklet page on the site root.
    if (location.hash) {
      location.replace("docs/" + location.search + location.hash);
      return;
    }
    root.lang = french ? "fr" : "en";
    if (french) document.title = "Yook · Notice de jeu et éditeur d’histoire";
    document.querySelector('[hreflang="' + root.lang + '"]').setAttribute("aria-current", "true");
    const theme = document.getElementById("theme");
    const song = document.querySelector("audio");
    theme.onclick = () => song.paused ? song.play() : song.pause();
    song.onplay = song.onpause = () => {
      theme.setAttribute("aria-pressed", !song.paused);
      theme.querySelector("path").setAttribute("d", song.paused ? "M4 2v16l13-8z" : "M4 2h4v16H4zm8 0h4v16h-4z");
    };
  }

  function links(fr) {
    for (const link of document.querySelectorAll(".site-nav a, .choice")) {
      link.search = fr ? "?lang=fr" : "";
    }
  }
  links(french);
  if (document.getElementById("book")) {
    new MutationObserver(() => links(root.lang === "fr")).observe(root, {attributes: true, attributeFilter: ["lang"]});
  }
})();
