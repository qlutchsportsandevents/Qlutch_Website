// Public live summary. HTMX re-requests #live every 4 s while the match is live. The
// server answers 304 until the match changes, which the browser turns back into the
// copy it already has; skip that swap so nothing flickers or re-animates.
(() => {
  const versionOf = (html) => (html.match(/data-version="(\d+)"/) || [])[1];

  document.addEventListener("htmx:beforeSwap", (e) => {
    const target = e.detail.target;
    if (target.id !== "live") return;
    if (!e.detail.xhr || e.detail.xhr.status >= 400) {
      e.detail.shouldSwap = false; // keep the last good score on a network or server error
      return;
    }
    if (versionOf(e.detail.serverResponse) === target.dataset.version) {
      e.detail.shouldSwap = false;
    }
  });

  // Tell screen readers about the new score, once, from a region that is never swapped.
  document.addEventListener("htmx:afterSettle", () => {
    const live = document.getElementById("live");
    const status = document.getElementById("live-status");
    if (live && status && live.dataset.announce) status.textContent = live.dataset.announce;
  });
})();
