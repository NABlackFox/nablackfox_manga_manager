/* download.js — the Download page (/download): connect to the site and disconnect */
(() => {
  const { $, getJson, post } = MM;
  const OFFLINE = "Nothing is sent to the site until you press Connect.";

  // state: [look, title, text, button]
  const STATES = {
    off: () => ["off", "Not connected", OFFLINE, "Connect"],
    connecting: (s) => ["busy", "Connecting, try " + s.number + " of " + s.of, "The site often needs a few tries.", "Cancel"],
    connected: (s) => ["on", "Connected", "The site answered in " + s.seconds.toFixed(1) + " s and accepted your API key.", "Disconnect"],
    unreachable: () => ["bad", "The site could not be reached", "It may be down or unstable right now. Try again later.", "Connect"],
    unsafe: () => ["bad", "Stopped: this may not be the real site", "Its certificate is not valid, so your API key was not sent. Something on your network may be in between.", "Connect"],
    bad_key: () => ["bad", "The API key does not work", "Check NHENTAI_API_KEY in the .env file, then restart the program.", "Connect"],
    refused: () => ["bad", "The site refused the request", "It may be blocking your network, or the API key may not be allowed to do this.", "Connect"],
    busy: (s) => ["bad", "Too many requests", "The site asks you to wait " + s.wait + " seconds.", null],
    problem: (s) => ["bad", "The site has a problem", (s.status ? "It answered with error " + s.status + ". " : "") + "Try again later.", "Connect"],
    no_key: () => ["off", "No API key", "Add a line NHENTAI_API_KEY=your key to the .env file next to main.py, then restart the program.", null],
  };
  let current = "", timer = 0, asked = 0;

  function show(answer) {
    const [look, title, text, button] = STATES[answer.state](answer);
    current = answer.state;
    $("connect").dataset.look = look;
    if ($("state").textContent !== title) $("state").textContent = title;
    if ($("detail").textContent !== text) $("detail").textContent = text;
    $("switch").hidden = !button;
    $("switch").textContent = button || "";
    $("switch").classList.toggle("ghost", button !== "Connect");
    clearTimeout(timer);
    if (current === "connecting" || current === "busy") timer = setTimeout(refresh, 500);     // only then something changes by itself
  }

  // An answer is only shown when nothing newer was asked meanwhile
  async function ask(question) {
    const mine = ++asked;
    try {
      const answer = await question;
      if (mine === asked) show(answer);
    } catch (_) {
      if (mine !== asked) return;
      clearTimeout(timer);
      current = "";
      $("connect").dataset.look = "bad";
      $("state").textContent = "Lost contact with the program";
      $("detail").textContent = "Is it still running in the terminal? Then reload this page.";
      $("switch").hidden = true;
    }
  }
  const refresh = () => ask(getJson("/api/download/state"));       // asks only this program, never the site

  $("switch").onclick = async () => {
    $("switch").disabled = true;
    await ask(post("/api/download/" + (current === "connecting" || current === "connected" ? "disconnect" : "connect")));
    $("switch").disabled = false;
  };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });   // another tab may have changed it
  MM.shortcuts([]);
  refresh();
})();
