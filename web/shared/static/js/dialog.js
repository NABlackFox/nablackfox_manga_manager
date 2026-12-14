/* dialog.js — the one popup of the web UI: questions (MM.ask) and messages (MM.tell)

   It only knows how a popup looks and behaves. What it says comes from the code that asks:

     if (!await MM.ask({ title: "Delete this manga?", list: [name], button: "Delete", danger: true })) return;
     const name = await MM.ask({ title: "Name of the new author folder", input: "Suggested name", button: "Create" });
     await MM.tell({ title: "Could not delete it", text: error.message, bad: true });

   title     the question or message, one line
   text      a sentence below it. Can also be a page element from MM.el(...)
   list      [text, ...] shown as rows; scrolls when it is long. numbered: true puts 1, 2, 3 in front
   note      small print at the end
   button    what the button does: "Delete", "Merge", ... never just "OK"
   danger    something is thrown away: red button, and Enter means Cancel
   input     ask for a text; this is what stands in the box at first
   bad       (tell) it is about something that went wrong                                        */
(() => {
  const { el } = MM;
  let count = 0;

  // Resolves to the closed <dialog>. returnValue is "yes" when the button was pressed; Esc, Cancel and a click
  // outside leave it empty.
  function open({ title, text, list, numbered, note, button, danger, bad }, { cancel, field }) {
    const heading = el("h2", { id: "dialog-title-" + ++count }, title);
    const body = el("div", { className: "dialog-body" });
    if (text) body.append(el("div", {}, text));
    if (list && list.length) body.append(el(numbered ? "ol" : "ul", {}, ...list.map((row) => el("li", {}, row))));
    if (field) body.append(field);
    if (note) body.append(el("p", { className: "dialog-note" }, note));

    const yes = el("button", { type: "submit", value: "yes", className: danger ? "btn danger" : "btn" }, button);
    const no = el("button", { type: "button", className: "btn ghost", onclick: () => dialog.close() }, "Cancel");
    const dialog = el("dialog", { className: bad ? "dialog bad" : "dialog", tabIndex: -1 },
      el("form", { method: "dialog" }, heading, body, el("div", { className: "dialog-buttons" }, ...(cancel ? [no, yes] : [yes]))));
    dialog.setAttribute("aria-labelledby", heading.id);

    // a click outside closes it, but not when the mouse was pressed inside (selecting text)
    let pressedOutside = false;
    dialog.onpointerdown = (e) => { pressedOutside = e.target === dialog; };
    dialog.onclick = (e) => { if (e.target === dialog && pressedOutside) dialog.close(); };

    // The shortcuts of the page behind must not see any key. Esc, Enter and Tab are handled by the browser itself.
    // A key that is still held down from before must not answer the question.
    const keys = (e) => {
      e.stopImmediatePropagation();
      if (e.repeat && e.key === "Enter") e.preventDefault();
    };
    window.addEventListener("keydown", keys, true);

    document.body.append(dialog);
    dialog.showModal();
    if (field) field.select(); else (danger && cancel ? no : yes).focus();
    return new Promise((resolve) => {
      dialog.onclose = () => {
        window.removeEventListener("keydown", keys, true);
        // the second click of a double click must not land on what is behind the popup
        const second = (e) => { if (e.detail > 1) { e.preventDefault(); e.stopImmediatePropagation(); } };
        window.addEventListener("click", second, true);
        setTimeout(() => window.removeEventListener("click", second, true), 500);
        dialog.remove();
        resolve(dialog);
      };
    });
  }

  // true or false. With input: the typed text, or null for Cancel.
  MM.ask = async (options) => {
    const asksText = options.input !== undefined;
    const field = asksText && el("input", { type: "text", className: "dialog-input", value: options.input, required: true, autocomplete: "off" });
    if (field) field.setAttribute("aria-label", options.title);
    const yes = (await open(options, { cancel: true, field })).returnValue === "yes";
    return asksText ? (yes ? field.value : null) : yes;
  };

  MM.tell = async (options) => { await open({ button: "Close", ...options }, { cancel: false }); };
})();
