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
    const tile = el("button", { type: "button", className: "thumb pick", title: page.name, disabled: page.number === null }, box,
      el("div", { className: "num" }, page.number === null ? page.name : String(page.number)));
    tile.dataset.n = page.number;
    tile.onclick = (e) => {
      const on = !picked.has(page.number);
      const from = e.shiftKey && lastPick !== null ? Math.min(lastPick, page.number) : page.number;
      const to = e.shiftKey && lastPick !== null ? Math.max(lastPick, page.number) : page.number;
      data.pages.forEach(({ number: n }) => { if (n !== null && n >= from && n <= to) on ? picked.add(n) : picked.delete(n); });
      lastPick = page.number;
      drawPicked();
    };
    return tile;
  }

  // ---------- deleting pages ----------
  const picked = new Set();        // page numbers
  let lastPick = null;             // for Shift-click

  // [2, 5, 6, 7] -> "2, 5-7"
  function ranges(numbers) {
    const out = [];
    for (const n of [...numbers].sort((a, b) => a - b)) {
      const last = out[out.length - 1];
      if (last && last[1] === n - 1) last[1] = n; else out.push([n, n]);
    }
    return out.map(([a, b]) => a === b ? a : a + "-" + b).join(", ");
  }

  function drawPicked(keepText) {
    document.querySelectorAll("#grid .pick").forEach((tile) => tile.setAttribute("aria-pressed", String(picked.has(Number(tile.dataset.n)) && !tile.disabled)));
    $("pick-bar").hidden = !data.pages.some((p) => p.number !== null);
    if (!keepText) { $("pick-text").value = ranges(picked); $("pick-text").setCustomValidity(""); }
    $("pick-delete").disabled = !picked.size;
    $("pick-delete").textContent = picked.size ? "Delete " + picked.size + (picked.size === 1 ? " page" : " pages") : "Delete";
    $("pick-clear").hidden = !picked.size;
  }

  // "2, 5-7" typed by hand; anything else selects nothing, so a typing mistake can never delete something
  $("pick-text").oninput = () => {
    const known = new Set(data.pages.map((p) => p.number)), wanted = new Set();
    let wrong = "";
    for (const part of $("pick-text").value.split(/[\s,]+/).filter(Boolean)) {
      const m = part.match(/^(\d+)(?:-(\d+))?$/), from = m && Number(m[1]), to = m && Number(m[2] || m[1]);
      if (!m || from > to || !known.has(from) || !known.has(to)) { wrong = '"' + part + '" is not a page of this manga.'; break; }
      for (let n = from; n <= to; n++) if (known.has(n)) wanted.add(n);
    }
    picked.clear(); lastPick = null;
    if (!wrong) wanted.forEach((n) => picked.add(n));
    $("pick-text").setCustomValidity(wrong);
    drawPicked(true);
  };
  $("pick-text").onchange = () => $("pick-text").reportValidity();
  $("pick-clear").onclick = () => { picked.clear(); lastPick = null; drawPicked(); };
  $("pick-delete").onclick = () => change("delete", { numbers: [...picked] },
    (plan) => "Delete " + picked.size + (picked.size === 1 ? " page" : " pages") + "?\n\nPages: " + ranges(picked)
      + (plan.gone.length ? "\n\nNothing is left of chapter " + ranges(plan.gone) + ", so its marker goes too. The other chapters keep their numbers." : "")
      + "\n\nThe pages are moved to the recycle bin. The " + plan.remaining + " remaining pages are renumbered from 001.",
    async (result) => { await load(); $("note").textContent = result.warning; });

  // ---------- page ----------
  function draw() {
    document.title = "Edit " + data.title;
    $("title").textContent = data.title;
    $("chapter-list").replaceChildren(...data.chapters.map(chapterRow));
    if (!data.chapters.length) $("chapter-list").append(el("li", { className: "empty" }, "The pages of this manga are not numbered 001, 002, ... Use Admin > Convert to WebP and fix page names first."));
    $("pages-count").textContent = data.pages.length;
    $("grid").replaceChildren(...data.pages.map(pageTile));
    picked.clear(); lastPick = null; drawPicked();       // the numbers may mean other pages now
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
