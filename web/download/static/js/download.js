/* download.js — the Download page (/download): connect to the site, search, preview, download */
(() => {
  const { $, getJson, post, el, store, params } = MM;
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
  let last = null, page = 0, searching = false, count = 0, hidden = 0;
  const ids = new Set();              // a new upload moves everything, so the next page can repeat a manga

  function updateButtons() {
    const ready = current === "connected" && !searching;
    $("go").disabled = !ready;
    $("more").disabled = !ready;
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

  const siteUrl = (id) => "https://nhentai.net/g/" + id + "/";

  // ---------- preview ----------
  // The small pictures of all pages, in a window over the results. The page behind stays as it is. Only small ones on purpose:
  // this is for choosing, not for reading. The Back button of the browser closes it too, instead of leaving the page.
  let closePreview = null;            // only while it is open
  window.addEventListener("popstate", () => { if (closePreview) closePreview(true); });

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

    let wentBack = false, pressedOutside = false;
    closePreview = (back) => { wentBack = back; dialog.close(); };
    dialog.onpointerdown = (e) => { pressedOutside = e.target === dialog; };
    dialog.onclick = (e) => { if (e.target === dialog && pressedOutside) dialog.close(); };
    dialog.onkeydown = (e) => e.stopPropagation();       // the shortcuts of the page behind must not see any key
    dialog.onclose = () => {
      closePreview = null;
      dialog.querySelectorAll("img").forEach((img) => img.removeAttribute("src"));       // do not load the rest
      dialog.remove();
      if (!wentBack) history.back();                     // takes away the step made below
      refresh();                                         // the connection may have ended
    };
    document.body.append(dialog);
    history.pushState(null, "");
    dialog.showModal();
    body.focus();

    try {
      const { pages } = await post("/api/download/preview", { id: manga.id });
      if (!dialog.isConnected) return;
      body.replaceChildren(el("div", { className: "preview-grid" }, ...pages.map((there, i) => {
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
  function card(manga) {
    const cover = el("div", { className: "cover" }, el("div", { className: "initial" }, (manga.title.trim()[0] || "?").toUpperCase()));
    if (manga.cover) {
      const img = el("img", { loading: "lazy", alt: "", src: "/api/download/cover?id=" + manga.id });
      img.onload = () => cover.querySelector(".initial").remove();
      img.onerror = () => img.remove();
      cover.append(img);
    }
    if (FLAGS[manga.language]) cover.append(flag(manga.language));
    const facts = [manga.pages + " pages", "♥ " + manga.favorites.toLocaleString("en"), "#" + manga.id].join(" · ");
    const box = el("div", { className: "card" },
      el("a", { className: "card-link", href: siteUrl(manga.id), target: "_blank", rel: "noopener noreferrer", onclick: (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault(); showPreview(manga);
      } },
        cover, el("div", { className: "name", title: manga.title }, manga.title), el("div", { className: "sub" }, facts)));
    const tick = el("button", { type: "button", className: "tick", title: "Select for download", onclick: () => select(manga.id, !picked.has(manga.id)) }, "✓");
    tick.setAttribute("aria-label", "Select " + manga.title);
    box.append(tick);
    cards.set(manga.id, { box, cover, tick, have: null });
    if (manga.have) mark(manga.id, manga.have);
    select(manga.id, picked.has(manga.id));
    return box;
  }

  // ---------- choosing ----------
  const cards = new Map();            // id -> the card on the page
  const picked = new Set();           // also from earlier searches

  function mark(id, have) {
    const card = cards.get(id);
    if (!card || card.have) return;
    card.have = have;
    card.box.classList.add("have");
    card.cover.append(el("span", { className: "badge" }, have === "library" ? "In library" : "Zip waiting"));
  }

  function select(id, on) {
    if (on) picked.add(id); else picked.delete(id);
    const card = cards.get(id);
    if (card) { card.box.classList.toggle("picked", on); card.tick.setAttribute("aria-pressed", on); }
    $("selected-bar").hidden = !picked.size;
    $("selected-count").textContent = picked.size + " selected";
    $("download").textContent = "Download " + picked.size;
  }

  $("select-new").onclick = () => cards.forEach((card, id) => { if (!card.have && !busyIds.has(id)) select(id, true); });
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
      if (job.state === "saved") mark(job.id, "zip");
      item.box.dataset.state = job.state;
      item.text.textContent = {
        waiting: "Waiting", saved: "Saved" + (job.why ? ". " + job.why : ""), failed: "Failed: " + job.why,
        running: job.held ? "Waiting a moment, so the site does not block you" : !job.done ? "Starting…" : mb(job.done) + (job.total ? " of " + mb(job.total) : ""),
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

  async function search(question, wanted) {
    if (searching || current !== "connected") return;
    searching = true; updateButtons(); note("");
    try {
      const found = await post("/api/download/search", { ...question, page: wanted });
      if (wanted === 1) { $("grid").replaceChildren(); ids.clear(); cards.clear(); count = hidden = 0; }
      last = question; page = wanted;
      const fresh = found.manga.filter((manga) => !ids.has(manga.id));
      fresh.forEach((manga) => ids.add(manga.id));
      $("grid").append(...fresh.map(card));
      count += fresh.length; hidden += found.hidden;
      $("heading").textContent = question.text;
      $("count").textContent = count + (found.total ? " of " + found.total.toLocaleString("en") : "") + " manga" + (hidden ? ", " + hidden + " hidden" : "");
      $("results").hidden = false;
      $("more").hidden = !found.more;
      if (!count) note(hidden ? "Everything here was hidden by your filter." : "Nothing was found. Check the spelling, or try Any text.");
    } catch (error) { note(error.message, true); }
    searching = false; updateButtons();
    refresh();                        // the connection may have ended
  }

  function showFilter() {
    const some = $("hide").value.split(/[,\n]/).filter((word) => word.trim()).length + ($("account").checked ? 1 : 0);
    $("filter-state").textContent = some ? "(on)" : "(off)";
  }

  $("find").onsubmit = (event) => {
    event.preventDefault();
    const text = $("text").value.trim();
    if (!text) return $("text").focus();
    search({ text, kind: $("kind").value, hide: $("hide").value, account: $("account").checked }, 1);
  };
  $("more").onclick = () => search(last, page + 1);

  // remembered in this browser
  const KEPT = "mm:download";
  let kept = {};
  try { kept = JSON.parse(store.get(KEPT)) || {}; } catch (_) {}
  if (["artist", "group", "text"].includes(kept.kind)) $("kind").value = kept.kind;
  if (typeof kept.hide === "string") $("hide").value = kept.hide;
  $("account").checked = kept.account !== false;
  for (const id of ["kind", "hide", "account"]) $(id).addEventListener("input", () => {
    if (id === "kind") kept.kind = $("kind").value;        // only a choice made here, not one from an author page
    store.set(KEPT, JSON.stringify({ kind: kept.kind, hide: $("hide").value, account: $("account").checked }));
    showFilter();
  });
  showFilter();

  // "Search the site" on an author page: only fills in the form, the search itself waits for a click
  if (["artist", "group"].includes(params.get("kind")) && params.get("name")) {
    $("kind").value = params.get("kind");
    $("text").value = params.get("name");
    $("text").focus();
  }

  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) return;
    event.preventDefault(); $("text").focus();
  });
  MM.shortcuts([["/", "Search the site"]]);
  refresh();
  refreshList();
})();
