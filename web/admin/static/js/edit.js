/* edit.js — change one manga (/edit?a=...&m=...) */
(() => {
  const { $, enc, params, mangaQuery, getJson, post, el } = MM;
  const author = params.get("a") || "", manga = params.get("m") || "";
  const query = mangaQuery(author, manga);
  let data = null;                 // what the server said about this manga: { title, version, merged, chapters, pages, others }
  let busy = false;

  // ---------- changing something ----------
  // question: what the server would do -> the popup that asks (see dialog.js). Every request carries the version of the folder
  // that is on the screen, so the server refuses when the folder was changed somewhere else.
  async function change(path, body, question, done) {
    if (busy) return;
    busy = true; $("note").textContent = ""; document.body.classList.add("busy");
    try {
      const send = (step) => post("/api/edit/" + path + "/" + step + "?" + query, { ...body, version: data.version });
      if (!await MM.ask(question(await send("plan")))) return;
      const result = await send("run");
      if (done) await done(result); else await load();
    } catch (error) {
      $("note").textContent = error.message;
      $("note").scrollIntoView({ block: "center" });
    } finally { busy = false; document.body.classList.remove("busy"); }
  }

  // ---------- chapters ----------
  // An old manga has its chapters in the file names. The first change moves them into meta.json.
  const oldNames = (n) => n ? "The chapters move into meta.json: " + n + (n === 1 ? " file name loses" : " file names lose") + " the old -chapter ending." : "";

  const isFull = (chapter) => Number.isInteger(chapter);             // 2 is a full chapter, 2.5 a sub chapter of it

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
    return el("li", {}, el("span", {}, "Chapter " + chapter), el("label", {}, "starts at page ", input), button, ...(kind ? [kind] : []), el("span", { className: "row-state" }, state));
  }

  // "Make sub chapter" (3 becomes 2.5) or "Make full chapter" (2.5 becomes 3). The first chapter can only be a full one.
  function kindButton(chapter, starts) {
    const sub = isFull(chapter);                         // what it becomes
    if (!starts.length || (sub && chapter === data.chapters[0].chapter)) return null;
    const word = sub ? "sub chapter" : "full chapter";
    return el("button", { type: "button", className: "btn ghost", onclick: () => change("kind", { chapter, sub },
      (plan) => ({
        title: "Make chapter " + chapter + " a " + word + "?", button: "Make " + word,
        text: "It becomes chapter " + plan.number + (plan.lines.length > 1 ? ", and other chapters get new numbers." : "."), list: plan.lines,
        note: [plan.name ? "New folder name: " + plan.name + "." : plan.taken ? 'The folder keeps its name, because "' + plan.taken + '" already exists.' : "",
          oldNames(plan.old_names)].filter(Boolean).join(" "),
      }), reopen) }, "Make " + word);
  }

  // After a change that can rename the folder.
  async function reopen(result) {
    if (result.warning) await MM.tell({ title: "Done, but something is left to do", text: result.warning, bad: true });
    if (result.name !== manga) location.replace("/edit?" + mangaQuery(author, result.name));     // the folder has a new name now
    else await load();
  }

  // ---------- adding, inserting and replacing chapters ----------
  let order = [];                  // names of the chosen folders, in reading order

  function drawAdd() {
    const action = $("add-action").value, single = action === "replace";
    if (single) order = order.slice(0, 1);
    const full = data.chapters.map((c) => c.chapter).filter(isFull), last = full.length;
    $("add-form").hidden = !data.merged || !data.others.length;
    $("add-hint").textContent = !data.merged ? "Only for a merged manga (its name ends in Chapters 1-N). To make one, use Merge mode on the author page."
      : !data.others.length ? "This author has no other folder to take chapters from."
      : "Takes the pages of other folders of this author. The manga is renamed to match its new number of chapters.";
    const numbers = action === "insert" ? [...full, last + 1] : data.chapters.map((c) => c.chapter), before = $("add-chapter").value;
    $("add-chapter").hidden = action === "add";
    $("add-chapter").replaceChildren(...numbers.map((n) => el("option", { value: n },
      n + (n > last && isFull(n) ? " (at the end)" : action === "insert" ? " (" + n + (last > n ? "-" + last : "") + " move up)" : ""))));
    if (before && numbers.includes(Number(before))) $("add-chapter").value = before;

    const find = $("add-find").value.trim().toLowerCase();
    const free = data.others.filter((o) => !order.includes(o.name) && o.name.toLowerCase().includes(find));
    $("add-others").replaceChildren(...free.map((o) => el("li", {},
      el("button", { type: "button", onclick: () => { order = single ? [o.name] : [...order, o.name]; drawAdd(); } },
        el("span", {}, o.name), el("small", {}, o.pages + " pages" + (o.merged ? ", merged" : ""))))));
    if (!free.length) $("add-others").append(el("li", { className: "empty" }, "Nothing here."));

    $("add-order-title").textContent = single ? "New version of the chapter" : "Chapters to add, in this order";
    const swap = (i, j) => { [order[i], order[j]] = [order[j], order[i]]; drawAdd(); };
    const small = (text, title, disabled, onclick) => el("button", { type: "button", className: "mini", title, disabled, onclick }, text);
    $("add-order").replaceChildren(...order.map((name, i) => el("li", {}, el("span", {}, name),
      small("↑", "Move up", i === 0, () => swap(i, i - 1)), small("↓", "Move down", i === order.length - 1, () => swap(i, i + 1)),
      small("×", "Take out", false, () => { order.splice(i, 1); drawAdd(); }))));
    if (!order.length) $("add-order").append(el("li", { className: "empty" }, "Click a folder on the left."));
    $("add-run").disabled = !order.length;
  }

  $("add-action").onchange = drawAdd;
  $("add-find").oninput = drawAdd;
  $("add-run").onclick = () => change("chapters", { action: $("add-action").value, chapter: $("add-chapter").value, names: order },
    (plan) => {
      const [title, button] = { add: ["Add these chapters?", "Add"], insert: ["Insert these chapters?", "Insert"],
                                replace: ["Replace this chapter?", "Replace"] }[$("add-action").value];
      return {
        title, button, list: plan.lines,
        note: (plan.name ? "New name: " + plan.name + "\n\n" : plan.keeps_name ? "" : "The folder keeps its name, because the new one is taken.\n\n")
          + "Afterwards " + (plan.keeps_name ? "the old pages of this chapter and " : "") + "these folders are moved to the recycle bin:\n"
          + plan.recycled.map((n) => "• " + n).join("\n"),
      };
    },
    async (result) => {
      order = [];
      await reopen(result);
    });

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
    (plan) => ({
      title: "Delete " + picked.size + (picked.size === 1 ? " page?" : " pages?"), button: "Delete", danger: true,
      list: ["Pages: " + ranges(picked), ...(plan.gone.length ? ["Nothing is left of chapter " + ranges(plan.gone)
        + ", so its marker goes too. The other chapters keep their numbers" + (plan.gone.every(isFull) ? "." : ", only later sub chapters of the same chapter move up.")] : [])],
      note: "The pages are moved to the recycle bin. The " + plan.remaining + " remaining pages are renumbered from 0001.",
    }),
    async (result) => { await load(); $("note").textContent = result.warning; });

  // ---------- page ----------
  function draw() {
    document.title = "Edit " + data.title;
    $("title").textContent = data.title;
    $("chapter-list").replaceChildren(...data.chapters.map(chapterRow));
    if (!data.chapters.length) $("chapter-list").append(el("li", { className: "empty" }, "The pages of this manga are not numbered 0001, 0002, ... Use Admin > Convert to WebP and fix page names first."));
    order = order.filter((name) => data.others.some((o) => o.name === name));
    drawAdd();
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
