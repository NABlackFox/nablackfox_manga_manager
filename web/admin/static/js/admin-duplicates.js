/* admin-duplicates.js — "Find duplicates" on the Admin page: the manga that are in the library twice, next to each other.
   It never chooses one: every manga has its own Delete button, the same as in the library (asks first, recycle bin). */
(() => {
  const { $, el, getJson, mangaQuery } = MM;
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  let found = [];                      // [{ rule, what, manga: [{ author, name, pages, v, favorites, galleries, languages }] }]

  function row(group, manga) {
    const query = mangaQuery(manga.author, manga.name);
    const img = el("img", { loading: "lazy", alt: "", src: "/thumb?" + query + "&v=" + manga.v });
    img.onerror = () => img.remove();
    const facts = [plural(manga.pages, "page"), manga.galleries > 1 ? "merged from " + manga.galleries : "",
      manga.favorites === null ? "" : "♥ " + manga.favorites.toLocaleString("en"), manga.languages.join(", ")].filter(Boolean).join(" · ");
    const del = el("button", { type: "button", className: "btn ghost", onclick: async () => {
      del.disabled = true;
      if (!await MM.deleteManga(manga.author, manga.name)) { del.disabled = false; return; }
      // it can stand in more than one group
      found.forEach((one) => { one.manga = one.manga.filter((other) => other.author !== manga.author || other.name !== manga.name); });
      found = found.filter((one) => one.manga.length > 1);
      draw();
    } }, "Delete");
    del.setAttribute("aria-label", "Delete " + manga.name);
    return el("li", { className: "double" }, el("span", { className: "double-cover" }, img),
      el("div", {}, el("a", { href: "/edit?" + query, title: "Open the Edit page" }, manga.name), el("small", {}, manga.author + " · " + facts)), del);
  }

  function draw() {
    const title = (group) => group.rule === "number" ? "Same number: " + group.what.join(", ") : "Same title: " + group.what;
    $("doubles-list").replaceChildren(...found.flatMap((group) => [el("li", { className: "row-group" }, title(group)), ...group.manga.map((manga) => row(group, manga))]));
    $("doubles-list").hidden = !found.length;
    $("doubles-state").textContent = found.length ? plural(found.length, "group") + " to look at." : "No duplicates.";
  }

  $("doubles-look").onclick = async () => {
    $("doubles-look").disabled = true; $("doubles-note").textContent = ""; $("doubles-state").textContent = "Looking…";
    try { found = (await getJson("/api/admin/duplicates")).found; draw(); }
    catch (_) { $("doubles-state").textContent = ""; $("doubles-note").textContent = "Could not look. Is the program still running in the terminal?"; }
    $("doubles-look").disabled = false;
  };
})();
