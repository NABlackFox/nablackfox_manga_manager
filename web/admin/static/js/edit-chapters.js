/* edit-chapters.js — the list with the start of every chapter, sub chapters, and "Start chapter here" */
(() => {
  const { $, el, edit } = MM;
  const { send, change, alone, reopen, PROLOGUE, isFull, chapterName, pageLabel, oldNames } = edit;

  function chapterRow({ chapter, starts }) {
    const input = el("input", { type: "number", className: "field", min: 1, value: starts.length ? starts[0] : "", placeholder: "no marker" });
    input.setAttribute("aria-label", "First page of chapter " + chapter);
    const button = el("button", { type: "button", className: "btn ghost" }, starts.length ? "Move" : "Set");
    const move = () => change("marker", { chapter, start: Number(input.value) },
      (plan) => ({
        title: "Start chapter " + chapter + " at page " + Number(input.value) + "?", list: plan.lines, note: oldNames(plan.old_names), button: starts.length ? "Move" : "Set",
      }));
    input.oninput = () => { button.disabled = !input.value || (starts.length === 1 && Number(input.value) === starts[0]); };
    input.onkeydown = (e) => { if (e.key === "Enter" && !button.disabled) move(); };
    button.onclick = move; input.oninput();
    const kind = kindButton(chapter, starts);
    const state = starts.length > 1 ? "More than one marker: pages " + starts.join(", ") : "";
    return el("li", {}, el("span", {}, chapterName(chapter)), el("label", {}, "starts at page ", input), button, ...(kind ? [kind] : []), el("span", { className: "row-state" }, state));
  }

  // "Make sub chapter" (3 becomes 2.5) or "Make full chapter" (2.5 becomes 3). The list and the bar at the bottom use it.
  const otherKind = (chapter) => isFull(chapter) ? "sub chapter" : "full chapter";

  // The first chapter can only be a full one, and a prologue has no sub chapters.
  function canChangeKind(chapter, starts) {
    const first = edit.data.chapters[0].chapter;
    return starts.length > 0 && !(isFull(chapter) && (chapter === first || (first === PROLOGUE && chapter === 1)));
  }

  function changeKind(chapter, done, failed) {
    const word = otherKind(chapter);
    return change("kind", { chapter, sub: isFull(chapter) },
      (plan) => ({
        title: "Make chapter " + chapter + " a " + word + "?", button: "Make " + word,
        text: "It becomes chapter " + plan.number + (plan.lines.length > 1 ? ", and other chapters get new numbers." : "."), list: plan.lines,
        note: [plan.name ? "New folder name: " + plan.name + "." : plan.taken ? 'The folder keeps its name, because "' + plan.taken + '" already exists.' : "",
          oldNames(plan.old_names)].filter(Boolean).join(" "),
      }), done, failed);
  }

  const kindButton = (chapter, starts) => !canChangeKind(chapter, starts) ? null
    : el("button", { type: "button", className: "btn ghost", onclick: () => changeKind(chapter, reopen) }, "Make " + otherKind(chapter));

  Object.assign(edit, { otherKind, canChangeKind, changeKind });

  // ---------- starting a chapter on a page ----------
  // The server decides the chapter number and checks that it is allowed. On the first page it is the prologue.
  edit.newChapter = (index) => alone(async () => {
    const [full, sub] = await Promise.all([
      send("new", "plan", { index, sub: false }),
      send("new", "plan", { index, sub: true }).catch((error) => ({ error: error.message })),
    ]);
    const choice = (value, label, plan) => plan.error ? { value, label, off: plan.error } : {
      value, label: label + ": Chapter " + plan.chapter, list: plan.lines,
      note: [oldNames(plan.old_names), "A wrong chapter can be fixed under Chapters, above the pages."].filter(Boolean).join(" "),
    };
    const page = pageLabel(edit.data.pages[index]);
    const asSub = await MM.ask({
      title: full.chapter === PROLOGUE ? "Make " + page.toLowerCase() + " the prologue?" : full.inside ? page + " is in the middle of a chapter. Insert a new chapter here?" : "Start a new chapter on " + page.toLowerCase() + "?",
      button: "Add chapter", choices: [choice(false, full.chapter === PROLOGUE ? "Prologue" : "Full chapter", full), choice(true, "Sub chapter", sub)],
    });
    if (asSub === null) return;
    await reopen(await send("new", "run", { index, sub: asSub }), edit.data.pages[index].number);
  }, (text) => MM.tell({ title: "No chapter was added", text, bad: true }));

  edit.draws.push(() => {
    $("chapter-list").replaceChildren(...edit.data.chapters.map(chapterRow));
    if (!edit.data.chapters.length) $("chapter-list").append(el("li", { className: "empty" }, "The pages of this manga are not numbered 0001, 0002, ... Use Admin > Convert to WebP and fix page names first."));
  });
})();
