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

  // The first letter of a name, A-Z, or "#" for numbers and symbols (same rule as group_key in terminal/utils.py)
  function groupKey(name) {
    const first = name.normalize("NFD")[0] || "";
    return /\p{L}/u.test(first) ? first.toUpperCase() : "#";
  }

  async function getJson(url) {
    const res = await fetch(url);
    if (!res.ok) throw Object.assign(new Error(res.statusText), { status: res.status });
    return res.json();
  }

  // ---------- manga card ----------
  // name: the folder name. meta: the short meta.json information from the server (or null); when there is one its
  //   title is shown instead of the folder name, and the card remembers what to search in (box.doc).
  // pages: the page count, searchable as pages:>30.
  // href: where the card opens (default: the manga page).
  // Ask, then move a manga folder to the recycle bin. Resolves true when it was deleted.
  async function deleteManga(author, manga, shownName) {
    const label = shownName && shownName !== manga ? shownName + "\n(" + manga + ")" : manga;
    if (!confirm("Delete this manga?\n\n" + label + "\n\nThe folder is moved to the recycle bin, and its reading progress is forgotten.")) return false;
    try {
      const res = await fetch("/api/manga/delete?" + mangaQuery(author, manga), {
        method: "POST", headers: { "Content-Type": "application/json" }, body: "{}",
      });
      if (!res.ok) {
        let message = "Could not delete it.";
        try { message = (await res.json()).error || message; } catch (_) {}
        throw new Error(message);
      }
      return true;
    } catch (error) {
      alert(error.message === "Failed to fetch" ? "Could not delete. Is read mode still running in the terminal?" : error.message);
      return false;
    }
  }

  function card({ author, manga, name, sub, progress, onDelete, href, meta, pages }) {
    const q = mangaQuery(author, manga);
    const shown = MM.meta.title(meta, name);
    const box = document.createElement("div");
    box.className = "card";
    box.doc = MM.meta.doc({ name, author, pages, meta });
    box.dataset.status = progress >= 1 ? "done" : progress > 0 ? "reading" : "unread";

    const a = document.createElement("a");
    a.className = "card-link"; a.href = href || "/manga?" + q;

    const cover = document.createElement("div");
    cover.className = "cover";
    const initial = document.createElement("div");
    initial.className = "initial";
    initial.textContent = (shown.trim()[0] || "?").toUpperCase();
    cover.appendChild(initial);
    const img = document.createElement("img");
    img.loading = "lazy"; img.alt = ""; img.src = "/thumb?" + q;
    img.onload = () => initial.remove();
    img.onerror = () => img.remove();
    cover.appendChild(img);
    if (progress >= 1) {
      const done = document.createElement("span");
      done.className = "badge done"; done.textContent = "Finished";
      cover.appendChild(done);
    }
    if (progress > 0) {
      const bar = document.createElement("div");
      bar.className = "progress"; bar.style.width = Math.min(progress, 1) * 100 + "%";
      cover.appendChild(bar);
    }
    a.appendChild(cover);

    const title = document.createElement("div");
    title.className = "name"; title.textContent = shown;
    title.title = meta && meta.japanese && meta.japanese !== shown ? shown + "\n" + meta.japanese : shown;
    a.appendChild(title);
    if (sub) {
      const s = document.createElement("div");
      s.className = "sub"; s.textContent = sub;
      a.appendChild(s);
    }
    box.appendChild(a);

    // sits on top of the cover, next to the link (not inside it)
    const del = document.createElement("button");
    del.type = "button"; del.className = "del"; del.title = "Delete this manga (asks first)";
    del.setAttribute("aria-label", "Delete " + shown);
    del.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>';
    del.addEventListener("click", async () => {
      del.disabled = true;
      if (await deleteManga(author, manga, shown)) { box.remove(); if (onDelete) onDelete(); }
      else del.disabled = false;
    });
    box.appendChild(del);
    return box;
  }

  // ---------- keyboard shortcut list (press ?) ----------
  // list: [["key", "what it does"], ...]  The page shows it as a small overlay.
  function shortcuts(list) {
    let overlay = null;
    const close = () => { if (overlay) { overlay.remove(); overlay = null; } };
    const open = () => {
      overlay = document.createElement("div");
      overlay.className = "help-overlay";
      const box = document.createElement("div");
      box.className = "help-box";
      const title = document.createElement("h2");
      title.textContent = "Keyboard shortcuts";
      const dl = document.createElement("dl");
      for (const [keys, text] of list.concat([["?", "Show / hide this list"]])) {
        if (keys === "#") {              // a heading row
          const h = document.createElement("h3");
          h.className = "help-sub"; h.textContent = text;
          dl.appendChild(h);
          continue;
        }
        const dt = document.createElement("dt");
        keys.split(" ").forEach((k) => { const kbd = document.createElement("kbd"); kbd.textContent = k; dt.appendChild(kbd); });
        const dd = document.createElement("dd");
        dd.textContent = text;
        dl.append(dt, dd);
      }
      box.append(title, dl);
      overlay.appendChild(box);
      overlay.addEventListener("click", close);
      document.body.appendChild(overlay);
    };
    document.addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT")) return;
      if (e.key === "?") { overlay ? close() : open(); e.preventDefault(); }
      else if (e.key === "Escape" && overlay) close();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    // footer: forget the reading position of every manga
    const clearAll = $("clear-all");
    if (clearAll) clearAll.addEventListener("click", async () => {
      if (!confirm("Clear the reading progress of ALL manga? This cannot be undone.")) return;
      try {
        const res = await fetch("/api/progress/clear-all", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        if (!res.ok) throw new Error();
        try { localStorage.removeItem("library-cache-v3"); } catch (_) {}   // the cached library still has the old progress
        location.reload();
      } catch (_) { alert("Could not clear. Is read mode still running in the terminal?"); }
    });
    // pages with a "search all manga" box that jumps to the library: "/" focuses it
    const quick = $("quick-search");
    if (quick) document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement !== quick && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); quick.focus(); }
      else if (e.key === "Escape" && document.activeElement === quick) quick.blur();
    });
  });

  return { $, enc, params, store, mangaQuery, groupKey, getJson, card, deleteManga, shortcuts };
})();