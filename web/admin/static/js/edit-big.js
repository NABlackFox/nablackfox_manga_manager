/* edit-big.js — one page as a big picture, with the buttons for this page */
(() => {
  const { el, edit } = MM;
  const { PROLOGUE, pageLabel } = edit;

  // Only to look closely at this page. It fits the screen first; a click shows the full size and scrolls to the clicked spot.
  edit.showBig = (page, i) => {
    const img = el("img", { alt: pageLabel(page), src: "/img?" + edit.query + "&i=" + i + "&v=" + edit.data.version });
    const view = el("div", { className: "big-view" }, img);
    const canZoom = () => img.classList.toggle("can-zoom", view.classList.contains("full") || img.naturalWidth > img.clientWidth + 1);
    img.onload = canZoom;
    img.onclick = (e) => {
      if (e.detail > 1 || !canZoom()) return;
      const spot = img.getBoundingClientRect(), x = (e.clientX - spot.left) / spot.width, y = (e.clientY - spot.top) / spot.height;
      view.classList.toggle("full");
      view.scrollTo(x * img.clientWidth - view.clientWidth / 2, y * img.clientHeight - view.clientHeight / 2);
    };

    // the questions come after the picture is closed, and are only about this page
    const action = (text, className, run) => el("button", {
      type: "button", className, disabled: page.number === null, title: page.number === null ? "This page has no page number" : "",
      onclick: () => { dialog.close(); run(); },
    }, text);
    const close = el("button", { type: "button", className: "btn ghost", onclick: () => dialog.close() }, "Close");
    const dialog = el("dialog", { className: "big", tabIndex: -1 },
      el("div", { className: "big-bar" }, el("h2", {}, pageLabel(page) + (page.chapter === null ? "" : page.chapter === PROLOGUE ? ", start of the prologue" : ", start of chapter " + page.chapter)),
        action("Start chapter here", "btn", () => edit.newChapter(i)), action("Delete this page", "btn ghost danger", () => edit.deletePages([page.number])), close),
      view);
    dialog.setAttribute("aria-label", pageLabel(page));

    let pressedOutside = false;
    dialog.onpointerdown = (e) => { pressedOutside = e.target === dialog; };
    dialog.onclick = (e) => { if (e.target === dialog && pressedOutside && e.detail < 2) dialog.close(); };
    dialog.onkeydown = (e) => e.stopPropagation();       // the shortcuts of the page behind must not see any key
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    dialog.showModal();
    close.focus();
  };
})();
