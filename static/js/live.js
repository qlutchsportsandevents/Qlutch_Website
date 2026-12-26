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

  // Football's clock. The server sends when the period started; the minutes are counted here.
  const tick = () => {
    document.querySelectorAll("[data-clock-start]").forEach((el) => {
      const { clockStart, clockBase, clockLength } = el.dataset;
      const seconds = Math.max(0, Math.floor((Date.now() - Number(clockStart)) / 1000));
      const length = Number(clockLength) * 60;
      const two = (n) => String(n).padStart(2, "0");
      const shown = Number(clockBase) * 60 + Math.min(seconds, length);
      const over = seconds - length;
      el.textContent =
        `${two(Math.floor(shown / 60))}:${two(shown % 60)}` +
        // Long past the end, the period was never ended: don't count the hours since.
        (over > 1800 ? "+" : over > 0 ? ` +${Math.floor(over / 60)}:${two(over % 60)}` : "");
    });
  };
  tick();
  setInterval(tick, 1000);
})();
