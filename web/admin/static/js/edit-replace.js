/* edit-replace.js — replacing one chapter of a merged manga with another folder of the same author */
(() => {
  const { $, el, edit } = MM;
  const { change, reopen, chapterName } = edit;

  let newVersion = null;           // name of the chosen folder

  function drawReplace() {
    $("replace-form").hidden = !edit.data.others.length;
    $("replace-hint").textContent = !edit.data.others.length ? "This author has no other folder with a new version of a chapter."
      : "Takes the pages of one chapter out and puts the pages of another folder in. To add a chapter, use Merge mode on the author page, then drag it to its place with Re-arrange.";
    const before = $("replace-chapter").value;
    $("replace-chapter").replaceChildren(...edit.data.chapters.map((c) => el("option", { value: c.chapter }, chapterName(c.chapter))));
    if (edit.data.chapters.some((c) => String(c.chapter) === before)) $("replace-chapter").value = before;

    const choose = (name) => { newVersion = name; drawReplace(); };
    const find = $("replace-find").value.trim().toLowerCase();
    const free = edit.data.others.filter((o) => o.name !== newVersion && o.name.toLowerCase().includes(find));
    $("replace-others").replaceChildren(...free.map((o) => el("li", {},
      el("button", { type: "button", onclick: () => choose(o.name) }, el("span", {}, o.name), el("small", {}, o.pages + " pages" + (o.merged ? ", merged" : ""))))));
    if (!free.length) $("replace-others").append(el("li", { className: "empty" }, "Nothing here."));
    $("replace-chosen").replaceChildren(newVersion === null ? el("li", { className: "empty" }, "Click the folder with the new version on the left.")
      : el("li", {}, el("span", {}, newVersion), el("button", { type: "button", className: "mini", title: "Take out", onclick: () => choose(null) }, "×")));
    $("replace-run").disabled = newVersion === null;
  }

  $("replace-find").oninput = drawReplace;
  $("replace-run").onclick = () => change("replace", { chapter: $("replace-chapter").value, folder: newVersion },
    (plan) => ({
      title: "Replace this chapter?", button: "Replace", list: plan.lines,
      note: "Afterwards the old pages of this chapter and this folder are moved to the recycle bin:\n• " + plan.recycled,
    }), reopen);

  edit.draws.push(() => {
    if (!edit.data.others.some((other) => other.name === newVersion)) newVersion = null;
    drawReplace();
  });
})();
