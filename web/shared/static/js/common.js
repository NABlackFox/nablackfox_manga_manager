/* common.js — small helpers shared by every page (exposed as window.MM) */
window.MM = (() => {
  const $ = (id) => document.getElementById(id);
  const enc = encodeURIComponent;
  const params = new URLSearchParams(location.search);

  // localStorage can be blocked or full: never let that break the page
  const store = {
    get(key) { try { return localStorage.getItem(key); } catch (_) { return null; } },
    set(key, value) { try { localStorage.setItem(key, value); } catch (_) {} },
  };

  // "a=<author>&m=<manga>" for API / image URLs
  const mangaQuery = (author, manga) => "a=" + enc(author || "") + "&m=" + enc(manga || "");

  // The first letter of a name, A-Z, or "#" for numbers and symbols (same rule as _letter in terminal/author_picker.py)
  function groupKey(name) {
    const first = name.normalize("NFD")[0] || "";
    return /\p{L}/u.test(first) ? first.toUpperCase() : "#";
  }

  async function getJson(url) {
    const res = await fetch(url);
    if (!res.ok) throw Object.assign(new Error(res.statusText), { status: res.status });
    return res.json();
  }

  // Ask the server to do something. Throws an Error with a message that can be shown as it is.
  async function post(url, data) {
    let res;
    try {
      res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data || {}) });
    } catch (_) { throw new Error("Could not reach the program. Is it still running in the terminal?"); }
    let answer = {};
    try { answer = await res.json(); } catch (_) {}
    if (!res.ok) throw new Error(answer.error || "That did not work (" + res.status + ").");
    return answer;
  }

  // Small builder: el("button", { className: "btn", onclick: f }, "text", otherElement ...)
  function el(tag, props, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  }

  // How long something will take, in words
  const about = (seconds) => seconds < 90 ? "about a minute" : seconds < 5400 ? "about " + Math.round(seconds / 60) + " minutes" : "about " + Math.round(seconds / 3600) + " hours";

  // Is the cursor in a box where letters are typed? Then a key is no shortcut.
  const isTyping = () => document.activeElement.matches("input:not([type=checkbox], [type=radio]), textarea, select");

  // A click outside closes a <dialog>, but not when the mouse was pressed inside (selecting text), and not the second click of a double click
  function closesOutside(dialog) {
    let pressedOutside = false;
    dialog.addEventListener("pointerdown", (e) => { pressedOutside = e.target === dialog; });
    dialog.addEventListener("click", (e) => { if (e.target === dialog && pressedOutside && e.detail < 2) dialog.close(); });
  }

  // ---------- manga card ----------
  // Ask, then move a manga folder to the recycle bin. Resolves true when it was deleted.
  async function deleteManga(author, manga, shownName) {
    const label = shownName && shownName !== manga ? shownName + "\n(" + manga + ")" : manga;
    const yes = await MM.ask({
      title: "Delete this manga?", list: [label], note: "The folder is moved to the recycle bin.", button: "Delete", danger: true,
    });
    if (!yes) return false;
    try {
      await post("/api/manga/delete?" + mangaQuery(author, manga));
      return true;
    } catch (error) {
      await MM.tell({ title: "The manga was not deleted", bad: true, text: error.message });
      return false;
    }
  }

  // name: the folder name. meta: the short meta.json information from the server (or null); when there is one its
  //   title is shown instead of the folder name, and the card remembers what to search in (box.doc).
  // pages: the page count, searchable as pages:>30.
  // version: changes when the folder changes, so the browser does not keep showing an old cover.
  function card({ author, manga, name, sub, onDelete, meta, pages, version }) {
    const q = mangaQuery(author, manga);
    const shown = MM.meta.title(meta, name);
    const initial = el("div", { className: "initial" }, (shown.trim()[0] || "?").toUpperCase());
    const img = el("img", { loading: "lazy", alt: "", src: "/thumb?" + q + (version ? "&v=" + version : "") });
    img.onload = () => initial.remove();
    img.onerror = () => img.remove();
    const title = el("div", { className: "name", title: meta && meta.japanese && meta.japanese !== shown ? shown + "\n" + meta.japanese : shown }, shown);
    const link = el("a", { className: "card-link", href: "/edit?" + q }, el("div", { className: "cover" }, initial, img), title);
    if (sub) link.append(el("div", { className: "sub" }, sub));

    // sits on top of the cover, next to the link (not inside it)
    const del = el("button", {
      type: "button", className: "del", title: "Delete this manga (asks first)",
      innerHTML: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>',
      onclick: async () => {
        del.disabled = true;
        if (await deleteManga(author, manga, shown)) { box.remove(); if (onDelete) onDelete(); }
        else del.disabled = false;
      },
    });
    del.setAttribute("aria-label", "Delete " + shown);

    const box = el("div", { className: "card" }, link, del);
    box.dataset.manga = manga;
    box.doc = MM.meta.doc({ name, author, pages, meta });
    return box;
  }

  // ---------- keyboard shortcut list (press ?) ----------
  // list: [["key", "what it does"], ...]  The page shows it as a small overlay.
  function shortcuts(list) {
    let overlay = null;
    const close = () => { if (overlay) { overlay.remove(); overlay = null; } };
    const open = () => {
      const rows = list.concat([["?", "Show / hide this list"]]).flatMap(([keys, text]) => keys === "#" ? [el("h3", { className: "help-sub" }, text)]       // a heading
        : [el("dt", {}, ...keys.split(" ").map((key) => el("kbd", {}, key))), el("dd", {}, text)]);
      overlay = el("div", { className: "help-overlay", onclick: close },
        el("div", { className: "help-box" }, el("h2", {}, "Keyboard shortcuts"), el("dl", {}, ...rows)));
      document.body.appendChild(overlay);
    };
    document.addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (isTyping()) return;
      if (e.key === "?") { overlay ? close() : open(); e.preventDefault(); }
      else if (e.key === "Escape" && overlay) close();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    // "/" goes to the search box of the page (data-slash), or else to the one at the top that searches the library
    const quick = $("quick-search"), box = document.querySelector("[data-slash]") || quick;
    document.addEventListener("keydown", (e) => {
      if (box && e.key === "/" && !isTyping() && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); box.focus(); }
      else if (e.key === "Escape" && quick && document.activeElement === quick) quick.blur();
    });
    // the page that is open now. The page of an author or a manga belongs to the library
    const here = ["/download", "/admin"].includes(location.pathname) ? location.pathname : "/";
    document.querySelectorAll(".navlink").forEach((link) => { if (link.pathname === here) link.setAttribute("aria-current", "page"); });
  });

  return { $, enc, params, store, mangaQuery, groupKey, getJson, post, el, about, isTyping, closesOutside, card, deleteManga, shortcuts };
})();
