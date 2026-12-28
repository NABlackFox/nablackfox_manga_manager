/* admin.js — the admin page (/admin): grab zips, unzip, convert to WebP, check chapter names */
(() => {
  const { $, getJson, post, el } = MM;
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  const size = (bytes) => bytes >= 1e9 ? (bytes / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(bytes / 1e6)) + " MB";
  let running = false;

  // ---------- the running job ----------
  // The server does the work; this only shows it. Closing the page does not stop it.
  const TITLES = { grab: "Moving", unzip: "Unzipping", convert: "Converting" };
  let seen = { number: 0, lines: 0 };

  function showJob(job) {
    if (job.number !== seen.number) { seen = { number: job.number, lines: 0 }; $("job-log").replaceChildren(); }
    $("job").hidden = false;
    $("job-title").textContent = job.running ? (job.stopping ? "Stopping…" : (TITLES[job.kind] || "Working") + "…") : job.summary;
    $("job-count").textContent = job.running && job.total ? job.done + " / " + job.total : "";
    $("job-stop").hidden = !job.running; $("job-stop").disabled = job.stopping;
    $("job-meter").hidden = !job.running;
    $("job-bar").style.width = (job.total ? job.done / job.total * 100 : 0) + "%";
    $("job-now").textContent = job.running ? job.now : "";
    const log = $("job-log"), atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 20;
    job.lines.forEach(([kind, text]) => log.append(el("li", { className: kind }, text)));
    seen.lines = job.next;
    if (atEnd) log.scrollTop = log.scrollHeight;
  }

  async function follow() {
    if (running) return;
    running = true; updateButtons();
    try {
      for (;;) {
        const { job } = await getJson("/api/job?from=" + seen.lines);
        if (!job) break;
        if (job.number !== seen.number && seen.lines) { seen = { number: 0, lines: 0 }; continue; }    // a new job: read it from its first line
        showJob(job);
        if (!job.running) break;
        await new Promise((f) => setTimeout(f, 400));
      }
    } catch (_) {
      $("job").hidden = false; $("job-title").textContent = "Lost contact. Is the program still running in the terminal?";
      $("job-stop").hidden = true;
    } finally { running = false; updateButtons(); }
  }

  async function run(path, data, note) {
    note.textContent = "";
    try { await post(path, data); }
    catch (error) { await load(); note.textContent = error.message; return; }
    $("job").hidden = false;
    $("job").scrollIntoView({ block: "center" });
    await follow();
    await load();
  }
  $("job-stop").onclick = () => { $("job-stop").disabled = true; post("/api/job/stop").catch(() => {}); };

  // ---------- grab zips ----------
  let authors = [], downloads = [];      // downloads: [{ name, size, author, clash, names, picked, typed }]
  const authorNamed = (text) => authors.find((a) => a.toLowerCase() === text.trim().toLowerCase());
  const ready = (z) => Boolean(authorNamed(z.typed)) && !(z.clash && authorNamed(z.typed) === z.author);

  async function newAuthor(zip, name) {
    if (name === null || !name.trim()) return;
    $("grab-note").textContent = "";
    try {
      // the name can be anything, so the zips of this author are filled in here; others that fit it are matched by the server
      const { created, zips } = await post("/api/admin/author", { zip: zip.name, name });
      for (const z of downloads) {
        if (z === zip || (zips.includes(z.name) && !authorNamed(z.typed))) { z.typed = created; z.picked = true; }
      }
      await loadDownloads();
      updateButtons();
    } catch (error) { $("grab-note").textContent = error.message; }
  }

  function grabRow(zip) {
    const check = el("input", { type: "checkbox" });
    const input = el("input", { type: "text", className: "field", value: zip.typed, placeholder: "Author folder", autocomplete: "off" });
    input.setAttribute("list", "authors"); input.setAttribute("aria-label", "Author folder for " + zip.name);
    const state = el("span", { className: "row-state" });
    const update = () => {
      const ok = ready(zip);
      check.disabled = !ok; check.checked = ok && zip.picked;
      state.textContent = ok || !zip.typed.trim() ? "" : authorNamed(zip.typed) ? "This author already has a zip with this name" : "No such author folder";
    };
    check.onchange = () => { zip.picked = check.checked; updateButtons(); };
    input.oninput = () => { zip.typed = input.value; zip.picked = ready(zip); update(); updateButtons(); };
    const row = el("li", {}, el("label", { className: "row-name" }, check, el("span", {}, zip.name, el("small", {}, size(zip.size)))), input, state);
    if (!zip.author && !authorNamed(zip.typed)) {
      const button = (text, onclick) => el("button", { type: "button", className: "chip", onclick }, text);
      row.append(el("div", { className: "row-more" }, zip.names.length ? "No folder for this author yet. Create one named:" : "No author name in this file name. Pick a folder, or create one:",
        ...zip.names.map((name) => button(name, () => newAuthor(zip, name))),
        button("Another name…", async () => newAuthor(zip, await MM.ask({
          title: "Name of the new author folder", text: "For " + zip.name, input: zip.names[zip.names.length - 1] || "", button: "Create folder",
        })))));
    }
    update();
    return row;
  }

  const drawDownloads = () => {
    $("grab-list").replaceChildren(...downloads.map(grabRow));
    if (!downloads.length) $("grab-list").append(el("li", { className: "empty" }, "No nhentai zips in the download folder."));
  };
  async function loadDownloads() {
    const before = new Map(downloads.map((z) => [z.name, z]));     // keep what was typed and ticked
    let data;
    try { data = await getJson("/api/admin/downloads"); }
    catch (error) {
      if (error.status !== 404) throw error;
      downloads = []; $("grab-list").replaceChildren();
      $("grab-note").textContent = "The download folder cannot be read. Check ZIP_SOURCE_FOLDER in the .env file.";
      return;
    }
    authors = data.authors;
    $("grab-source").textContent = "Looking in " + data.source;
    $("authors").replaceChildren(...authors.map((a) => el("option", { value: a })));
    downloads = data.zips.map((z) => {
      const old = before.get(z.name), keep = old && authorNamed(old.typed);
      const zip = { ...z, typed: keep ? old.typed : z.author || "", picked: keep ? old.picked : true };
      zip.picked = zip.picked && ready(zip);
      return zip;
    });
    drawDownloads();
  }

  const chosen = () => downloads.filter((z) => z.picked && ready(z));
  $("grab-run").onclick = async () => {
    const moves = chosen().map((z) => ({ zip: z.name, author: authorNamed(z.typed) }));
    const yes = await MM.ask({
      title: "Move " + plural(moves.length, "zip") + "?", list: moves.map((m) => m.zip + "\n→ " + m.author),
      note: "They are not unzipped yet. You can do that afterwards, under Unzip manga.", button: "Move",
    });
    if (!yes) return;
    run("/api/admin/grab", { moves }, $("grab-note"));
  };
  $("grab-refresh").onclick = () => { $("grab-note").textContent = ""; load(); };
  $("grab-all").onclick = () => {
    const on = chosen().length < downloads.filter(ready).length;
    downloads.forEach((z) => { z.picked = on && ready(z); });
    drawDownloads(); updateButtons();
  };

  // ---------- unzip ----------
  let waiting = [], already = 0;         // waiting: [{ author, name, size, picked }]

  function drawWaiting() {
    const rows = [];
    waiting.forEach((zip, i) => {
      if (i === 0 || waiting[i - 1].author !== zip.author) {
        rows.push(el("li", { className: "row-group" }, el("a", { href: "/author?a=" + MM.enc(zip.author) }, zip.author)));
      }
      const check = el("input", { type: "checkbox", checked: zip.picked, onchange: () => { zip.picked = check.checked; updateButtons(); } });
      rows.push(el("li", {}, el("label", { className: "row-name" }, check, el("span", {}, zip.name, el("small", {}, size(zip.size))))));
    });
    if (!waiting.length) rows.push(el("li", { className: "empty" }, "Nothing to unzip."));
    if (already) rows.push(el("li", { className: "empty" }, plural(already, "other zip") + " left alone: a folder with the same name already exists."));
    $("unzip-list").replaceChildren(...rows);
  }
  async function loadWaiting() {
    const data = await getJson("/api/admin/waiting");
    waiting = data.authors.flatMap((a) => a.zips.map((z) => ({ ...z, author: a.author, picked: true })));
    already = data.authors.reduce((n, a) => n + a.already, 0);
    drawWaiting();
  }
  $("unzip-run").onclick = async () => {
    const zips = waiting.filter((z) => z.picked).map((z) => ({ author: z.author, zip: z.name }));
    const yes = await MM.ask({
      title: "Unzip " + plural(zips.length, "zip") + "?", list: zips.map((z) => z.author + " / " + z.zip),
      note: "Each zip is deleted after it was unzipped successfully.", button: "Unzip",
    });
    if (!yes) return;
    run("/api/admin/unzip", { zips }, $("unzip-note"));
  };
  $("unzip-all").onclick = () => {
    const on = waiting.some((z) => !z.picked);
    waiting.forEach((z) => { z.picked = on; });
    drawWaiting(); updateButtons();
  };

  // ---------- convert ----------
  $("convert-run").onclick = async () => {
    const yes = await MM.ask({
      title: "Convert every image in the library to WebP and fix page names?", button: "Convert",
      text: "This can take long the first time. The originals are deleted after each new file was checked. You can press Stop at any moment.",
    });
    if (!yes) return;
    run("/api/admin/convert", {}, $("convert-note"));
  };

  // ---------- check chapter names ----------
  let found = [], checking = false;      // found: [{ author, name, new_name, why, sure, picked }]   new_name is null: only to look at

  function nameRow(item) {
    const why = el("span", { className: "row-why" }, item.why);
    if (!item.new_name) {
      const link = el("a", { href: "/edit?" + MM.mangaQuery(item.author, item.name), title: "Open the Edit page" }, item.name);
      return el("li", {}, el("span", { className: "row-name" }, link), why);
    }
    const check = el("input", { type: "checkbox", checked: item.picked, onchange: () => { item.picked = check.checked; updateButtons(); } });
    return el("li", {}, el("label", { className: "row-name" }, check,
      el("span", {}, item.name, el("span", { className: "new-name" }, "→ " + item.new_name))), why);
  }

  function drawNames() {
    const group = (title, items) => items.length ? [el("li", { className: "row-group" }, title), ...items.map(nameRow)] : [];
    $("names-list").replaceChildren(
      ...group("Can be renamed", found.filter((f) => f.new_name && f.sure)),
      ...group("Counts more chapters than are marked. Tick it only if no marker is missing", found.filter((f) => f.new_name && !f.sure)),
      ...group("Look at these yourself (opens the Edit page)", found.filter((f) => !f.new_name)));
    $("names-list").hidden = !found.length;
  }

  // done: what was just renamed, shown in front of the result
  async function checkNames(done = "") {
    checking = true; updateButtons(); $("names-state").textContent = "Checking…";
    try {
      found = (await getJson("/api/admin/names")).found.map((f) => ({ ...f, picked: f.sure }));
      $("names-state").textContent = done + (found.length ? plural(found.length, "folder") + " to look at." : "Every folder name fits its chapters.");
    } catch (_) {
      found = []; $("names-state").textContent = done;
      $("names-note").textContent = "Could not check. Is the program still running in the terminal?";
    } finally { checking = false; drawNames(); updateButtons(); }
  }
  $("names-check").onclick = () => { $("names-note").textContent = ""; checkNames(); };

  const pickedNames = () => found.filter((f) => f.new_name && f.picked);
  $("names-run").onclick = async () => {
    const chosen = pickedNames();
    const yes = await MM.ask({
      title: "Rename " + plural(chosen.length, "folder") + "?", list: chosen.map((f) => f.name + "\n→ " + f.new_name),
      note: "Only the folder names change, not the pages.", button: "Rename",
    });
    if (!yes) return;
    checking = true; updateButtons(); $("names-note").textContent = "";
    try {
      const result = await post("/api/admin/names/fix", { chosen: chosen.map(({ author, name, new_name }) => ({ author, name, new_name })) });
      if (result.failed.length) $("names-note").textContent = "Not renamed:\n" + result.failed.join("\n");
      await checkNames("Renamed " + plural(result.renamed, "folder") + ". ");
    } catch (error) { checking = false; updateButtons(); $("names-note").textContent = error.message; }
  };

  // ---------- buttons ----------
  function updateButtons() {
    $("convert-run").disabled = running;
    const names = pickedNames().length;
    $("names-check").disabled = running || checking;
    $("names-run").hidden = !found.some((f) => f.new_name);
    $("names-run").disabled = running || checking || !names;
    $("names-run").textContent = names ? "Rename " + plural(names, "folder") : "Rename";
    const moves = chosen().length, possible = downloads.filter(ready).length, unzips = waiting.filter((z) => z.picked).length;
    $("grab-run").disabled = running || !moves;
    $("grab-run").textContent = moves ? "Move " + plural(moves, "zip") : "Move";
    $("grab-all").hidden = !possible; $("grab-all").textContent = moves < possible ? "Select all" : "Select none";
    $("unzip-run").disabled = running || !unzips;
    $("unzip-run").textContent = unzips ? "Unzip " + plural(unzips, "zip") : "Unzip";
    $("unzip-all").hidden = !waiting.length; $("unzip-all").textContent = unzips < waiting.length ? "Select all" : "Select none";
  }

  async function load() {
    try { await Promise.all([loadDownloads(), loadWaiting()]); }
    catch (_) { $("grab-note").textContent = "Could not load. Is the program still running in the terminal?"; }
    updateButtons();
  }

  MM.shortcuts([["/", "Search the library"]]);
  // the zips link of an author page goes straight to "Unzip"; a job that is still running is picked up again
  load().then(() => { if (location.hash) document.querySelector(location.hash)?.scrollIntoView(); });
  getJson("/api/job?from=0").then(({ job }) => { if (job && job.running) follow().then(load); }).catch(() => {});
})();
