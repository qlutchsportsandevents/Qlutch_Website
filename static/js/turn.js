/* The group spin, "The turn". The server picks and saves the group; this bowls the ball to
   the answer. Without this script the same form posts and the page reloads with the result. */
(() => {
  const form = document.getElementById("turn");
  if (!form) return;
  const $ = (s, root = form) => root.querySelector(s);
  const ball = $(".turn-ball");
  const seam = $(".turn-seam");
  const trail = $(".turn-trail");
  const go = $("[data-turn-go]");
  const title = $("[data-turn-title]");
  const text = $("[data-turn-text]");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const AT = { A: 62, B: 313 }; // where each letter stands, in SVG units
  const place = (x, y, s) => `translate(${x}px, ${y}px) scale(${s})`;
  const path = (g) => `M187 404C187 340 187 290 187 252Q${g === "A" ? 160 : 214} 190 ${AT[g]} 112`;

  const draw = (g) => trail.setAttribute("d", path(g));
  if (form.dataset.group) draw(form.dataset.group);
  if (!go) return;

  /** Run-up: the ball twirls in the hand until the server answers. */
  const twirl = () =>
    calm
      ? null
      : seam.animate([{ transform: "rotate(0)" }, { transform: "rotate(360deg)" }], {
          duration: 700,
          iterations: Infinity,
        });

  /** Bowl: forward, pitch at 50%, then turn to the group. */
  const bowl = (g) => {
    draw(g);
    if (calm) return Promise.resolve();
    const x = AT[g];
    const time = { duration: 2000, fill: "forwards" };
    seam.animate(
      [{ transform: "rotate(0)" }, { transform: `rotate(${g === "A" ? -1440 : 1440}deg)` }],
      time,
    );
    trail.animate(
      [
        { strokeDashoffset: 1 },
        { strokeDashoffset: 0.55, offset: 0.5 },
        { strokeDashoffset: 0.52, offset: 0.58 },
        { strokeDashoffset: 0 },
      ],
      time,
    );
    return ball.animate(
      [
        { transform: place(187, 404, 1), easing: "ease-out" },
        { transform: place(187, 418, 1.05), offset: 0.08, easing: "cubic-bezier(.3,.5,.6,1)" },
        { transform: place(187, 300, 0.95), offset: 0.3, easing: "ease-in" },
        { transform: place(187, 252, 0.66), offset: 0.5 },
        { transform: place(187, 250, 0.74), offset: 0.58, easing: "cubic-bezier(.3,.1,.2,1)" },
        { transform: place((187 + x) / 2, 170, 0.6), offset: 0.78, easing: "cubic-bezier(.2,.6,.2,1)" },
        { transform: place(x, 112, 0.42) },
      ],
      time,
    ).finished;
  };

  let busy = false;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (busy) return;
    busy = true;
    go.setAttribute("aria-disabled", "true");
    const hand = twirl();
    let data;
    try {
      const response = await fetch(location.pathname, {
        method: "POST",
        headers: { Accept: "application/json" },
        body: new FormData(form),
      });
      data = await response.json();
      if (!response.ok) throw new Error(data.error);
    } catch (err) {
      // Trying again is safe: if the group was saved, the server gives the same one back.
      hand?.cancel();
      const known = data?.error;
      title.textContent = known ? "You can't spin right now." : "That didn't go through.";
      text.textContent = known || "Check your connection and bowl again.";
      go.removeAttribute("aria-disabled");
      busy = false;
      return;
    }
    hand?.cancel();
    await bowl(data.group);
    form.dataset.group = data.group;
    title.textContent = `You're in Group ${data.group}.`;
    text.innerHTML = data.result; // our own template, escaped by Django
    document.querySelector("[data-turn-groups]").innerHTML = data.groups;
    const done = $("[data-turn-done]");
    done.hidden = false;
    if (document.activeElement === go || document.activeElement === document.body) {
      $("a", done).focus({ preventScroll: true });
    }
    go.remove();
  });
})();
