/* edit-pages.js — the pages, choosing them, and the bar at the bottom: delete pages, or edit the chapter of one page */
(() => {
  const { $, el, edit } = MM;
  const { change, reopen, PROLOGUE, isFull, pageLabel } = edit;
  let mode = "delete";             // or "chapter"
  const picked = new Set();        // page numbers. At most one in "chapter"
  let lastPick = null;             // for Shift-click

  function pageTile(page, i) {
    const img = el("img", { alt: "", decoding: "async", loading: "lazy", src: "/pthumb?" + edit.query + "&i=" + i + "&v=" + edit.data.version });
    const box = el("div", { className: "thumb-box" }, img);
    if (page.chapter !== null) box.append(el("span", { className: "chapter-tag" }, page.chapter === PROLOGUE ? "Prologue" : "Chapter " + page.chapter));
    const tile = el("button", { type: "button", className: "thumb pick", title: page.name, disabled: page.number === null }, box,
      el("div", { className: "num" }, page.number === null ? page.name : String(page.number)));
    tile.dataset.n = page.number;
    tile.onclick = (e) => {
      if (mode === "chapter") { pickOnly(picked.has(page.number) ? null : page.number); return; }
      const on = !picked.has(page.number);
      const from = e.shiftKey && lastPick !== null ? Math.min(lastPick, page.number) : page.number;
      const to = e.shiftKey && lastPick !== null ? Math.max(lastPick, page.number) : page.number;
      edit.data.pages.forEach(({ number: n }) => { if (n !== null && n >= from && n <= to) on ? picked.add(n) : picked.delete(n); });
      lastPick = page.number;
      drawPicked();
    };
    const zoom = el("button", { type: "button", className: "zoom", title: "Show as a big picture", onclick: () => edit.showBig(page, i) });
    zoom.setAttribute("aria-label", "Show " + pageLabel(page) + " as a big picture");
    zoom.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M11 8.5v5M8.5 11h5"/></svg>';
    const item = el("div", { className: "page-item" }, tile, zoom);          // a button cannot be inside a button
    if (page.number !== null) item.id = "page-" + page.number;
    return item;
  }

  // ---------- the bar at the bottom: delete pages, or edit the chapter of one page ----------
  // null selects nothing
  function pickOnly(number) {
    picked.clear(); lastPick = number;
    if (number !== null) picked.add(number);
    drawPicked();
  }

  // One selected page stays selected, several do not: "chapter" works on one page.
  function setMode(next) {
    mode = next;
    pickOnly(picked.size === 1 ? [...picked][0] : null);
  }
  $("mode-delete").onclick = () => setMode("delete");
  $("mode-chapter").onclick = () => setMode("chapter");

  const pickedIndex = () => edit.data.pages.findIndex((p) => picked.has(p.number));

  // The page where the chapter of this page starts, or null in front of the first chapter.
  const chapterStart = (index) => edit.data.pages.slice(0, index + 1).reverse().find((p) => p.chapter !== null) || null;

  // [2, 5, 6, 7] -> "2, 5-7". Sub chapters (2.5) stand alone.
  function ranges(numbers) {
    const out = [];
    for (const n of [...numbers].sort((a, b) => a - b)) {
      const last = out[out.length - 1];
      if (last && last[1] === n - 1 && Number.isInteger(n)) last[1] = n; else out.push([n, n]);
    }
    return out.map(([a, b]) => a === b ? a : a + "-" + b).join(", ");
  }

  function drawPicked(keepText) {
    document.querySelectorAll("#grid .pick").forEach((tile) => tile.setAttribute("aria-pressed", String(picked.has(Number(tile.dataset.n)) && !tile.disabled)));
    $("pick-bar").hidden = !edit.data.pages.some((p) => p.number !== null);
    if (!keepText) { $("pick-text").value = ranges(picked); $("pick-text").setCustomValidity(""); }
    $("pick-delete").disabled = !picked.size;
    $("pick-delete").textContent = picked.size ? "Delete " + picked.size + (picked.size === 1 ? " page" : " pages") : "Delete";
    $("pick-clear").hidden = !picked.size;
    for (const name of ["delete", "chapter"]) {
      $("mode-" + name).setAttribute("aria-pressed", String(mode === name));
      $("bar-" + name).hidden = mode !== name;
    }
    if (mode === "chapter") drawChapterBar();
  }

  function drawChapterBar() {
    const index = pickedIndex(), page = edit.data.pages[index], start = page ? chapterStart(index) : null;
    const name = start && (start.chapter === PROLOGUE ? "the prologue" : "chapter " + start.chapter);
    $("chapter-info").textContent = !page ? "Click a page to edit its chapter."
      : pageLabel(page) + (!start ? ", not in a chapter" : start === page ? ", start of " + name : ", in " + name + " (starts at page " + start.number + ")");

    // the first page can become the prologue, and chapter 1 again
    const first = page && page.number === Math.min(...edit.data.pages.map((p) => p.number).filter((n) => n !== null));
    const onFirst = first && [null, PROLOGUE, 1].includes(page.chapter);
    $("pick-chapter").textContent = !onFirst ? "Start chapter here" : page.chapter === PROLOGUE ? "Make this chapter 1" : "Make this the prologue";
    $("pick-chapter").disabled = !page || (page.chapter !== null && !onFirst);
    $("pick-chapter").title = !page ? "Select a page first" : $("pick-chapter").disabled ? "A chapter already starts on this page" : "";

    const entry = start && edit.data.chapters.find((c) => c.chapter === start.chapter);
    $("pick-kind").hidden = !entry || !edit.canChangeKind(entry.chapter, entry.starts);
    if (!$("pick-kind").hidden) $("pick-kind").textContent = "Make chapter " + entry.chapter + " a " + edit.otherKind(entry.chapter);
  }

  // "2, 5-7" typed by hand; anything else selects nothing, so a typing mistake can never delete something
  $("pick-text").oninput = () => {
    const known = new Set(edit.data.pages.map((p) => p.number)), wanted = new Set();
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
  $("pick-clear").onclick = () => pickOnly(null);
  $("pick-chapter").onclick = () => edit.newChapter(pickedIndex());
  // Errors come as a popup: the message at the top of the page would scroll away from the chosen page.
  $("pick-kind").onclick = () => {
    const index = pickedIndex(), page = edit.data.pages[index].number;
    edit.changeKind(chapterStart(index).chapter, (result) => reopen(result, page),
      (text) => MM.tell({ title: "The chapter was not changed", text, bad: true }));
  };
  $("pick-delete").onclick = () => edit.deletePages([...picked]);
  edit.deletePages = (numbers) => change("delete", { numbers },
    (plan) => ({
      title: "Delete " + numbers.length + (numbers.length === 1 ? " page?" : " pages?"), button: "Delete", danger: true,
      list: [(numbers.length === 1 ? "Page: " : "Pages: ") + ranges(numbers), ...(plan.gone.length ? ["Nothing is left of chapter " + ranges(plan.gone)
        + ", so its marker goes too. The other chapters keep their numbers" + (plan.gone.every(isFull) ? "." : ", only later sub chapters of the same chapter move up.")] : [])],
      note: "The pages are moved to the recycle bin. The " + plan.remaining + " remaining pages are renumbered from 0001.",
    }),
    async (result) => { await edit.reload(); $("note").textContent = result.warning; });

  edit.pages = { mode: () => mode, setMode, select: pickOnly };
  edit.draws.push(() => {
    $("pages-count").textContent = edit.data.pages.length;
    $("grid").replaceChildren(...edit.data.pages.map(pageTile));
    pickOnly(null);                  // the numbers may mean other pages now
  });
})();
