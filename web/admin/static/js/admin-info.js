/* admin-info.js — "Fill in manga info" on the Admin page. This page asks for one manga after the other, so it ends when the page
   is closed. What is done is saved; the next look only finds the rest. The program itself keeps to the speed limit. */
(() => {
  const { $, el, getJson, post, mangaQuery } = MM;
  let left = [], total = 0, seconds = 0;           // left: [{ author, name }], seconds: for all of total
  let running = false, stopping = false, looking = false, wake = null;
  let count = {};

  const time = (s) => s < 90 ? "about a minute" : s < 5400 ? "about " + Math.round(s / 60) + " minutes" : "about " + Math.round(s / 3600) + " hours";
  const sleep = (ms) => new Promise((done) => { const timer = setTimeout(done, ms); wake = () => { clearTimeout(timer); done(); }; });

  function draw() {
    const one = $("info-which").value === "author";
    $("info-author").hidden = !one;
    for (const id of ["info-which", "info-author"]) $(id).disabled = running || looking;
    $("info-look").disabled = running || looking || (one && !$("info-author").value);
    $("info-run").hidden = !left.length && !running;
    $("info-run").textContent = running ? (stopping ? "Stopping…" : "Stop") : "Start";
    $("info-run").classList.toggle("ghost", running);
    $("info-run").disabled = stopping;
    $("info-meter").hidden = !running;
    $("info-bar").style.width = (total ? (total - left.length) / total * 100 : 0) + "%";
  }

  const rest = () => left.length + " manga" + (left.length ? ", " + time(seconds * left.length / total) : "");
  const forget = () => { left = []; $("info-state").textContent = ""; $("info-note").textContent = ""; draw(); };
  $("info-author").oninput = forget;
  $("info-which").oninput = () => { forget(); if ($("info-which").value === "author") loadAuthors(); };

  // Every author folder with manga in it. Read again every time this choice is made, because a folder can be new
  async function loadAuthors() {
    const list = $("info-author"), before = list.value;
    try {
      const authors = (await getJson("/api/library")).filter((author) => author.count);
      list.replaceChildren(el("option", { value: "" }, authors.length ? "Choose an author…" : "No author has manga yet"),
        ...authors.map((author) => el("option", { value: author.name }, author.name + " (" + author.count + ")")));
      if (authors.some((author) => author.name === before)) list.value = before;
    } catch (_) { $("info-note").textContent = "Could not load the authors. Is the program still running in the terminal?"; }
    draw();
  }

  $("info-look").onclick = async () => {
    looking = true; forget(); $("info-log").replaceChildren(); $("info-state").textContent = "Looking…";
    try {
      const plan = await post("/api/admin/info/plan", { which: $("info-which").value, author: $("info-author").value });
      left = plan.manga; total = left.length; seconds = plan.seconds;
      $("info-state").textContent = [left.length ? rest() + "." : "Nothing to fill in.",
        plan.no_number ? plan.no_number + " without a gallery number left out." : "", plan.broken ? plan.broken + " with a broken meta.json left out." : ""].filter(Boolean).join(" ");
    } catch (error) { $("info-state").textContent = ""; $("info-note").textContent = error.message; }
    looking = false; draw();
  };

  const log = (kind, text) => $("info-log").append(el("li", { className: kind }, text));

  async function run() {
    running = true; stopping = false; count = { filled: 0, same: 0, gone: 0, failed: 0 };
    $("info-note").textContent = ""; $("info-log").replaceChildren(); draw();
    try {
      while (left.length && !stopping) {
        const manga = left[0];
        $("info-state").textContent = rest() + " left";
        $("info-now").textContent = manga.author + " / " + manga.name;
        const answer = await post("/api/admin/info/run?" + mangaQuery(manga.author, manga.name));
        if (answer.wait) {
          $("info-now").textContent = answer.why;
          if (!stopping) await sleep(answer.wait * 1000);
          continue;
        }
        count[answer.done]++;
        if (answer.done === "gone") log("warn", "Not on the site any more: " + manga.author + " / " + manga.name);
        if (answer.done === "failed") log("bad", manga.author + " / " + manga.name + ": " + answer.why);
        left.shift(); draw();
      }
    } catch (error) { $("info-note").textContent = error.message; }
    running = stopping = false; $("info-now").textContent = "";
    $("info-state").textContent = [count.filled + " filled in", count.same ? count.same + " had nothing new" : "", count.gone ? count.gone + " not on the site any more" : "",
      count.failed ? count.failed + " failed" : ""].filter(Boolean).join(", ") + "." + (left.length ? " " + rest() + " left." : "");
    draw();
  }

  $("info-run").onclick = () => {
    if (!running) return run();
    stopping = true; draw();           // the one that is being asked for is still finished
    if (wake) wake();
  };
  draw();
})();
