/* download.js — the Download page (/download): connect to the site, search, see the newest manga or those of my authors, preview, download */
(() => {
  const { $, getJson, post, el, about, store, params } = MM;
  const OFFLINE = "Nothing is sent to the site until you press Connect.";

  // state: [look, title, text, button]
  const STATES = {
    off: () => ["off", "Not connected", OFFLINE, "Connect"],
    connecting: (s) => ["busy", "Connecting, try " + s.number + " of " + s.of, "The site often needs a few tries.", "Cancel"],
    connected: (s) => ["on", "Connected", "The site answered in " + s.seconds.toFixed(1) + " s and accepted your API key.", "Disconnect"],
    unreachable: () => ["bad", "The site could not be reached", "It may be down or unstable right now. Try again later.", "Connect"],
    unsafe: () => ["bad", "Stopped: this may not be the real site", "Its certificate is not valid, so your API key was not sent. Something on your network may be in between.", "Connect"],
    bad_key: () => ["bad", "The API key does not work", "Check NHENTAI_API_KEY in the .env file, then restart the program.", "Connect"],
    refused: () => ["bad", "The site refused the request", "It may be blocking your network, or the API key may not be allowed to do this.", "Connect"],
    busy: (s) => ["bad", "Too many requests", "The site asks you to wait " + s.wait + " seconds.", null],
    problem: (s) => ["bad", "The site has a problem", (s.status ? "It answered with error " + s.status + ". " : "") + "Try again later.", "Connect"],
    no_key: () => ["off", "No API key", "Add a line NHENTAI_API_KEY=your key to the .env file next to main.py, then restart the program.", null],
  };
  let current = "", timer = 0, asked = 0;

  function show(answer) {
    const [look, title, text, button] = STATES[answer.state](answer);
    current = answer.state;
    $("connect").dataset.look = look;
    if ($("state").textContent !== title) $("state").textContent = title;
    if ($("detail").textContent !== text) $("detail").textContent = text;
    $("switch").hidden = !button;
    $("switch").textContent = button || "";
    $("switch").classList.toggle("ghost", button !== "Connect");
    updateButtons();
    if (current !== "connected") closeSuggestions();
    clearTimeout(timer);
    if (current === "connecting" || current === "busy") timer = setTimeout(refresh, 500);     // only then something changes by itself
  }

  // An answer is only shown when nothing newer was asked meanwhile
  async function ask(question) {
    const mine = ++asked;
    try {
      const answer = await question;
      if (mine === asked) show(answer);
    } catch (_) {
      if (mine !== asked) return;
      clearTimeout(timer);
      current = "";
      updateButtons();
      $("connect").dataset.look = "bad";
      $("state").textContent = "Lost contact with the program";
      $("detail").textContent = "Is it still running in the terminal? Then reload this page.";
      $("switch").hidden = true;
    }
  }
  const refresh = () => ask(getJson("/api/download/state"));       // asks only this program, never the site

  $("switch").onclick = async () => {
    $("switch").disabled = true;
    await ask(post("/api/download/" + (current === "connecting" || current === "connected" ? "disconnect" : "connect")));
    refreshList();                    // Disconnect stops the downloads
    $("switch").disabled = false;
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { refresh(); refreshList(); } });   // another tab may have changed it

  // ---------- search ----------
  let searching = false;
  let checking = null;                // while the authors are asked for new manga: the view.check of it

  function updateButtons() {
    const ready = current === "connected" && !searching;
    $("go").disabled = $("recent").disabled = $("more").disabled = !ready;
    $("authors").disabled = !ready || Boolean(checking);
    $("authors").textContent = checking ? "Checking my authors…" : "New from my authors";
    if (shown && shown.check) $("check-switch").disabled = shown.check === checking ? checking.stopping : Boolean(checking) || current !== "connected";
    document.querySelectorAll(".preview-makers button").forEach((button) => { button.disabled = !ready; });
    $("download").disabled = $("resume").disabled = current !== "connected";
    $("jobs").querySelectorAll("button").forEach((button) => { button.disabled = current !== "connected"; });
    $("go").textContent = searching ? "Searching…" : "Search";
    $("more").textContent = searching ? "Loading…" : "Load more";
  }

  function note(text, bad) {
    $("note").textContent = text;
    $("note").classList.toggle("bad", Boolean(bad));
  }

  // Drawn here, because Windows has no flags among its emojis
  const star = (x, y, r) => '<path fill="#ffde00" d="M' + Array.from({ length: 10 }, (_, i) => {
    const angle = Math.PI * (i / 5 - 0.5), radius = i % 2 ? r * 0.38 : r;
    return (x + radius * Math.cos(angle)).toFixed(2) + " " + (y + radius * Math.sin(angle)).toFixed(2);
  }).join("L") + 'z"/>';
  const FLAGS = {
    japanese: ["Japanese", '<path fill="#fff" d="M0 0h30v20H0z"/><circle cx="15" cy="10" r="6" fill="#bc002d"/>'],
    chinese: ["Chinese", '<path fill="#de2910" d="M0 0h30v20H0z"/>' + star(6, 6, 4) + [[12, 2], [14, 4.5], [14, 7.5], [12, 10]].map(([x, y]) => star(x, y, 1.4)).join("")],
    english: ["English", '<path fill="#012169" d="M0 0h30v20H0z"/><path stroke="#fff" stroke-width="4" d="M0 0l30 20M30 0L0 20"/>' +
      '<path stroke="#c8102e" stroke-width="1.6" d="M0 0l30 20M30 0L0 20"/><path stroke="#fff" stroke-width="6.6" d="M15 0v20M0 10h30"/>' +
      '<path stroke="#c8102e" stroke-width="4" d="M15 0v20M0 10h30"/>'],
  };
  function flag(language) {
    const [name, drawing] = FLAGS[language];
    const box = el("span", { className: "flag", title: name, innerHTML: '<svg viewBox="0 0 30 20" aria-hidden="true">' + drawing + "</svg>" });
    box.setAttribute("role", "img"); box.setAttribute("aria-label", name);
    return box;
  }

  // ---------- remembered in this browser ----------
  const KEPT = "mm:download";
  let kept = {};                      // kind, sort, language, hide, account, mine
  try { kept = JSON.parse(store.get(KEPT)) || {}; } catch (_) {}

  // ---------- views ----------
  // Every search, and the newest manga, is a view of its own: a list that stays as it is while another one is shown. So going back,
  // also with the Back button of the browser, shows the same manga at the same place, and the site is not asked again.
  // view: { id, question, title, from: the view that Back goes to, grid, cards: id -> the card, page, hidden, total, more, top,
  //         onlyMine: show only the authors of the library, last: where the newest manga began the last time,
  //         check: only for the new manga from my authors, see below. There onlyMine shows only what is newer than what is here }
  const views = new Map();            // id -> view: the one that is shown and those behind it
  let shown = null, viewNumber = 0;
  history.scrollRestoration = "manual";        // the place is remembered here

  const newView = (question) => ({
    id: Date.now() + "-" + (++viewNumber),     // the browser remembers it longer than this page lives
    question, title: (question.recent ? "Recent manga" : question.authors ? "New from my authors" : question.text) + (typedLanguage(question) ? "" : question.language ? " in " + FLAGS[question.language][0] : $("language").value ? " in all languages" : "")
      + (question.sort && question.sort !== "date" ? ", " + $("sort").querySelector('[value="' + question.sort + '"]').textContent.toLowerCase() : ""),
    from: null, grid: el("div", { className: "grid" }), cards: new Map(), page: 0, hidden: 0, total: null, more: false, top: null,
    onlyMine: Boolean(question.recent && kept.mine || question.authors), last: null, check: null,
  });

  // A language that is typed in the search itself counts, not the one of the list. Core has the same rule
  const typedLanguage = (question) => question.kind === "site" && /(^|\s)language:/i.test(question.text);

  // A new view. It becomes a step in the browser, or takes over the step of the preview it was opened from
  function openView(view) {
    const instead = !shown || closePreview;
    if (closePreview) closePreview(true);
    view.from = shown;
    history[instead ? "replaceState" : "pushState"]({ view: view.id }, "");
    views.clear();                             // the ones only the Forward button could reach are gone now
    for (let one = view; one; one = one.from) views.set(one.id, one);
    showView(view);
  }

  function showView(view) {
    if (view === shown) return;
    if (shown) shown.top = shown.grid.getBoundingClientRect().top;
    shown = view;
    $("results").hidden = !view;
    $("grid").replaceChildren(...(view ? [view.grid] : []));
    note("");
    showCount();
    if (!view) return;
    // the order and the language stay as they were chosen, for the next search. The title says what is shown
    if (view.question.kind) { $("kind").value = view.question.kind; $("text").value = view.question.text; showKind(); }
    // measured from the list itself, because what is above it may be higher or lower now
    if (view.top !== null) window.scrollBy({ top: view.grid.getBoundingClientRect().top - view.top, behavior: "instant" });
    else if ($("results").getBoundingClientRect().top < 0) $("results").scrollIntoView({ behavior: "instant" });
  }

  function showCount() {
    $("more").hidden = !shown || !shown.more;
    if (!shown) return;
    const count = shown.cards.size, mine = [...shown.cards.values()].filter((card) => card.mine).length;
    $("heading").textContent = shown.title;
    $("only-mine").setAttribute("aria-pressed", shown.onlyMine);
    $("only-mine").textContent = shown.check ? "Only newer ones" : "Only my authors";
    $("only-mine").title = shown.check ? "Show only what is newer than the newest manga you have of that author" : "Show only manga by authors who have a folder in the library";
    shown.grid.classList.toggle("only-mine", shown.onlyMine);
    $("back").hidden = !shown.from;
    $("back").textContent = shown.from ? "← Back to " + shown.from.title : "";
    showCheck(mine, count - mine);
    if (shown.check) return;
    $("count").textContent = (shown.onlyMine ? mine + " by my authors, in " : "") + count + (shown.total ? " of " + shown.total.toLocaleString("en") : "") + " manga"
      + (shown.hidden ? ", " + shown.hidden + " hidden" : "");
    note(count ? (shown.onlyMine && !mine ? "Nothing here is by an author who has a folder in the library." + (shown.more ? " Load more looks further." : "") : "") : shown.hidden ? "Everything here was hidden by your filter." :
      shown.question.recent ? "The site shows no manga here." : shown.question.kind === "site" ? "Nothing was found. Check the spelling, and that names of more than one word are in quotes." : "Nothing was found. Check the spelling, or try Any text.");
  }

  window.addEventListener("popstate", (event) => {
    if (closePreview) closePreview(true);
    const view = views.get(event.state && event.state.view) || null;
    showView(view);
    if (!view) note("These results are gone, because the page was loaded again.");
  });
  $("back").onclick = () => history.back();
  $("only-mine").onclick = () => {
    shown.onlyMine = !shown.onlyMine;
    if (shown.question.recent) { kept.mine = shown.onlyMine; store.set(KEPT, JSON.stringify(kept)); }        // a search starts with everything
    showCount();
  };

  // ---------- where the newest manga began the last time ----------
  // Remembered in this browser, for every language: the highest number of the first page, and when that was. It stays the same
  // until the page is loaded again, so pressing Show recent twice does not move the line to the top.
  const LAST = "mm:download-last";
  const lastTimes = {};               // language -> { id, at } or null

  function rememberFirst(view, manga) {
    const language = view.question.language, highest = Math.max(...manga.map((one) => one.id));
    let all = {};
    try { all = JSON.parse(store.get(LAST)) || {}; } catch (_) {}
    if (!(language in lastTimes)) lastTimes[language] = all[language] && Number.isInteger(all[language].id) ? all[language] : null;
    view.last = lastTimes[language];
    if (manga.length) store.set(LAST, JSON.stringify({ ...all, [language]: { id: highest, at: Date.now() } }));
  }

  function lastLine(view) {
    const when = new Date(view.last.at).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
    view.last = null;                 // only once in a list
    return el("div", { className: "last-time" }, "The list began here the last time, on " + when);
  }

  // ---------- new manga from my authors ----------
  // The page asks for one author after the other, slowly, so it takes minutes and ends when the page is closed. It goes on while
  // another view is shown, as long as Back can return to this one.
  // check: { left: [author], total, seconds: for all of them, unknown: [author who cannot be checked], failed: [author],
  //          full: [author with more new manga than fit], now: what it is doing, problem, stopping }
  const IN_A_ROW = 3;                 // so many authors with a problem mean that the site has one
  let wake = null;                    // ends the waiting

  const some = (names) => names.slice(0, 12).join(", ") + (names.length > 12 ? " and " + (names.length - 12) + " more" : "");
  const authorsOf = (number) => number + (number === 1 ? " author" : " authors");

  // newer, older: how many manga of the view
  function showCheck(newer, older) {
    const check = shown.check, running = check && check === checking;
    $("check").hidden = !check;
    if (!check) return;
    $("count").textContent = newer + " newer" + (shown.onlyMine ? "" : ", " + older + " older") + (shown.hidden ? ", " + shown.hidden + " hidden" : "");
    const done = check.total - check.left.length;
    $("check-bar").style.width = done / check.total * 100 + "%";
    $("check-meter").hidden = !check.left.length;
    $("check-switch").hidden = !check.left.length && !running;
    $("check-switch").textContent = running ? (check.stopping ? "Stopping…" : "Stop") : "Go on";
    const text = running ? [check.now + " " + done + " of " + check.total + " done, " + about(check.seconds * check.left.length / check.total) + " left.",
      "You can use this page meanwhile, but leave it open."] : [
      check.problem,
      check.left.length ? "Checked " + done + " of " + authorsOf(check.total) + "." : check.total === 1 ? "The author was checked." : "All " + authorsOf(check.total) + " were checked.",
      newer || !done ? "" : check.left.length ? "Nothing newer so far." : "Nothing is newer than what you have.",
      older && shown.onlyMine ? older + " older manga you do not have are not shown. Switch off Only newer ones to see them." : "",
      check.failed.length ? "Not checked, because the site had a problem with them: " + some(check.failed) : "",
      check.full.length ? "Only the newest 25 are here, search for the author to see the rest: " + some(check.full) : "",
      check.unknown.length ? "Cannot be checked, because their manga have no artist or group tag: " + some(check.unknown) + ". Fill in manga info on the Admin page can get these tags." : ""];
    const joined = text.filter(Boolean).join("\n");
    if ($("check-text").textContent !== joined) $("check-text").textContent = joined;
    updateButtons();
  }

  async function checkAuthors(view) {
    const check = checking = view.check, draw = () => { if (view === shown) showCount(); };
    let inARow = 0;
    Object.assign(check, { failed: [], problem: "", stopping: false });
    while (check.left.length && !check.stopping && views.has(view.id)) {
      const author = check.left[0];
      check.now = "Checking " + author + "…";
      updateButtons(); draw();
      let answer;
      try { answer = await post("/api/download/authors/run", { ...view.question, author }); }
      catch (error) { check.problem = error.message; break; }
      if (answer.wait) {
        check.now = "Waiting a moment, so the site is not asked too often.";
        draw();
        if (!check.stopping) await new Promise((done) => { wake = done; setTimeout(done, answer.wait * 1000); });
        continue;
      }
      check.left.shift();
      if (answer.failed) {
        check.failed.push(author);
        if (++inARow < IN_A_ROW) continue;
        check.problem = answer.failed;
        break;
      }
      inARow = 0;
      if (answer.more) check.full.push(author);
      view.hidden += answer.hidden;
      for (const manga of answer.manga) {
        const there = view.cards.get(manga.id);            // made by two of the authors
        if (!there) view.grid.append(card(view, manga));
        else if (manga.newer) { there.mine = true; there.box.classList.add("mine"); }
      }
    }
    check.left.push(...check.failed);                      // Go on tries them again
    checking = null;
    updateButtons(); draw();
    refresh();                                             // the connection may have ended
  }

  $("check-switch").onclick = () => {
    if (shown.check !== checking) return checkAuthors(shown);
    checking.stopping = true;                              // the one that is being asked for is still finished
    if (wake) wake();
    showCount();
  };

  $("authors").onclick = async () => {
    checking = {}; updateButtons(); note("");
    let plan, problem = "";
    try { plan = await post("/api/download/authors/plan"); } catch (error) { problem = error.message; }
    checking = null; updateButtons();
    if (plan && !plan.authors.length) problem = "None of your authors can be checked, because their manga have no artist or group tag. Fill in manga info on the Admin page can get these tags.";
    if (problem) return note(problem, true);
    const view = newView({ authors: true, language: $("language").value, ...filter() });
    view.check = { left: plan.authors, total: plan.authors.length, seconds: plan.seconds, unknown: plan.unknown, failed: [], full: [], now: "", problem: "", stopping: false };
    openView(view);
    checkAuthors(view);
  };

  const siteUrl = (id) => "https://nhentai.net/g/" + id + "/";

  // ---------- preview ----------
  // The small pictures of all pages, in a window over the results. The page behind stays as it is. Only small ones on purpose:
  // this is for choosing, not for reading. The Back button of the browser closes it too, instead of leaving the page.
  // A click on an artist or a group searches for it, and going back from there leads to the results again.
  let closePreview = null;            // only while it is open. closePreview(true): the step below is already taken away, or used

  async function showPreview(manga) {
    if (closePreview) return;
    const body = el("div", { className: "preview-body" }, el("p", { className: "preview-note" }, "Loading…"));
    body.tabIndex = 0;                // so the arrow keys can scroll it
    const choose = el("button", { type: "button", className: "btn", onclick: () => { select(manga.id, !picked.has(manga.id)); showChosen(); } });
    const showChosen = () => {
      choose.textContent = picked.has(manga.id) ? "✓ Selected" : "Select for download";
      choose.classList.toggle("ghost", picked.has(manga.id));
    };
    showChosen();
    const dialog = el("dialog", { className: "preview", tabIndex: -1 },
      el("div", { className: "preview-bar" }, el("h2", { title: manga.title }, manga.title),
        el("a", { className: "linklike", href: siteUrl(manga.id), target: "_blank", rel: "noopener noreferrer" }, "Open on the site"),
        choose, el("button", { type: "button", className: "btn ghost", onclick: () => dialog.close() }, "Close")),
      body);
    dialog.setAttribute("aria-label", "Preview of " + manga.title);

    const problem = el("p", { className: "preview-problem" });
    problem.setAttribute("role", "status");
    const maker = (kind) => (name) => el("button", { type: "button", className: "chip", title: "Search for this " + (kind === "text" ? "name" : kind), onclick: async () => {
      const now = shown.question;
      const same = now.kind === kind && now.text.toLowerCase() === name.toLowerCase() && !now.language;
      if (same) return dialog.close();                   // these are the results behind
      problem.textContent = "Searching for " + name + "…";
      problem.classList.remove("bad");
      const error = await search({ text: name, kind, ...filter() }, () => dialog.open);
      if (!error) return;
      problem.textContent = error;
      problem.classList.add("bad");
    } }, name);
    const makers = (word, kind, names) => names.length ? [el("span", {}, word), ...names.map(maker(kind))] : [];

    // Everything else the site says about it. A click on a tag hides manga with it, from the next search on: it only edits the
    // Hide tags box. A name with a comma in it cannot stand there.
    const KIND = { parody: "Parody", character: "Characters", language: "Language", tag: "Tags" };
    function tagChip(name) {
      const isHidden = () => hiddenTags().some((one) => one.toLowerCase() === name.toLowerCase());
      const chip = el("button", { type: "button", className: "chip small", disabled: name.includes(","), onclick: () => {
        const rest = hiddenTags().filter((one) => one.toLowerCase() !== name.toLowerCase());
        $("hide").value = (isHidden() ? rest : [...rest, name]).join(", ");
        $("hide").dispatchEvent(new Event("input"));     // so it is remembered
        look();
      } }, name);
      const look = () => {
        chip.setAttribute("aria-pressed", isHidden());
        chip.title = isHidden() ? "Hidden from the next search on. Click to show it again." : "Click to hide manga with this tag, from the next search on";
      };
      look();
      return chip;
    }
    function about({ tags, uploaded, favorites }) {
      const facts = [uploaded ? new Date(uploaded * 1000).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "",
        favorites === null ? "" : "♥ " + favorites.toLocaleString("en")].filter(Boolean).join(" · ");
      const rows = tags.map(([kind, names]) => el("div", {}, el("b", {}, KIND[kind]), ...(kind === "tag" ? names.map(tagChip) : [names.join(", ")])));
      return facts || rows.length ? [el("div", { className: "preview-about" }, ...(facts ? [el("div", {}, facts)] : []), ...rows)] : [];
    }

    let wentBack = false;
    closePreview = (back) => { wentBack = back; dialog.close(); };
    MM.closesOutside(dialog);
    dialog.onkeydown = (e) => e.stopPropagation();       // the shortcuts of the page behind must not see any key
    dialog.onclose = () => {
      closePreview = null;
      dialog.querySelectorAll("img").forEach((img) => img.removeAttribute("src"));       // do not load the rest
      dialog.remove();
      if (!wentBack) history.back();                     // takes away the step made below
      refresh();                                         // the connection may have ended
    };
    document.body.append(dialog);
    history.pushState(history.state, "");
    dialog.showModal();
    body.focus();

    try {
      const found = await post("/api/download/preview", { id: manga.id });
      const { pages, artists, groups, from_title: inTitle } = found;
      if (!dialog.isConnected) return;
      // names that are only in the title have no tag, so just a search for any text can find them
      const who = [...makers(artists.length > 1 ? "Artists" : "Artist", "artist", artists), ...makers(groups.length > 1 ? "Groups" : "Group", "group", groups),
        ...makers("From the title", "text", inTitle)];
      body.before(el("div", { className: "preview-makers" }, ...(who.length ? who : ["The site names no artist or group for this one."]), problem));
      updateButtons();
      body.replaceChildren(...about(found), el("div", { className: "preview-grid" }, ...pages.map((there, i) => {
        const box = el("div", { className: "preview-page" });
        if (there) {
          const img = el("img", { loading: "lazy", alt: "Page " + (i + 1), src: "/api/download/thumb?id=" + manga.id + "&page=" + (i + 1) });
          img.onerror = () => img.remove();
          box.append(img);
        }
        return el("div", {}, box, el("div", { className: "preview-number" }, i + 1));
      })));
    } catch (error) {
      body.replaceChildren(el("p", { className: "preview-note bad" }, error.message));
    }
  }

  // A click opens the preview. It is still a link, so Ctrl-click and the middle button open the manga on the site
  function card(view, manga) {
    const cover = el("div", { className: "cover" }, el("div", { className: "initial" }, (manga.title.trim()[0] || "?").toUpperCase()));
    if (manga.cover) {
      const img = el("img", { loading: "lazy", alt: "", src: "/api/download/cover?id=" + manga.id });
      img.onload = () => cover.querySelector(".initial").remove();
      img.onerror = () => img.remove();
      cover.append(img);
    }
    if (FLAGS[manga.language]) cover.append(flag(manga.language));
    const mine = view.check ? manga.newer : Boolean(manga.author);
    const facts = [manga.pages + " pages", "♥ " + manga.favorites.toLocaleString("en"), "#" + manga.id].join(" · ");
    const box = el("div", { className: "card" + (mine ? " mine" : "") },
      el("a", { className: "card-link", href: siteUrl(manga.id), target: "_blank", rel: "noopener noreferrer", onclick: (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault(); showPreview(manga);
      } },
        cover, el("div", { className: "name", title: manga.title }, manga.title), el("div", { className: "sub" }, facts),
        ...(manga.author ? [el("div", { className: "by", title: "This author has a folder in the library" }, "★ " + manga.author)] : [])));
    const tick = el("button", { type: "button", className: "tick", title: "Select for download", onclick: () => select(manga.id, !picked.has(manga.id)) }, "✓");
    tick.setAttribute("aria-label", "Select " + manga.title);
    box.append(tick);
    view.cards.set(manga.id, { box, cover, tick, have: null, mine });
    if (manga.have) mark(view, manga.id, manga.have);
    showPicked(view, manga.id);
    return box;
  }

  // ---------- choosing ----------
  const picked = new Set();           // of all views, also of those that are gone

  function mark(view, id, have) {
    const card = view.cards.get(id);
    if (!card || card.have) return;
    card.have = have;
    card.box.classList.add("have");
    card.cover.append(el("span", { className: "badge" }, have === "library" ? "In library" : "Zip waiting"));
  }

  function select(id, on) {
    if (on) picked.add(id); else picked.delete(id);
    views.forEach((view) => showPicked(view, id));
    $("selected-bar").hidden = !picked.size;
    $("selected-count").textContent = picked.size + " selected";
    $("download").textContent = "Download " + picked.size;
  }

  function showPicked(view, id) {
    const card = view.cards.get(id);
    if (!card) return;
    card.box.classList.toggle("picked", picked.has(id)); card.tick.setAttribute("aria-pressed", picked.has(id));
  }

  $("select-new").onclick = () => shown.cards.forEach((card, id) => {       // only what can be seen
    if (!card.have && !busyIds.has(id) && (card.mine || !shown.onlyMine)) select(id, true);
  });
  $("select-none").onclick = () => [...picked].forEach((id) => select(id, false));

  // ---------- the list of downloads ----------
  const PAUSES = {
    stop: "Stopped. Press Resume to go on.",
    busy: "Paused: the site says there were too many requests. Running downloads still finish. Wait, connect again, then press Resume.",
    dropped: "Paused: the connection broke. Press Resume to go on, and Try again for the failed one.",
    off: "Paused: not connected. Connect, then press Resume.",
    problem: "Paused: see why the last one failed. Press Resume to go on with the others.",
  };
  const rows = new Map();             // id -> { box, ... }: kept, so a button does not move away under the mouse
  const busyIds = new Set();          // waiting or running
  let listTimer = 0, listAsked = 0, lastPause = "";
  const mb = (bytes) => (bytes / 1e6).toFixed(1) + " MB";
  const clock = (seconds) => Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");

  function row(job) {
    const name = el("span", { className: "job-name", title: job.title }, job.title);
    const text = el("span", { className: "job-text" }), bar = el("span"), meter = el("div", { className: "job-meter" }, bar);
    const again = el("button", { type: "button", className: "chip", onclick: () => list(post("/api/download/retry", { id: job.id })) }, "Try again");
    return { box: el("li", {}, el("div", { className: "job-main" }, name, text, meter), again), text, bar, meter, again };
  }

  function showList(answer) {
    const jobs = answer.jobs, number = (state) => jobs.filter((job) => job.state === state).length;
    const seen = new Set(jobs.map((job) => job.id));
    rows.forEach((item, id) => { if (!seen.has(id)) { item.box.remove(); rows.delete(id); } });
    busyIds.clear();
    jobs.forEach((job, i) => {
      if (!rows.has(job.id)) rows.set(job.id, row(job));
      const item = rows.get(job.id), running = job.state === "running";
      if (running || job.state === "waiting") busyIds.add(job.id);
      if (job.state === "saved") views.forEach((view) => mark(view, job.id, "zip"));
      item.box.dataset.state = job.state;
      item.text.textContent = {
        waiting: "Waiting", saved: "Saved" + (job.why ? ". " + job.why : ""), failed: "Failed: " + job.why,
        running: job.held ? "The site allows 5 downloads in 5 minutes. Next one in " + clock(job.held) : !job.done ? "Starting…" : mb(job.done) + (job.total ? " of " + mb(job.total) : ""),
      }[job.state];
      item.meter.hidden = !running;
      item.bar.style.width = (job.total ? job.done / job.total * 100 : 0) + "%";
      item.again.hidden = job.state !== "failed";
      if ($("jobs").children[i] !== item.box) $("jobs").insertBefore(item.box, $("jobs").children[i] || null);
    });
    const [waiting, running, saved, failed] = ["waiting", "running", "saved", "failed"].map(number);
    $("downloads").hidden = !jobs.length;
    $("downloads-count").textContent = [[running, "running"], [waiting, "waiting"], [saved, "saved"], [failed, "failed"]]
      .filter(([n]) => n).map(([n, word]) => n + " " + word).join(", ");
    $("pause").textContent = PAUSES[answer.pause] || "";
    $("stop").hidden = !(running || waiting && !answer.pause);
    $("resume").hidden = !(answer.pause && waiting);
    $("clear-saved").hidden = !saved;
    $("clear-failed").hidden = !failed;
    updateButtons();
    if (answer.pause !== lastPause) { lastPause = answer.pause; refresh(); }        // the connection may have ended
    clearTimeout(listTimer);
    if (running || waiting && !answer.pause) listTimer = setTimeout(() => list(getJson("/api/download/list")), 700);
  }

  // Returns if it worked
  async function list(question) {
    const mine = ++listAsked;
    try {
      const answer = await question;
      if (mine === listAsked) showList(answer);
      return true;
    } catch (error) {
      if (error.status === undefined) note(error.message, true);
      clearTimeout(listTimer);
      refresh();
      return false;
    }
  }
  const refreshList = () => list(getJson("/api/download/list"));

  $("download").onclick = async () => {
    const chosen = [...picked];
    note("");
    if (await list(post("/api/download/add", { ids: chosen }))) chosen.forEach((id) => select(id, false));
    else refreshList();
  };
  $("stop").onclick = () => list(post("/api/download/stop"));
  $("resume").onclick = () => list(post("/api/download/resume"));
  $("clear-saved").onclick = () => list(post("/api/download/clear", { state: "saved" }));
  $("clear-failed").onclick = () => list(post("/api/download/clear", { state: "failed" }));

  // The next page of a view. Returns why it did not work, or nothing.
  async function load(view) {
    if (searching || current !== "connected") return "Not connected, or still searching.";
    searching = true; updateButtons(); note("");
    let problem;
    try {
      const found = await post(view.question.recent ? "/api/download/recent" : "/api/download/search", { ...view.question, page: view.page + 1 });
      // a new upload moves everything, so this page can repeat a manga
      if (view.question.recent && !view.page) rememberFirst(view, found.manga);
      found.manga.forEach((manga) => {
        if (view.cards.has(manga.id)) return;
        if (view.last && manga.id <= view.last.id) view.grid.append(lastLine(view));
        view.grid.append(card(view, manga));
      });
      Object.assign(view, { page: view.page + 1, hidden: view.hidden + found.hidden, total: found.total, more: found.more });
    } catch (error) { problem = error.message; }
    searching = false; updateButtons();
    refresh();                        // the connection may have ended
    return problem;
  }

  // Show the answer in a new view. wanted: asked when it is there, it may not be needed any more. Returns like load()
  async function search(question, wanted = () => true) {
    const view = newView(question), problem = await load(view);
    if (!problem && wanted()) openView(view);
    return problem;
  }
  const say = (problem) => { if (problem) note(problem, true); };
  const filter = () => ({ hide: $("hide").value, account: $("account").checked });

  const hiddenTags = () => $("hide").value.split(/[,\n]/).map((word) => word.trim()).filter(Boolean);

  function showFilter() {
    const some = hiddenTags().length + ($("account").checked ? 1 : 0);
    $("filter-state").textContent = some ? "(on)" : "(off)";
  }

  // ---------- suggested tags ----------
  // Only for "Like on the site". What is typed for a tag goes to the site after a short pause, only while connected, and no answer
  // is kept. One question at a time: what was typed meanwhile is asked when the answer is there.
  const TAG_KIND = { tag: "Tag", artist: "Artist", group: "Group", parody: "Parody", character: "Character", category: "Category", language: "Language" };
  let wanted = null;                  // the term that suggestions are wanted for, as text. null: none
  let suggestTimer = 0, suggesting = false, chosen = -1;

  function showKind() {
    const site = $("kind").value === "site";
    $("text").placeholder = site ? 'tag:"two words"  -tag:other  artist:name  pages:>20' : "Name";
    $("text").setAttribute("aria-label", site ? "Search" : "Name");
    closeSuggestions();
  }

  function closeSuggestions() {
    clearTimeout(suggestTimer);
    wanted = null; chosen = -1;
    $("suggestions").hidden = true;
    $("suggestions").replaceChildren();
    $("text").setAttribute("aria-expanded", false);
    $("text").removeAttribute("aria-activedescendant");
  }

  // The term the cursor is in: { from, to, minus, kind: null for all, text }, or null when there is nothing to suggest
  function termHere() {
    const all = $("text").value, at = $("text").selectionStart, before = all.slice(0, at);
    const last = [...before.matchAll(/(?:"[^"]*(?:"|$)|[^\s"])+/g)].pop();
    if (!last || last.index + last[0].length !== at) return null;
    const parts = /^(-?)(?:([a-z]+):)?("?)([^"]*)$/i.exec(last[0]);        // not when its quote is closed already
    if (!parts) return null;
    const [, minus, field, quote, text] = parts, kind = field ? field.toLowerCase() : null;
    if (kind && !Object.hasOwn(TAG_KIND, kind) || text.trim().length < 2) return null;
    const after = all.slice(at), rest = quote && /^[^":]*"/.exec(after) || /^[^\s"]*/.exec(after);
    return { from: last.index, to: at + rest[0].length, minus, kind, text: text.trim() };
  }

  function typing() {
    clearTimeout(suggestTimer);
    choose(-1);
    if ($("kind").value !== "site" || current !== "connected" || !termHere()) return closeSuggestions();
    suggestTimer = setTimeout(() => {
      const term = termHere();
      if (!term) return closeSuggestions();
      wanted = JSON.stringify({ text: term.text, kind: term.kind });
      suggest();
    }, 300);
  }

  async function suggest() {
    if (suggesting) return;
    suggesting = true;
    let failed = false;
    while (wanted && !failed) {
      const now = wanted;
      let tags = [];
      try { tags = (await post("/api/download/suggest", JSON.parse(now))).tags; } catch (_) { failed = true; }
      if (wanted === now) { showSuggestions(tags); break; }
    }
    suggesting = false;
    if (failed) refresh();            // no message, typing goes on. But the connection may have ended
  }

  function showSuggestions(tags) {
    if (!tags.length) return closeSuggestions();
    chosen = -1;
    $("suggestions").replaceChildren(...tags.map((tag, i) => {
      const item = el("li", { id: "suggestion-" + i, onclick: () => insertTag(tag) },
        el("b", {}, tag.name), el("span", {}, TAG_KIND[tag.kind]), el("span", {}, tag.count.toLocaleString("en")));
      item.setAttribute("role", "option");
      return item;
    }));
    $("suggestions").hidden = false;
    $("suggestions").scrollTop = 0;
    $("text").setAttribute("aria-expanded", true);
    choose(-1);
  }

  function choose(number) {
    chosen = number;
    [...$("suggestions").children].forEach((item, i) => item.setAttribute("aria-selected", i === number));
    const item = $("suggestions").children[number];
    if (!item) return $("text").removeAttribute("aria-activedescendant");
    $("text").setAttribute("aria-activedescendant", item.id);
    item.scrollIntoView({ block: "nearest" });
  }

  function insertTag(tag) {
    const term = termHere(), all = $("text").value;
    closeSuggestions();
    if (!term) return;
    const start = all.slice(0, term.from) + term.minus + tag.kind + ':"' + tag.name + '" ';
    $("text").value = start + all.slice(term.to).trimStart();
    $("text").focus();
    $("text").setSelectionRange(start.length, start.length);
  }

  $("text").addEventListener("input", typing);
  $("text").addEventListener("blur", closeSuggestions);
  $("text").addEventListener("click", closeSuggestions);                   // the cursor may be in another term now
  $("suggestions").onmousedown = (event) => event.preventDefault();        // the box keeps the cursor
  $("text").addEventListener("keydown", (event) => {
    const count = $("suggestions").children.length;
    if (!count || event.isComposing) return;
    if (event.key === "ArrowDown") choose(chosen + 1 < count ? chosen + 1 : -1);
    else if (event.key === "ArrowUp") choose(chosen < 0 ? count - 1 : chosen - 1);
    else if ((event.key === "Enter" || event.key === "Tab") && chosen >= 0) $("suggestions").children[chosen].click();
    else if (event.key === "Escape") closeSuggestions();
    else {
      if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) closeSuggestions();
      return;
    }
    event.preventDefault();
  });

  $("find").onsubmit = (event) => {
    event.preventDefault();
    closeSuggestions();
    const text = $("text").value.trim();
    if (!text) return $("text").focus();
    search({ text, kind: $("kind").value, sort: $("sort").value, language: $("language").value, ...filter() }).then(say);
  };
  $("recent").onclick = () => search({ recent: true, language: $("language").value, ...filter() }).then(say);
  $("more").onclick = async () => {
    const view = shown, problem = await load(view);
    if (problem) say(problem);
    else if (view === shown) showCount();
  };

  if (["artist", "group", "text", "site"].includes(kept.kind)) $("kind").value = kept.kind;
  if (typeof kept.hide === "string") $("hide").value = kept.hide;
  $("account").checked = kept.account !== false;
  if (FLAGS[kept.language]) $("language").value = kept.language;
  if ($("sort").querySelector('[value="' + CSS.escape(String(kept.sort)) + '"]')) $("sort").value = kept.sort;
  for (const id of ["kind", "sort", "hide", "account", "language"]) $(id).addEventListener("input", () => {
    kept[id] = id === "account" ? $(id).checked : $(id).value;        // only a choice made here, not one from an author page
    store.set(KEPT, JSON.stringify(kept));
    showFilter();
    if (id === "kind") showKind();
  });
  showFilter();

  // "Search the site" on an author page: only fills in the form, the search itself waits for a click
  if (["artist", "group"].includes(params.get("kind")) && params.get("name")) {
    $("kind").value = params.get("kind");
    $("text").value = params.get("name");
    $("text").focus();
  }
  showKind();

  MM.shortcuts([["/", "Search the site"]]);
  refresh();
  refreshList();
})();
