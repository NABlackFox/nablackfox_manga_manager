/* download.js — the Download page (/download): connect to the site, search, look at what was found */
(() => {
  const { $, getJson, post, el, store } = MM;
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
    $("switch").disabled = false;
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });   // another tab may have changed it

  // ---------- search ----------
  let last = null, page = 0, searching = false, count = 0, hidden = 0;
  const ids = new Set();              // a new upload moves everything, so the next page can repeat a manga

  function updateButtons() {
    const ready = current === "connected" && !searching;
    $("go").disabled = !ready;
    $("more").disabled = !ready;
    $("go").textContent = searching ? "Searching…" : "Search";
    $("more").textContent = searching ? "Loading…" : "Load more";
  }

  function note(text, bad) {
    $("note").textContent = text;
    $("note").classList.toggle("bad", Boolean(bad));
  }

  // A click opens the manga on the site, in a new tab
  function card(manga) {
    const cover = el("div", { className: "cover" }, el("div", { className: "initial" }, (manga.title.trim()[0] || "?").toUpperCase()));
    if (manga.cover) {
      const img = el("img", { loading: "lazy", alt: "", src: "/api/download/cover?id=" + manga.id });
      img.onload = () => cover.querySelector(".initial").remove();
      img.onerror = () => img.remove();
      cover.append(img);
    }
    if (manga.have) cover.append(el("span", { className: "badge" }, manga.have === "library" ? "In library" : "Zip waiting"));
    const facts = [manga.pages + " pages", "♥ " + manga.favorites.toLocaleString("en"), "#" + manga.id].join(" · ");
    return el("div", { className: "card" + (manga.have ? " have" : "") },
      el("a", { className: "card-link", href: "https://nhentai.net/g/" + manga.id + "/", target: "_blank", rel: "noopener noreferrer" },
        cover, el("div", { className: "name", title: manga.title }, manga.title), el("div", { className: "sub" }, facts)));
  }

  async function search(question, wanted) {
    if (searching || current !== "connected") return;
    searching = true; updateButtons(); note("");
    try {
      const found = await post("/api/download/search", { ...question, page: wanted });
      if (wanted === 1) { $("grid").replaceChildren(); ids.clear(); count = hidden = 0; }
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
    store.set(KEPT, JSON.stringify({ kind: $("kind").value, hide: $("hide").value, account: $("account").checked }));
    showFilter();
  });
  showFilter();

  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) return;
    event.preventDefault(); $("text").focus();
  });
  MM.shortcuts([["/", "Search the site"]]);
  refresh();
})();
