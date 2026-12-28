/* edit-arrange.js — putting the chapters in another order */
(() => {
  const { $, el, edit } = MM;
  const { change, reopen, chapterName, oldNames } = edit;

  // Rows are dragged. Every row keeps the chapter name of now, so it is clear which is which. New numbers come after the change.
  let arranged = [];               // the chapters of now, in their new order
  const movedRows = new Set();     // the chapters that were dragged
  const arrangeRows = () => edit.data.rearrange ? edit.data.rearrange.chapters : [];

  function drawArrange() {
    const rows = arrangeRows(), problem = edit.data.rearrange && edit.data.rearrange.problem;
    $("arrange-form").hidden = !rows.length;
    $("arrange-hint").textContent = problem ? "Not possible yet: " + problem
      : "Merged in the wrong order? Drag the chapters into the order they should be read. They keep the names they have now while you move them; after you confirm, they are numbered by their place.";
    $("arrange-list").replaceChildren(...arranged.map((chapter) => {
      const { first, last, pages } = rows.find((row) => row.chapter === chapter);
      const row = MM.dragRow(chapter, el("span", {}, chapterName(chapter)), el("small", {}, pages === 1 ? "page " + first : "pages " + first + "-" + last + " (" + pages + ")"));
      row.classList.toggle("moved", movedRows.has(chapter));
      return row;
    }));
    $("arrange-run").disabled = $("arrange-reset").disabled = arranged.every((chapter, i) => chapter === rows[i].chapter);
  }

  MM.dragList($("arrange-list"), (key) => {
    const before = arranged.join();
    arranged = MM.dragOrder($("arrange-list")).map(Number);
    if (arranged.join() !== before) movedRows.add(Number(key));
    if (arranged.every((n, i) => n === arrangeRows()[i].chapter)) movedRows.clear();
    drawArrange();
  });

  function resetArrange() {
    arranged = arrangeRows().map((row) => row.chapter);
    movedRows.clear();
    drawArrange();
  }

  $("arrange-reset").onclick = resetArrange;
  $("arrange-run").onclick = () => change("rearrange", { order: arranged },
    (plan) => ({ title: "Change the order of the chapters?", button: "Re-arrange", list: plan.lines, note: oldNames(plan.old_names) }), reopen);

  edit.draws.push(resetArrange);
})();
