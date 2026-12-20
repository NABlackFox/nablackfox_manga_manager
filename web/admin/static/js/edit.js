/* edit.js — the page of one manga: what it is, its chapters and its pages (/edit?a=...&m=...) */
(() => {
  const { $, enc, params, mangaQuery, getJson, post, el } = MM;
  const author = params.get("a") || "", manga = params.get("m") || "";
  const query = mangaQuery(author, manga);
  let data = null;                 // what the server said about this manga: { title, version, meta, merged, chapters, pages, rearrange, others }
  let busy = false;

  // ---------- changing something ----------
  // question: what the server would do -> the popup that asks (see dialog.js). Every request carries the version of the folder
  // that is on the screen, so the server refuses when the folder was changed somewhere else.
  const send = (path, step, body) => post("/api/edit/" + path + "/" + step + "?" + query, { ...body, version: data.version });

  // failed: what to do with the error text. Without it, it is shown at the top of the page.
  const change = (path, body, question, done, failed = showNote) => alone(async () => {
    if (!await MM.ask(question(await send(path, "plan", body)))) return;
    const result = await send(path, "run", body);
    if (done) await done(result); else await load();
  }, failed);

  function showNote(message) {
    $("note").textContent = message;
    $("note").scrollIntoView({ block: "center" });
  }

  // One change at a time. failed: shows what went wrong.
  async function alone(work, failed) {
    if (busy) return;
    busy = true; $("note").textContent = ""; document.body.classList.add("busy");
    try { await work(); }
    catch (error) { await failed(error.message); }
    finally { busy = false; document.body.classList.remove("busy"); }
  }

  // ---------- chapters ----------
  // An old manga has its chapters in the file names. The first change moves them into meta.json.
  const oldNames = (n) => n ? "The chapters move into meta.json: " + n + (n === 1 ? " file name loses" : " file names lose") + " the old -chapter ending." : "";

  const isFull = (chapter) => Number.isInteger(chapter);             // 2 is a full chapter, 2.5 a sub chapter of it
  const PROLOGUE = 0;                                                 // chapter 0, in front of chapter 1. Not counted as a chapter

  function chapterRow({ chapter, starts }) {
    const input = el("input", { type: "number", className: "field", min: 1, value: starts.length ? starts[0] : "", placeholder: "no marker" });
    input.setAttribute("aria-label", "First page of chapter " + chapter);
    const button = el("button", { type: "button", className: "btn ghost" }, starts.length ? "Move" : "Set");
    const move = () => change("marker", { chapter, start: Number(input.value) },
      (plan) => ({
        title: "Start chapter " + chapter + " at page " + Number(input.value) + "?", list: plan.lines, note: oldNames(plan.old_names), button: starts.length ? "Move" : "Set",
      }));
    input.oninput = () => { button.disabled = !input.value || (starts.length === 1 && Number(input.value) === starts[0]); };
    input.onkeydown = (e) => { if (e.key === "Enter" && !button.disabled) move(); };
    button.onclick = move; input.oninput();
    const kind = kindButton(chapter, starts);
    const state = starts.length > 1 ? "More than one marker: pages " + starts.join(", ") : "";
    return el("li", {}, el("span", {}, chapterName(chapter)), el("label", {}, "starts at page ", input), button, ...(kind ? [kind] : []), el("span", { className: "row-state" }, state));
  }

  // "Make sub chapter" (3 becomes 2.5) or "Make full chapter" (2.5 becomes 3). The list at the top and the bar at the bottom use it.
  const otherKind = (chapter) => isFull(chapter) ? "sub chapter" : "full chapter";

  // The first chapter can only be a full one, and a prologue has no sub chapters.
  function canChangeKind(chapter, starts) {
    const first = data.chapters[0].chapter;
    return starts.length > 0 && !(isFull(chapter) && (chapter === first || (first === PROLOGUE && chapter === 1)));
  }

  function changeKind(chapter, done, failed) {
    const word = otherKind(chapter);
    return change("kind", { chapter, sub: isFull(chapter) },
      (plan) => ({
        title: "Make chapter " + chapter + " a " + word + "?", button: "Make " + word,
        text: "It becomes chapter " + plan.number + (plan.lines.length > 1 ? ", and other chapters get new numbers." : "."), list: plan.lines,
        note: [plan.name ? "New folder name: " + plan.name + "." : plan.taken ? 'The folder keeps its name, because "' + plan.taken + '" already exists.' : "",
          oldNames(plan.old_names)].filter(Boolean).join(" "),
      }), done, failed);
  }

  const kindButton = (chapter, starts) => !canChangeKind(chapter, starts) ? null
    : el("button", { type: "button", className: "btn ghost", onclick: () => changeKind(chapter, reopen) }, "Make " + otherKind(chapter));

  // After a change that can rename the folder. page: the page number to go back to. "Edit chapter" stays on, with this page selected.
  async function reopen(result, page = null) {
    const hash = page === null ? "" : "#page-" + page + (mode === "chapter" ? "-chapter" : "");
    if (result.warning) await MM.tell({ title: "Done, but something is left to do", text: result.warning, bad: true });
    if (result.name !== manga) location.replace("/edit?" + mangaQuery(author, result.name) + hash);     // the folder has a new name now
    else {
      await load();
      if (page !== null && mode === "chapter") pickOnly(page);
    }
  }

  const chapterName = (chapter) => "Chapter " + chapter + (chapter === PROLOGUE ? " (prologue)" : "");

  // ---------- putting the chapters in another order ----------
  // Rows are dragged. Every row keeps the chapter name of now, so it is clear which is which. New numbers come after the change.
  let arranged = [];               // the chapters of now, in their new order
  const movedRows = new Set();     // the chapters that were dragged
  let dragged = null;              // the row (li) that is being dragged
  const arrangeRows = () => data.rearrange ? data.rearrange.chapters : [];

  function drawArrange() {
    const rows = arrangeRows(), problem = data.rearrange && data.rearrange.problem;
    $("arrange").hidden = !data.rearrange;
    $("arrange-form").hidden = !rows.length;
    $("arrange-hint").textContent = problem ? "Not possible yet: " + problem
      : "Merged in the wrong order? Drag the chapters into the order they should be read. They keep the names they have now while you move them; after you confirm, they are numbered by their place.";
    $("arrange-list").replaceChildren(...arranged.map((chapter) => {
      const { first, last, pages } = rows.find((row) => row.chapter === chapter);
      const row = el("li", { draggable: true, tabIndex: 0, className: movedRows.has(chapter) ? "moved" : "", title: "Drag, or use the arrow keys" },
        el("span", {}, chapterName(chapter)), el("small", {}, pages === 1 ? "page " + first : "pages " + first + "-" + last + " (" + pages + ")"));
      row.dataset.chapter = chapter;
      row.ondragstart = (e) => {
        dragged = row;
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", chapterName(chapter));      // Firefox does not drag without it
        setTimeout(() => row.classList.add("dragging"));                  // later, so the picture at the mouse is not faded
      };
      row.ondragend = () => { dragged = null; readArranged(chapter); };
      row.onkeydown = (e) => {
        const next = e.key === "ArrowUp" ? row.previousElementSibling : e.key === "ArrowDown" ? row.nextElementSibling : null;
        if (!next) return;
        e.preventDefault();
        if (e.key === "ArrowUp") next.before(row); else next.after(row);
        readArranged(chapter);
        [...$("arrange-list").children].find((li) => li.dataset.chapter === String(chapter)).focus();
      };
      return row;
    }));
    $("arrange-run").disabled = $("arrange-reset").disabled = arranged.every((chapter, i) => chapter === rows[i].chapter);
  }

  // Take over the order in which the rows stand now
  function readArranged(chapter) {
    const before = arranged.join();
    arranged = [...$("arrange-list").children].map((li) => Number(li.dataset.chapter));
    if (arranged.join() !== before) movedRows.add(chapter);
    if (arranged.every((n, i) => n === arrangeRows()[i].chapter)) movedRows.clear();
    drawArrange();
  }

  // The row moves along while it is dragged, so its new place is visible before it is dropped
  $("arrange-list").ondragover = (e) => {
    if (!dragged) return;
    e.preventDefault();
    const over = e.target.closest("li");
    if (!over || over === dragged) return;
    const box = over.getBoundingClientRect();
    if (e.clientY < box.top + box.height / 2) over.before(dragged); else over.after(dragged);
  };
  $("arrange-list").ondrop = (e) => { if (dragged) e.preventDefault(); };

  function resetArrange() {
    arranged = arrangeRows().map((row) => row.chapter);
    movedRows.clear();
    drawArrange();
  }

  $("arrange-reset").onclick = resetArrange;
  $("arrange-run").onclick = () => change("rearrange", { order: arranged },
    (plan) => ({ title: "Change the order of the chapters?", button: "Re-arrange", list: plan.lines, note: oldNames(plan.old_names) }), reopen);

  // ---------- replacing a chapter ----------
  let newVersion = null;           // name of the chosen folder

  function drawReplace() {
    $("replace-form").hidden = !data.merged || !data.others.length;
    $("replace-hint").textContent = !data.merged ? "Only for a merged manga (its name ends in Chapters 1-N)."
      : !data.others.length ? "This author has no other folder with a new version of a chapter."
      : "Takes the pages of one chapter out and puts the pages of another folder in. To add a chapter, use Merge mode on the author page, then drag it to its place with Re-arrange.";
    const before = $("replace-chapter").value;
    $("replace-chapter").replaceChildren(...data.chapters.map((c) => el("option", { value: c.chapter }, chapterName(c.chapter))));
    if (data.chapters.some((c) => String(c.chapter) === before)) $("replace-chapter").value = before;

    const choose = (name) => { newVersion = name; drawReplace(); };
    const find = $("replace-find").value.trim().toLowerCase();
    const free = data.others.filter((o) => o.name !== newVersion && o.name.toLowerCase().includes(find));
    $("replace-others").replaceChildren(...free.map((o) => el("li", {},
      el("button", { type: "button", onclick: () => choose(o.name) }, el("span", {}, o.name), el("small", {}, o.pages + " pages" + (o.merged ? ", merged" : ""))))));
    if (!free.length) $("replace-others").append(el("li", { className: "empty" }, "Nothing here."));
    $("replace-chosen").replaceChildren(newVersion === null ? el("li", { className: "empty" }, "Click the folder with the new version on the left.")
      : el("li", {}, el("span", {}, newVersion), el("button", { type: "button", className: "mini", title: "Take out", onclick: () => choose(null) }, "×")));
    $("replace-run").disabled = newVersion === null;
  }

  $("replace-find").oninput = drawReplace;
  $("replace-run").onclick = () => change("replace", { chapter: $("replace-chapter").value, folder: newVersion },
    (plan) => ({
      title: "Replace this chapter?", button: "Replace", list: plan.lines,
      note: "Afterwards the old pages of this chapter and this folder are moved to the recycle bin:\n• " + plan.recycled,
    }), reopen);

  // ---------- pages ----------
  function pageTile(page, i) {
    const img = el("img", { alt: "", decoding: "async", loading: "lazy", src: "/pthumb?" + query + "&i=" + i + "&v=" + data.version });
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
      data.pages.forEach(({ number: n }) => { if (n !== null && n >= from && n <= to) on ? picked.add(n) : picked.delete(n); });
      lastPick = page.number;
      drawPicked();
    };
    const zoom = el("button", { type: "button", className: "zoom", title: "Show as a big picture", onclick: () => showBig(page, i) });
    zoom.setAttribute("aria-label", "Show " + pageLabel(page) + " as a big picture");
    zoom.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M11 8.5v5M8.5 11h5"/></svg>';
    const item = el("div", { className: "page-item" }, tile, zoom);          // a button cannot be inside a button
    if (page.number !== null) item.id = "page-" + page.number;
    return item;
  }

  const pageLabel = (page) => page.number === null ? page.name : "Page " + page.number;

  // ---------- one page as a big picture ----------
  // Only to look closely at this page. It fits the screen first; a click shows the full size and scrolls to the clicked spot.
  function showBig(page, i) {
    const img = el("img", { alt: pageLabel(page), src: "/img?" + query + "&i=" + i + "&v=" + data.version });
    const view = el("div", { className: "big-view" }, img);
    const canZoom = () => img.classList.toggle("can-zoom", view.classList.contains("full") || img.naturalWidth > img.clientWidth + 1);
    img.onload = canZoom;
    img.onclick = (e) => {
      if (e.detail > 1 || !canZoom()) return;
      const spot = img.getBoundingClientRect(), x = (e.clientX - spot.left) / spot.width, y = (e.clientY - spot.top) / spot.height;
      view.classList.toggle("full");
      view.scrollTo(x * img.clientWidth - view.clientWidth / 2, y * img.clientHeight - view.clientHeight / 2);
    };

    // the questions come after the picture is closed, and are only about this page
    const action = (text, className, run) => el("button", {
      type: "button", className, disabled: page.number === null, title: page.number === null ? "This page has no page number" : "",
      onclick: () => { dialog.close(); run(); },
    }, text);
    const close = el("button", { type: "button", className: "btn ghost", onclick: () => dialog.close() }, "Close");
    const dialog = el("dialog", { className: "big", tabIndex: -1 },
      el("div", { className: "big-bar" }, el("h2", {}, pageLabel(page) + (page.chapter === null ? "" : page.chapter === PROLOGUE ? ", start of the prologue" : ", start of chapter " + page.chapter)),
        action("Start chapter here", "btn", () => newChapter(i)), action("Delete this page", "btn ghost danger", () => deletePages([page.number])), close),
      view);
    dialog.setAttribute("aria-label", pageLabel(page));

    let pressedOutside = false;
    dialog.onpointerdown = (e) => { pressedOutside = e.target === dialog; };
    dialog.onclick = (e) => { if (e.target === dialog && pressedOutside && e.detail < 2) dialog.close(); };
    dialog.onkeydown = (e) => e.stopPropagation();       // the shortcuts of the page behind must not see any key
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    dialog.showModal();
    close.focus();
  }

  // ---------- starting a chapter on a page ----------
  // The server decides the chapter number and checks that it is allowed. On the first page it is the prologue.
  const newChapter = (index) => alone(async () => {
    const [full, sub] = await Promise.all([
      send("new", "plan", { index, sub: false }),
      send("new", "plan", { index, sub: true }).catch((error) => ({ error: error.message })),
    ]);
    const choice = (value, label, plan) => plan.error ? { value, label, off: plan.error } : {
      value, label: label + ": Chapter " + plan.chapter, list: plan.lines,
      note: [oldNames(plan.old_names), "A wrong chapter can be fixed in the list at the top of this page."].filter(Boolean).join(" "),
    };
    const page = pageLabel(data.pages[index]);
    const asSub = await MM.ask({
      title: full.chapter === PROLOGUE ? "Make " + page.toLowerCase() + " the prologue?" : full.inside ? page + " is in the middle of a chapter. Insert a new chapter here?" : "Start a new chapter on " + page.toLowerCase() + "?",
      button: "Add chapter", choices: [choice(false, full.chapter === PROLOGUE ? "Prologue" : "Full chapter", full), choice(true, "Sub chapter", sub)],
    });
    if (asSub === null) return;
    await reopen(await send("new", "run", { index, sub: asSub }), data.pages[index].number);
  }, (text) => MM.tell({ title: "No chapter was added", text, bad: true }));

  // ---------- the bar at the bottom: delete pages, or edit the chapter of one page ----------
  let mode = "delete";             // or "chapter"
  const picked = new Set();        // page numbers. At most one in "chapter"
  let lastPick = null;             // for Shift-click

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

  const pickedIndex = () => data.pages.findIndex((p) => picked.has(p.number));

  // The page where the chapter of this page starts, or null in front of the first chapter.
  const chapterStart = (index) => data.pages.slice(0, index + 1).reverse().find((p) => p.chapter !== null) || null;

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
    $("pick-bar").hidden = !data.pages.some((p) => p.number !== null);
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
    const index = pickedIndex(), page = data.pages[index], start = page ? chapterStart(index) : null;
    const name = start && (start.chapter === PROLOGUE ? "the prologue" : "chapter " + start.chapter);
    $("chapter-info").textContent = !page ? "Click a page to edit its chapter."
      : pageLabel(page) + (!start ? ", not in a chapter" : start === page ? ", start of " + name : ", in " + name + " (starts at page " + start.number + ")");

    // the first page can become the prologue, and chapter 1 again
    const first = page && page.number === Math.min(...data.pages.map((p) => p.number).filter((n) => n !== null));
    const onFirst = first && [null, PROLOGUE, 1].includes(page.chapter);
    $("pick-chapter").textContent = !onFirst ? "Start chapter here" : page.chapter === PROLOGUE ? "Make this chapter 1" : "Make this the prologue";
    $("pick-chapter").disabled = !page || (page.chapter !== null && !onFirst);
    $("pick-chapter").title = !page ? "Select a page first" : $("pick-chapter").disabled ? "A chapter already starts on this page" : "";

    const entry = start && data.chapters.find((c) => c.chapter === start.chapter);
    $("pick-kind").hidden = !entry || !canChangeKind(entry.chapter, entry.starts);
    if (!$("pick-kind").hidden) $("pick-kind").textContent = "Make chapter " + entry.chapter + " a " + otherKind(entry.chapter);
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
  $("pick-clear").onclick = () => pickOnly(null);
  $("pick-chapter").onclick = () => newChapter(pickedIndex());
  // Errors come as a popup: the message at the top of the page would scroll away from the chosen page.
  $("pick-kind").onclick = () => {
    const index = pickedIndex(), page = data.pages[index].number;
    changeKind(chapterStart(index).chapter, (result) => reopen(result, page),
      (text) => MM.tell({ title: "The chapter was not changed", text, bad: true }));
  };
  $("pick-delete").onclick = () => deletePages([...picked]);
  const deletePages = (numbers) => change("delete", { numbers },
    (plan) => ({
      title: "Delete " + numbers.length + (numbers.length === 1 ? " page?" : " pages?"), button: "Delete", danger: true,
      list: [(numbers.length === 1 ? "Page: " : "Pages: ") + ranges(numbers), ...(plan.gone.length ? ["Nothing is left of chapter " + ranges(plan.gone)
        + ", so its marker goes too. The other chapters keep their numbers" + (plan.gone.every(isFull) ? "." : ", only later sub chapters of the same chapter move up.")] : [])],
      note: "The pages are moved to the recycle bin. The " + plan.remaining + " remaining pages are renumbered from 0001.",
    }),
    async (result) => { await load(); $("note").textContent = result.warning; });

  // ---------- the top: what this manga is ----------
  const authorHref = "/author?a=" + enc(author);
  const several = (n, word) => ({ value: String(n), after: " " + word + (n === 1 ? "" : "s") });

  // data.title is the folder name. The real title, the facts and the tags come from the meta.json, when there is one.
  function drawTop() {
    const meta = data.meta, title = MM.meta.title(meta, data.title), chapters = data.pages.map((p) => p.chapter).filter((n) => n !== null);
    const prologue = chapters.includes(PROLOGUE) ? 1 : 0, subs = chapters.filter((n) => !isFull(n)).length, full = chapters.length - subs - prologue;
    const optional = (id, text) => { $(id).textContent = text || ""; $(id).hidden = !text; };
    document.title = title;
    $("title").textContent = $("crumb-title").textContent = title;
    optional("alt-title", meta && meta.japanese !== title && meta.japanese);
    optional("folder", title !== data.title && "Folder: " + data.title);
    $("cover").src = "/thumb?" + query + "&v=" + data.version;
    $("facts").replaceChildren(...[several(data.pages.length, "page"), ...(full ? [several(full, "chapter")] : []),
      ...(subs ? [several(subs, "sub chapter")] : []), ...(prologue ? [several(prologue, "prologue")] : []), ...MM.meta.facts(meta)].map(MM.meta.factItem));
    const tags = MM.meta.renderTags(meta);
    $("tags").hidden = !tags;
    $("tags-count").textContent = tags ? meta.tags.length : "";
    $("tags-list").replaceChildren(...(tags ? [tags] : []));
  }

  $("delete").onclick = async () => {
    if (await MM.deleteManga(author, manga, MM.meta.title(data.meta, data.title))) location.replace(authorHref);
  };

  // ---------- page ----------
  function draw() {
    drawTop();
    $("chapter-list").replaceChildren(...data.chapters.map(chapterRow));
    if (!data.chapters.length) $("chapter-list").append(el("li", { className: "empty" }, "The pages of this manga are not numbered 0001, 0002, ... Use Admin > Convert to WebP and fix page names first."));
    resetArrange();
    if (!data.others.some((o) => o.name === newVersion)) newVersion = null;
    drawReplace();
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

  $("crumb-author").href = authorHref; $("crumb-author").textContent = author || "Library";
  // Coming from the library: go back in history so its scroll position and filter are kept
  $("crumb-author").onclick = (e) => {
    if (e.button || e.ctrlKey || e.shiftKey || e.metaKey) return;          // opens another tab
    try {
      const from = new URL(document.referrer);
      if (from.origin === location.origin && (from.pathname === "/" || from.pathname === "/author") && history.length > 1) {
        e.preventDefault();
        history.back();
      }
    } catch (_) { /* no referrer: follow the normal link */ }
  };
  MM.shortcuts([["/", "Search all manga"]]);
  load().then(() => {
    const [, number, chapter] = location.hash.match(/^#page-(\d+)(-chapter)?$/) || [];      // see reopen
    const page = number && $("page-" + number);
    if (!page) return;
    history.replaceState(history.state, "", location.pathname + location.search);          // a refresh starts with Delete again
    if (chapter) { setMode("chapter"); pickOnly(Number(number)); }
    page.scrollIntoView({ block: "center" });
  }, () => {
    $("crumb-title").textContent = "Not found";
    $("msg").innerHTML = "<strong>Could not load this manga</strong>Was it renamed or deleted? Is the program still running in the terminal?";
    $("msg").hidden = false;
  });
})();
