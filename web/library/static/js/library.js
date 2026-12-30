/* library.js — authors page (/) and one author's manga (/author?a=...) */
(() => {
  const { $, enc, params, groupKey, getJson, el } = MM;
  const author = params.get("a");

  const isFiltering = () => $("search").value.trim() !== "";

  // ---------- cards ----------
  // "48 pages · ♥ 13.5K": likes come from meta.json, so only manga that have one show them
  const cardSub = (m) => [
    m.pages + " pages",
    m.meta && m.meta.favorites !== undefined ? "♥ " + MM.meta.compact(m.meta.favorites) : "",
  ].filter(Boolean).join(" · ");

  const mangaCards = (authorName, manga) => manga.map((m) => MM.card({
    author: authorName,
    manga: m.name,
    name: m.name,
    meta: m.meta,
    pages: m.pages,
    version: m.v,
    sub: cardSub(m),
    onDelete: () => {                  // forget it in the cached library and the counts
      const group = shownData && shownData.find((a) => a.name === authorName);
      if (group) group.manga = group.manga.filter((x) => x.name !== m.name);
      if (shownData) writeCache(shownData);
      sections.forEach((sec) => { sec.cards = sec.cards.filter((c) => c.isConnected); });
      render();
    },
  }));

  // ---------- sections ----------
  // One section = one author name followed by that author's manga.
  // On an author page there is a single section with no heading.
  let sections = [];
  let letterLinks = new Map();   // letter -> link in the letter bar
  let runId = 0;                 // bumped on every (re)load so stale fetches are ignored

  const letterOrder = (a, b) => (a === "#" ? 0 : 1) - (b === "#" ? 0 : 1) || (a < b ? -1 : a > b ? 1 : 0);
  const sortAuthors = (list) => list.sort((a, b) =>
    letterOrder(groupKey(a.name), groupKey(b.name))
    || a.name.localeCompare(b.name, undefined, { sensitivity: "base", numeric: true }));

  // The picture that sits directly in the author folder. Without one there is nothing.
  function authorPicture(name) {
    const img = el("img", { className: "author-picture", loading: "lazy", alt: "", src: "/thumb?a=" + enc(name) });
    img.onerror = () => img.remove();
    return img;
  }

  function makeSection(title, href, picture) {
    const count = el("span", { className: "n" }), grid = el("div", { className: "grid" }), box = el("section", { className: "group" });
    const sec = { el: box, grid, count, cards: [], loaded: false, expanded: false, title: title || "", key: groupKey(title || "") };
    if (title === null) box.append(grid);
    else {                           // the library: one row of manga, "Show more" opens the rest
      sec.toggle = el("button", { type: "button", className: "toggle", hidden: true, onclick: () => { sec.expanded = !sec.expanded; applyCollapse(sec); } });
      box.append(el("h2", { className: "group-head" }, ...(picture ? [authorPicture(title)] : []), el("a", { href, title: "Open " + title }, title), count), grid, sec.toggle);
    }
    return sec;
  }

  function fillSection(sec, authorName, manga) {
    sec.cards = mangaCards(authorName, manga);
    sec.grid.append(...sec.cards);
    sec.loaded = true;
    if (tagPanel) tagPanel.invalidate();
  }

  function mount(list) {
    const y = window.scrollY;          // rebuilding the page must not throw you back to the top
    sections = list;
    if (tagPanel) tagPanel.invalidate();
    $("groups").replaceChildren(...list.map((sec) => sec.el));
    window.scrollTo(0, y);
  }

  // ---------- one row per author, with "Show more" ----------
  const columnCount = (grid) => getComputedStyle(grid).gridTemplateColumns.split(" ").length;

  function applyCollapse(sec) {
    if (!sec.toggle || !sec.loaded || sec.el.hidden) return;
    const filtering = isFiltering();
    const matches = sec.cards.filter((c) => !c.hidden);
    const cols = columnCount(sec.grid);
    const collapse = !filtering && !sec.expanded;
    matches.forEach((c, i) => c.classList.toggle("clipped", collapse && i >= cols));

    const extra = matches.length - cols;
    sec.toggle.hidden = filtering || extra <= 0;      // while filtering, everything that matches is shown
    sec.toggle.textContent = sec.expanded ? "Show less" : "Show " + extra + " more";
    sec.toggle.setAttribute("aria-expanded", sec.expanded);
  }

  let resizeTimer = null;
  window.addEventListener("resize", () => {           // the number of columns changes with the window
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => sections.forEach(applyCollapse), 120);
  });

  // ---------- filter + counts ----------
  // The search box understands words, tag:name, -tag:name, artist:, pages:>30 ... (see the top of meta.js).
  // Every card carries what is searched (c.doc: folder name, titles, author, tags ...).
  function render() {
    const query = MM.meta.parse($("search").value);
    let shown = 0, total = 0;
    const letterHasMatch = new Set();

    for (const sec of sections) {
      let visible = 0;
      for (const c of sec.cards) {
        const match = MM.meta.matches(query, c.doc);
        c.hidden = !match;
        if (match) visible++;
      }
      shown += visible;
      total += sec.cards.length;
      sec.el.hidden = sec.loaded && visible === 0;   // empty authors / no match: hide
      sec.count.textContent = !sec.loaded ? "loading..." : isFiltering() ? visible + " / " + sec.cards.length : sec.cards.length;
      if (visible > 0) letterHasMatch.add(sec.key);
    }
    sections.forEach(applyCollapse);
    const allLoaded = sections.every((s) => s.loaded);
    for (const [k, link] of letterLinks) link.classList.toggle("off", !letterHasMatch.has(k) && allLoaded);

    const loading = !allLoaded;
    $("empty").textContent = isFiltering() ? "Nothing matches." : "No manga found.";
    $("empty").hidden = shown > 0 || loading;
    $("count").textContent = (isFiltering() ? shown + " / " + total : total) + " manga" + (loading ? " ..." : "");
    if (tagPanel) tagPanel.update();
  }

  let queued = false;
  function renderSoon() {            // many authors finish loading at once: draw once per frame
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; render(); });
  }

  // ---------- remembered state ----------
  // Library data is cached in localStorage and shown instantly; a fresh copy is fetched in
  // the background and the page is only rebuilt if something changed.
  // The scroll position is remembered per tab in sessionStorage.
  const CACHE_KEY = "library-cache-v4";
  try { localStorage.removeItem("library-cache-v2"); localStorage.removeItem("library-cache-v3"); } catch (_) {}
  const SCROLL_KEY = "scroll:" + location.pathname + location.search;

  function readCache() {
    try {
      const data = JSON.parse(localStorage.getItem(CACHE_KEY));
      return Array.isArray(data) ? data : null;
    } catch (_) { return null; }
  }
  function writeCache(data) { MM.store.set(CACHE_KEY, JSON.stringify(data)); }
  function saveScroll() {
    try { sessionStorage.setItem(SCROLL_KEY, String(Math.round(window.scrollY))); } catch (_) {}
  }
  function restoreScroll() {
    try {
      const y = Number(sessionStorage.getItem(SCROLL_KEY));
      if (y > 0) window.scrollTo(0, y);
    } catch (_) {}
  }
  history.scrollRestoration = "manual";   // restored by hand, after the content exists
  window.addEventListener("pagehide", saveScroll);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") saveScroll(); });

  // ---------- letter bar ----------
  function buildLetterBar() {
    const jump = $("jump");
    jump.replaceChildren();
    letterLinks = new Map();
    const letters = [...new Set(sections.map((sec) => sec.key))].sort(letterOrder);
    for (const k of letters) {
      const link = el("a", { href: "#", onclick: (e) => {
        e.preventDefault();
        const target = sections.find((sec) => sec.key === k && !sec.el.hidden);
        if (!target) return;
        const offset = $("jump").getBoundingClientRect().bottom + 12;
        window.scrollTo({ top: window.scrollY + target.el.getBoundingClientRect().top - offset, behavior: "smooth" });
      } }, k);
      jump.appendChild(link);
      letterLinks.set(k, link);
    }
    jump.hidden = false;
  }

  // ---------- loading the whole library ----------
  // What is on screen right now: [{name, thumb: is there a picture of the author, manga: [{name, pages, meta}]}]
  let shownData = null;

  function showData(data) {
    shownData = data;
    mount(data.map((a) => {
      const sec = makeSection(a.name, "/author?a=" + enc(a.name), a.thumb);
      fillSection(sec, a.name, a.manga);
      return sec;
    }));
    buildLetterBar();
    render();
  }

  // onList(data) / onAuthor(i) let the first-ever load fill in progressively.
  async function fetchAll(id, onList, onAuthor) {
    const authors = await getJson("/api/library");
    if (id !== runId) return null;
    const data = sortAuthors(authors).map((a) => ({ name: a.name, thumb: a.thumb, manga: [] }));
    if (onList) onList(data);

    let next = 0, complete = true;
    const gone = new Set();             // authors deleted while we were loading
    const worker = async () => {
      while (next < data.length) {
        const i = next++;
        try {
          data[i].manga = (await getJson("/api/author?a=" + enc(data[i].name))).manga;
          if (id !== runId) return;
        } catch (err) {
          if (err.status === 404) gone.add(i);
          else complete = false;        // a failed author: never cache a partial library
        }
        if (onAuthor) onAuthor(i);
      }
    };
    await Promise.all(Array.from({ length: 6 }, worker));
    return id === runId ? { data: data.filter((_, i) => !gone.has(i)), complete } : null;
  }

  // Fetch fresh data quietly; rebuild the page (keeping the scroll position) only if it changed.
  async function revalidate(id) {
    const res = await fetchAll(id);
    if (!res) return;
    if (res.complete) writeCache(res.data);
    if (JSON.stringify(res.data) !== JSON.stringify(shownData)) showData(res.data);
  }

  async function loadLibrary(id) {
    document.title = "Library";
    const cached = readCache();
    if (cached) {                       // instant: no loading, back where you were
      showData(cached);
      restoreScroll();
      return revalidate(id);
    }

    // very first visit: no cache yet, so fill the sections in as they arrive
    let live = null;
    const res = await fetchAll(
      id,
      (data) => {
        live = data;
        mount(data.map((a) => makeSection(a.name, "/author?a=" + enc(a.name), a.thumb)));
        buildLetterBar();
        render();
      },
      (i) => { fillSection(sections[i], live[i].name, live[i].manga); renderSoon(); }
    );
    if (!res) return;
    shownData = res.data;
    if (res.complete) writeCache(res.data);
    render();
    restoreScroll();
  }

  // Who to search for on the site. Never the folder name, which can differ from the name on the site:
  // the first manga with a meta.json decides. Its artist, or its group when it names no artist.
  function siteSearch(manga) {
    const first = manga.find((m) => m.meta);
    const tags = first ? MM.meta.tagsOf(first.meta) : [];
    return tags.find((t) => t.type === "artist") || tags.find((t) => t.type === "group");
  }

  async function loadAuthor(id) {
    let data;
    try { data = await getJson("/api/author?a=" + enc(author)); }
    catch (_) {
      $("heading").textContent = "Author not found";
      $("empty").textContent = "That author folder no longer exists.";
      $("empty").hidden = false;
      return;
    }
    if (id !== runId) return;
    document.title = data.name;
    $("heading").replaceChildren(...(data.thumb ? [authorPicture(data.name)] : []), data.name);
    $("crumbs").hidden = false;
    $("crumb-author").textContent = data.name;
    $("author-tools").hidden = false;
    $("zips-link").hidden = !data.zips;                 // only there while this author has zips to unzip
    $("zips-link").textContent = "Unzip " + data.zips + (data.zips === 1 ? " zip" : " zips");
    const who = siteSearch(data.manga);
    $("site-link").hidden = !who;
    if (who) {
      $("site-link").href = "/download?kind=" + who.type + "&name=" + enc(who.label);
      $("site-link").title = (who.type === "artist" ? "Artist: " : "Group: ") + who.label;
    }

    const sec = makeSection(null);
    fillSection(sec, data.name, data.manga);
    mount([sec]);
    render();
    merge.close();
    restoreScroll();
  }

  function start() {
    const id = ++runId;
    return author === null ? loadLibrary(id) : loadAuthor(id);
  }

  const merge = MM.mergeMode({ author, onDone: start });

  // ---------- tag filter panel ----------
  // It reads the cards that are loaded and edits the search box, so the search box stays the one place the filter lives.
  const tagPanel = MM.tagPanel({
    input: $("search"),
    cards: () => sections.flatMap((s) => s.cards),
    loaded: () => sections.length > 0 && sections.every((s) => s.loaded),
    onChange: render,
  });

  // ---------- events ----------
  $("search").value = params.get("q") || "";     // /?q=... comes from the search box on other pages and from tags
  $("search").addEventListener("input", render);
  // Enter with exactly one match opens it (in merge mode it selects it)
  $("search").addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    const hits = sections.flatMap((s) => s.el.hidden ? [] : s.cards.filter((c) => !c.hidden));
    if (hits.length === 1) hits[0].querySelector(".card-link").click();
  });
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "Escape") { $("search").value = ""; $("search").blur(); render(); }
    else if (e.key === "t" && !MM.isTyping()) tagPanel.toggle();
  });
  MM.shortcuts([["/", "Search manga, authors and tags"], ["Enter", "Open the match (when only one is left)"],
    ["Esc", "Clear the search"], ["t", "Show / hide the tag filter"],
    ...MM.meta.searchHelp]);
  // back from another page: show what changed there (deleted, merged, new chapters)
  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    if (author === null) revalidate(++runId); else start();
  });

  start().catch(() => {
    $("empty").textContent = "Could not load. Is the program still running in the terminal?";
    $("empty").hidden = false;
  });
})();