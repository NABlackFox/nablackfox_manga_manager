/* drag.js — a list whose rows are put in another order (MM.dragList): by dragging, or with the arrow keys

   list    the <ol>. Its rows come from MM.dragRow(key, ...children)
   moved   called with the key of the row that was moved, after the row stands in its new place. MM.dragOrder(list) gives the new
           order. The page may draw all rows again then */
(() => {
  const { el } = MM;

  MM.dragRow = (key, ...children) => {
    const row = el("li", { draggable: true, tabIndex: 0, title: "Drag, or use the arrow keys" }, ...children);
    row.dataset.key = key;
    return row;
  };

  // the keys as they stand now, always as text
  MM.dragOrder = (list) => [...list.children].map((row) => row.dataset.key);

  MM.dragList = (list, moved) => {
    let dragged = null;              // the row that is being dragged

    list.addEventListener("dragstart", (e) => {
      const row = dragged = e.target.closest("li");
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", row.textContent);              // Firefox does not drag without it
      setTimeout(() => row.classList.add("dragging"));                    // later, so the picture at the mouse is not faded
    });
    // The row moves along while it is dragged, so its new place is visible before it is dropped
    list.addEventListener("dragover", (e) => {
      if (!dragged) return;
      e.preventDefault();
      const over = e.target.closest("li");
      if (!over || over === dragged) return;
      const box = over.getBoundingClientRect();
      if (e.clientY < box.top + box.height / 2) over.before(dragged); else over.after(dragged);
    });
    list.addEventListener("drop", (e) => { if (dragged) e.preventDefault(); });
    list.addEventListener("dragend", () => {
      if (!dragged) return;
      const { key } = dragged.dataset;
      dragged.classList.remove("dragging");
      dragged = null;
      moved(key);
    });

    list.addEventListener("keydown", (e) => {
      const row = e.target;
      if (row.parentElement !== list) return;                             // a button in the row
      const next = e.key === "ArrowUp" ? row.previousElementSibling : e.key === "ArrowDown" ? row.nextElementSibling : null;
      if (!next) return;
      e.preventDefault();
      if (e.key === "ArrowUp") next.before(row); else next.after(row);
      const { key } = row.dataset;
      moved(key);
      [...list.children].find((li) => li.dataset.key === key)?.focus();
    });
  };
})();
