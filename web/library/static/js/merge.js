/* merge.js — merge mode of the author page (MM.mergeMode): click the manga in reading order, then merge them into one

   While it is on, a click on a card selects it instead of opening it (Ctrl-click still opens it in a new tab). The number on a
   cover is its place in the new manga. The bar at the bottom of the screen has the same order as a list. */
MM.mergeMode = ({ author, onDone }) => {
  const { $, enc, post, el } = MM;
  const count = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  let on = false, busy = false;
  let chosen = [];                   // folder names, in reading order

  function draw() {
    $("merge-toggle").textContent = on ? "Exit merge mode" : "Merge mode";
    $("groups").classList.toggle("merging", on);
    $("merge-bar").hidden = !on;
    $("merge-bar").classList.toggle("busy", busy);
    document.querySelectorAll("#groups .card").forEach(drawCard);
    $("merge-order").hidden = !chosen.length;
    $("merge-order").replaceChildren(...chosen.map((name, i) => MM.dragRow(name, el("span", {}, el("b", {}, i + 1), name),
      el("button", { type: "button", className: "mini", title: "Take out", onclick: () => toggle(name) }, "×"))));
    $("merge-count").textContent = !chosen.length ? "Click the manga in the order they should be read."
      : chosen.length === 1 ? "1 selected, click the next one" : chosen.length + " selected";
    $("merge-none").hidden = !chosen.length;
    $("merge-run").disabled = busy || chosen.length < 2;
    $("merge-run").textContent = busy ? "Merging…" : chosen.length > 1 ? "Merge " + chosen.length + " manga" : "Merge";
  }

  function drawCard(card) {
    const place = chosen.indexOf(card.dataset.manga) + 1;
    let tick = card.querySelector(".tick");
    card.classList.toggle("picked", place > 0);
    if (!on) { if (tick) tick.remove(); return; }
    if (!tick) card.append(tick = el("span", { className: "tick" }));
    tick.textContent = place || "";
  }

  function toggle(name) {
    if (busy) return;
    const adds = !chosen.includes(name);
    chosen = adds ? [...chosen, name] : chosen.filter((n) => n !== name);
    $("merge-note").textContent = "";
    draw();
    if (adds) $("merge-order").scrollTop = $("merge-order").scrollHeight;
  }

  function set(next) {
    on = next; chosen = []; $("merge-note").textContent = "";
    draw();
  }

  async function run() {
    if (busy || chosen.length < 2) return;
    const names = chosen, send = (step) => post("/api/merge/" + step + "?a=" + enc(author), { names });
    busy = true; $("merge-note").textContent = ""; draw();
    try {
      const plan = await send("plan");
      const yes = await MM.ask({
        title: "Merge " + names.length + " manga in this order?", list: names, numbered: true, button: "Merge",
        note: "New folder: " + plan.output_name + "\n" + count(plan.pages, "page") + ", " + count(plan.chapters, "chapter")
          + (plan.subs ? ", " + count(plan.subs, "sub chapter") : "")
          + "\n\nThe old folders are moved to the recycle bin after the new folder was checked.",
      });
      if (!yes) return;
      const result = await send("run"), left = (result.recycle_errors || []).map((x) => x.name);
      await MM.tell({
        title: "Merge complete", text: result.pages + " pages saved to " + result.output_name + "."
          + (left.length ? "\n\nThese old folders could not be moved to the recycle bin:" : ""),
        list: left,
      });
      set(false);
      onDone();
    } catch (error) { $("merge-note").textContent = error.message; }
    finally { busy = false; draw(); }
  }

  $("merge-toggle").onclick = () => { if (!busy) set(!on); };
  $("merge-cancel").onclick = () => set(false);
  $("merge-none").onclick = () => { chosen = []; draw(); };
  $("merge-run").onclick = run;
  MM.dragList($("merge-order"), () => { chosen = MM.dragOrder($("merge-order")); draw(); });
  $("groups").addEventListener("click", (e) => {
    const card = e.target.closest(".card");
    if (!on || !card || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    toggle(card.dataset.manga);
  });

  return { close: () => set(false) };
};
