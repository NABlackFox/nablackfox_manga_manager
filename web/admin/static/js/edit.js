/* edit.js — the page of one manga (/edit?a=...&m=...): what it is, and what all its tools share (MM.edit)

   Every tool has a file of its own: edit-chapters.js (the list, starting a chapter), edit-arrange.js, edit-replace.js,
   edit-pages.js (the pages and the bar at the bottom), edit-big.js (one page as a big picture). A tool puts its draw function
   into edit.draws; it is called whenever the manga was loaded again. */
(() => {
  const { $, enc, params, mangaQuery, getJson, post, store } = MM;
  const author = params.get("a") || "", manga = params.get("m") || "";
  const query = mangaQuery(author, manga);
  let busy = false;

  const PROLOGUE = 0;                                                 // chapter 0, in front of chapter 1. Not counted as a chapter
  const isFull = (chapter) => Number.isInteger(chapter);             // 2 is a full chapter, 2.5 a sub chapter of it
  const chapterName = (chapter) => "Chapter " + chapter + (chapter === PROLOGUE ? " (prologue)" : "");
  const pageLabel = (page) => page.number === null ? page.name : "Page " + page.number;

  const edit = MM.edit = {
    query, send, change, alone, reopen, reload: load, PROLOGUE, isFull, chapterName, pageLabel, oldNames,
    data: null,                      // what the server said about this manga: { title, version, meta, merged, chapters, pages, rearrange, others }
    draws: [],
  };

  // ---------- changing something ----------
  // question: what the server would do -> the popup that asks (see dialog.js). Every request carries the version of the folder
  // that is on the screen, so the server refuses when the folder was changed somewhere else.
  function send(path, step, body) {
    return post("/api/edit/" + path + "/" + step + "?" + query, { ...body, version: edit.data.version });
  }

  // failed: what to do with the error text. Without it, it is shown at the top of the page.
  function change(path, body, question, done, failed = showNote) {
    return alone(async () => {
      if (!await MM.ask(question(await send(path, "plan", body)))) return;
      const result = await send(path, "run", body);
      if (done) await done(result); else await load();
    }, failed);
  }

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

  // An old manga has its chapters in the file names. The first change moves them into meta.json.
  function oldNames(n) {
    return n ? "The chapters move into meta.json: " + n + (n === 1 ? " file name loses" : " file names lose") + " the old -chapter ending." : "";
  }

  // After a change that can rename the folder. page: the page number to go back to. "Edit chapter" stays on, with this page selected.
  async function reopen(result, page = null) {
    const hash = page === null ? "" : "#page-" + page + (edit.pages.mode() === "chapter" ? "-chapter" : "");
    if (result.warning) await MM.tell({ title: "Done, but something is left to do", text: result.warning, bad: true });
    if (result.name !== manga) location.replace("/edit?" + mangaQuery(author, result.name) + hash);     // the folder has a new name now
    else {
      await load();
      if (page !== null && edit.pages.mode() === "chapter") edit.pages.select(page);
    }
  }

  // ---------- the top: what this manga is ----------
  const authorHref = "/author?a=" + enc(author);
  const several = (n, word) => ({ value: String(n), after: " " + word + (n === 1 ? "" : "s") });

  // edit.data.title is the folder name. The real title, the facts and the tags come from the meta.json, when there is one.
  function drawTop() {
    const meta = edit.data.meta, title = MM.meta.title(meta, edit.data.title), chapters = edit.data.pages.map((p) => p.chapter).filter((n) => n !== null);
    const prologue = chapters.includes(PROLOGUE) ? 1 : 0, subs = chapters.filter((n) => !isFull(n)).length, full = chapters.length - subs - prologue;
    const optional = (id, text) => { $(id).textContent = text || ""; $(id).hidden = !text; };
    document.title = title;
    $("title").textContent = $("crumb-title").textContent = title;
    optional("alt-title", meta && meta.japanese !== title && meta.japanese);
    optional("folder", title !== edit.data.title && "Folder: " + edit.data.title);
    $("cover").src = "/thumb?" + query + "&v=" + edit.data.version;
    $("facts").replaceChildren(...[several(edit.data.pages.length, "page"), ...(full ? [several(full, "chapter")] : []),
      ...(subs ? [several(subs, "sub chapter")] : []), ...(prologue ? [several(prologue, "prologue")] : []), ...MM.meta.facts(meta)].map(MM.meta.factItem));
    const tags = MM.meta.renderTags(meta);
    $("tags").hidden = !tags;
    $("tags-count").textContent = tags ? meta.tags.length : "";
    $("tags-list").replaceChildren(...(tags ? [tags] : []));
  }

  $("delete").onclick = async () => {
    if (await MM.deleteManga(author, manga, MM.meta.title(edit.data.meta, edit.data.title))) location.replace(authorHref);
  };

  // ---------- the tools above the pages ----------
  // One button per tool. At most one tool is open, so the pages stay near the top. Which one is remembered in this browser.
  const TOOLS = ["chapters", "arrange", "replace"];
  let open = store.get("edit-tool");

  function drawTools() {
    const { chapters, rearrange, merged } = edit.data;
    // what is wrong has to be visible while the list is closed
    const problem = !chapters.length ? "The pages have no numbers yet" : chapters.some((c) => c.starts.length > 1) ? "A chapter is marked more than once"
      : merged && chapters.some((c) => !c.starts.length) ? "A chapter has no start page" : rearrange ? rearrange.problem || "" : "";
    $("tab-chapters").classList.toggle("problem", Boolean(problem));
    $("tab-chapters").title = problem;
    $("tab-arrange").hidden = !rearrange;
    $("tab-replace").hidden = !merged;
    for (const name of TOOLS) {
      const shown = name === open && !$("tab-" + name).hidden;
      $(name).hidden = !shown;
      $("tab-" + name).setAttribute("aria-expanded", String(shown));
    }
  }
  for (const name of TOOLS) $("tab-" + name).onclick = () => {
    open = open === name ? "" : name;
    store.set("edit-tool", open);
    drawTools();
  };

  // ---------- page ----------
  async function load() {
    const y = window.scrollY;
    edit.data = await getJson("/api/edit?" + query);
    drawTop();
    drawTools();
    edit.draws.forEach((draw) => draw());
    $("main").hidden = false;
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
  MM.shortcuts([["/", "Search the library"]]);
  // when the files of all tools are there
  document.addEventListener("DOMContentLoaded", () => load().then(() => {
    const [, number, chapter] = location.hash.match(/^#page-(\d+)(-chapter)?$/) || [];      // see reopen
    const page = number && $("page-" + number);
    if (!page) return;
    history.replaceState(history.state, "", location.pathname + location.search);          // a refresh starts with Delete again
    if (chapter) { edit.pages.setMode("chapter"); edit.pages.select(Number(number)); }
    page.scrollIntoView({ block: "center" });
  }, () => {
    $("crumb-title").textContent = "Not found";
    $("msg").innerHTML = "<strong>Could not load this manga</strong>Was it renamed or deleted? Is the program still running in the terminal?";
    $("msg").hidden = false;
  }));
})();
