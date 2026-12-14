/* edit.js — change one manga (/edit?a=...&m=...) */
(() => {
  const { $, enc, params, mangaQuery, getJson, post, el } = MM;
  const author = params.get("a") || "", manga = params.get("m") || "";
  const query = mangaQuery(author, manga);
  let data = null;                 // what the server said about this manga: { title, version, merged, chapters, pages }
  let busy = false;

  // ---------- changing something ----------
  // ask: what the server would do -> the text of the question. Every request carries the version of the folder
  // that is on the screen, so the server refuses when the folder was changed somewhere else.
  async function change(path, body, question, done) {
    if (busy) return;
    busy = true; $("note").textContent = ""; document.body.classList.add("busy");
    try {
      const send = (step) => post("/api/edit/" + path + "/" + step + "?" + query, { ...body, version: data.version });
      if (!confirm(question(await send("plan")))) return;
      const result = await send("run");
      if (done) await done(result); else await load();
    } catch (error) {
      $("note").textContent = error.message;
      $("note").scrollIntoView({ block: "center" });
    } finally { busy = false; document.body.classList.remove("busy"); }
  }

  // ---------- chapters ----------
  function chapterRow({ chapter, starts }) {
    const input = el("input", { type: "number", className: "field", min: 1, value: starts.length ? starts[0] : "", placeholder: "no marker" });
    input.setAttribute("aria-label", "First page of chapter " + chapter);
    const button = el("button", { type: "button", className: "btn ghost" }, starts.length ? "Move" : "Set");
    const move = () => change("marker", { chapter, start: Number(input.value) },
      (plan) => "Chapter " + chapter + " will start at page " + Number(input.value) + ".\n\nThese files are renamed:\n"
        + plan.renames.map(([from, to]) => "• " + from + "  →  " + to).join("\n"));
    input.oninput = () => { button.disabled = !input.value || (starts.length === 1 && Number(input.value) === starts[0]); };
    input.onkeydown = (e) => { if (e.key === "Enter" && !button.disabled) move(); };
    button.onclick = move; input.oninput();
    const state = starts.length > 1 ? "More than one marker: pages " + starts.join(", ") : "";
    return el("li", {}, el("span", {}, "Chapter " + chapter), el("label", {}, "starts at page ", input), button, el("span", { className: "row-state" }, state));
  }

  // ---------- pages ----------
  function pageTile(page, i) {
    const img = el("img", { alt: "", decoding: "async", loading: "lazy", src: "/pthumb?" + query + "&i=" + i + "&v=" + data.version });
    const box = el("div", { className: "thumb-box" }, img);
    if (page.chapter) box.append(el("span", { className: "chapter-tag" }, "Chapter " + page.chapter));
    const tile = el("div", { className: "thumb", title: page.name }, box, el("div", { className: "num" }, page.number === null ? page.name : String(page.number)));
    return tile;
  }

  // ---------- page ----------
  function draw() {
    document.title = "Edit " + data.title;
    $("title").textContent = data.title;
    $("chapter-list").replaceChildren(...data.chapters.map(chapterRow));
    if (!data.chapters.length) $("chapter-list").append(el("li", { className: "empty" }, "The pages of this manga are not numbered 001, 002, ... Use Admin > Convert to WebP and fix page names first."));
    $("pages-count").textContent = data.pages.length;
    $("grid").replaceChildren(...data.pages.map(pageTile));
    $("main").hidden = false;
  }

  async function load() {
    const y = window.scrollY;
    data = await getJson("/api/edit?" + query);
    draw();
    window.scrollTo(0, y);
  }

  $("crumb-author").href = "/author?a=" + enc(author); $("crumb-author").textContent = author || "Library";
  $("crumb-manga").href = "/manga?" + query; $("crumb-manga").textContent = manga;
  MM.shortcuts([]);
  load().catch(() => {
    $("msg").innerHTML = "<strong>Could not load this manga</strong>Was it renamed or deleted? Is read mode still running in the terminal?";
    $("msg").hidden = false;
  });
})();
