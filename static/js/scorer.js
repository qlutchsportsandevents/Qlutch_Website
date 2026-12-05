// The scorer screen's small vanilla-JS island. Event delegation, so it keeps working
// after HTMX swaps the panel. (M8 grows this into the offline outbox.)
(() => {
  // Bottom sheets: <button data-open="wicket"> opens <dialog id="wicket">.
  document.addEventListener("click", (e) => {
    const opener = e.target.closest("[data-open]");
    if (opener) {
      document.getElementById(opener.dataset.open)?.showModal();
      return;
    }
    const closer = e.target.closest("[data-close]");
    if (closer) closer.closest("dialog")?.close();
  });

  // Tapping the backdrop closes a sheet.
  document.addEventListener("click", (e) => {
    if (e.target instanceof HTMLDialogElement && e.target.open) e.target.close();
  });

  // Extras chips are radios that can be tapped again to switch off.
  document.addEventListener("pointerdown", (e) => {
    const radio = e.target.closest("input[type=radio][data-toggle]");
    if (radio) radio.dataset.was = radio.checked ? "1" : "";
  });
  document.addEventListener("click", (e) => {
    const radio = e.target.closest("input[type=radio][data-toggle]");
    if (radio && radio.dataset.was === "1") {
      radio.checked = false;
      radio.dataset.was = "";
    }
  });
})();
