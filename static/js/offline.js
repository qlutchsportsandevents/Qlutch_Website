// Offline scoring (M8). With a signal and nothing waiting to sync, the scorer screen is the
// server's HTMX panel and this file only keeps a copy of the innings. Without a signal, or
// while balls wait to sync, it takes over the panel: taps are applied by the JS engine
// (scoring-engine.js), queued in IndexedDB, and posted in order to the API when the signal
// comes back. Every ball keeps the id it was given when it was tapped, so sending it twice
// is harmless.
//
// One record per match in IndexedDB:
//   base    the server's snapshot (matches/offline.py) as of the last synced op
//   outbox  [{op: "ball", id, expected_seq, event, recorded_at} | {op: "undo", ball_id}]
//   picks   batters/bowler chosen since the last ball, so a reload keeps them
//   error   set when the server refuses a queued op; syncing stops until it is cleared
(() => {
  "use strict";
  const root = document.getElementById("scorer");
  const E = window.QlutchEngine;
  if (!root || !E || !window.indexedDB) return;

  const matchId = Number(root.dataset.match);
  const screenUrl = root.dataset.screen;
  const api = root.dataset.api.replace(/scoring\/$/, ""); // .../matches/<id>/
  const csrf = () => {
    try {
      return JSON.parse(document.body.getAttribute("hx-headers") || "{}")["X-CSRFToken"] || "";
    } catch {
      return "";
    }
  };

  // --- IndexedDB: one store, one record per match ------------------------------------
  const dbp = new Promise((resolve, reject) => {
    const req = indexedDB.open("qlutch-scorer", 1);
    req.onupgradeneeded = () => req.result.createObjectStore("matches", { keyPath: "match" });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  function idb(mode, fn) {
    return dbp.then(
      (db) =>
        new Promise((resolve, reject) => {
          const tx = db.transaction("matches", mode);
          const req = fn(tx.objectStore("matches"));
          tx.oncomplete = () => resolve(req && req.result);
          tx.onerror = () => reject(tx.error);
        }),
    );
  }
  let rec = null; // the record, in memory; every change is written straight back
  let writes = Promise.resolve();
  function persist() {
    const copy = JSON.parse(JSON.stringify(rec));
    writes = writes.then(() => idb("readwrite", (s) => s.put(copy))).catch(() => {});
    return writes;
  }

  // --- The local innings: the base snapshot with the outbox applied -------------------
  function derive() {
    const b = rec.base;
    // A stack of innings states, newest last; `ball` is the id that produced each one.
    const stack = [
      { inn: b.before_last, ball: null },
      { inn: b.innings, ball: b.last_ball },
    ];
    let seq = b.seq;
    for (const op of rec.outbox) {
      if (op.op === "ball") {
        stack.push({ inn: E.deliver(stack[stack.length - 1].inn, op.event), ball: op.id });
        seq += 1;
      } else {
        stack.pop();
        seq -= 1;
      }
    }
    const top = stack[stack.length - 1];
    const below = stack[stack.length - 2];
    return { inn: top.inn, seq, lastBall: top.ball, canUndo: !!(top.ball && below && below.inn) };
  }

  function waiting() {
    return rec ? rec.outbox.length : 0;
  }

  // --- Modes ---------------------------------------------------------------------------
  let local = false; // true while this file draws the panel

  function snapshotOnPage() {
    const el = document.getElementById("scorer-snapshot");
    return el ? JSON.parse(el.textContent) : null;
  }

  // Batters/bowler already chosen on the server's pad, so going offline mid-over keeps them.
  function picksOnPage() {
    const picks = {};
    for (const role of ["striker", "non_striker", "bowler"]) {
      const input = root.querySelector(`#ballform input[type=hidden][name=${role}]`);
      if (input && input.value) picks[role] = Number(input.value);
    }
    return picks;
  }

  async function start() {
    rec = (await idb("readonly", (s) => s.get(matchId)).catch(() => null)) || null;
    const snap = snapshotOnPage();
    if ((!rec || !rec.outbox.length) && snap && navigator.onLine) {
      rec = { match: matchId, base: snap, outbox: [], picks: {}, error: null };
      await persist();
    } else if (!rec && snap) {
      rec = { match: matchId, base: snap, outbox: [], picks: {}, error: null };
      await persist();
    }
    if (!rec || !rec.base.innings) return;
    if (rec.outbox.length || rec.error || !navigator.onLine) goLocal(picksOnPage());
    sync();
  }

  function goLocal(picks) {
    if (!rec || !rec.base.innings) return;
    if (!local && picks) {
      rec.picks = Object.assign({}, rec.picks, picks);
      persist();
    }
    local = true;
    for (const d of root.querySelectorAll("dialog[open]")) d.close();
    render();
  }

  function backToServer() {
    local = false;
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(rec.picks || {})) if (v) q.set(k, v);
    const url = q.toString() ? `${screenUrl}?${q}` : screenUrl;
    window.htmx.ajax("GET", url, { target: "#scorer", swap: "innerHTML" });
  }

  // A fresh server panel: keep its snapshot as the new base (only when nothing is queued).
  document.addEventListener("htmx:afterSwap", (e) => {
    if (e.detail.target !== root || !rec) return;
    const snap = snapshotOnPage();
    if (snap && !rec.outbox.length && !rec.error) {
      rec.base = snap;
      rec.picks = {};
      persist();
    }
  });
  document.addEventListener("htmx:afterSwap", (e) => {
    if (e.detail.target === root && !rec) start();
  });

  // The server pad's last ball form, so a ball sent just as the signal drops is not lost.
  let lastPost = null;
  document.addEventListener(
    "submit",
    (e) => {
      const form = e.target;
      if (!(form instanceof HTMLFormElement) || local || !root.contains(form)) return;
      const target = form.getAttribute("hx-post") || "";
      if (!target.endsWith("/ball/")) {
        lastPost = null;
        return;
      }
      lastPost = Object.fromEntries(new FormData(form, e.submitter || undefined));
    },
    true,
  );
  document.addEventListener("htmx:sendError", () => {
    if (!rec || !rec.base.innings) return;
    const data = lastPost;
    lastPost = null;
    goLocal(picksOnPage());
    if (data && data.ball_id && !["retire", "penalty"].includes(data.action) && !data.bowler_replaced) {
      const crease = {
        striker: num(data.striker),
        non_striker: num(data.non_striker),
        bowler: num(data.bowler),
        alone: !data.non_striker,
      };
      queueBall(E.eventFromTap(crease, tapFrom(data)), data.ball_id);
    } else {
      toast("No signal. Tap it again: it will be saved on this phone.");
    }
  });
  window.addEventListener("offline", () => goLocal(picksOnPage()));
  window.addEventListener("online", () => sync());

  const num = (v) => (v === undefined || v === null || v === "" ? null : Number(v));

  // Form fields (the server's BallForm names) -> a tap for E.eventFromTap.
  function tapFrom(d) {
    const raw = String(d.runs || "0");
    const tap = {
      runs: parseInt(raw, 10) || 0,
      boundary: raw.endsWith("b"),
      delivery: d.delivery || "legal",
      runs_as: d.runs_as || "bat",
    };
    if (d.action === "wicket" && d.wicket_type) {
      tap.wicket = {
        kind: d.wicket_type,
        out_end: d.out_end || "striker",
        runs: parseInt(d.wicket_runs || "0", 10) || 0,
        crease_end: d.crease_end || "",
        fielder: num(d.fielder),
        second_fielder: num(d.second_fielder),
      };
    }
    return tap;
  }

  // --- Queueing ----------------------------------------------------------------------
  function newId() {
    if (crypto.randomUUID) return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  }

  function queueBall(event, id) {
    const now = derive();
    rec.outbox.push({
      op: "ball",
      id: id || newId(),
      expected_seq: now.seq,
      event,
      recorded_at: new Date().toISOString(),
    });
    rec.picks = {};
    persist();
    render();
    sync();
  }

  function undo() {
    const last = rec.outbox[rec.outbox.length - 1];
    // A ball never sent can just be dropped. One that was sent may be on the server
    // already (the answer can be lost), so it is undone there by id.
    if (last && last.op === "ball" && !last.sent) {
      rec.outbox.pop();
    } else if (derive().canUndo) {
      rec.outbox.push({ op: "undo", ball_id: derive().lastBall });
    } else {
      toast("Undo of that ball needs a signal.");
      return;
    }
    rec.picks = {};
    persist();
    render();
    sync();
  }

  // --- Sync ---------------------------------------------------------------------------
  let syncing = false;
  let retry = null;
  let backoff = 1000;

  function post(path, body) {
    return fetch(`${api}${path}`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
      body: JSON.stringify(body),
    });
  }

  function advanceBase(op) {
    const b = rec.base;
    if (op.op === "ball") {
      b.before_last = b.innings;
      b.innings = E.deliver(b.innings, op.event);
      b.last_ball = op.id;
      b.seq += 1;
    } else {
      b.innings = b.before_last;
      b.before_last = null;
      b.last_ball = null;
      b.seq -= 1;
    }
  }

  async function sync() {
    if (syncing || !rec || rec.error || !navigator.onLine) return;
    syncing = true;
    clearTimeout(retry);
    render();
    try {
      while (rec.outbox.length && !rec.error) {
        const op = rec.outbox[0];
        if (!op.sent) {
          op.sent = true;
          await persist();
        }
        let res;
        try {
          res =
            op.op === "ball"
              ? await post("balls/", { id: op.id, expected_seq: op.expected_seq, event: op.event, recorded_at: op.recorded_at })
              : await post("undo/", { ball_id: op.ball_id });
        } catch {
          retry = setTimeout(sync, backoff);
          backoff = Math.min(backoff * 2, 30000);
          break;
        }
        if (res.ok) {
          backoff = 1000;
          advanceBase(op);
          rec.outbox.shift();
        } else if (res.status >= 500 || res.status === 429) {
          retry = setTimeout(sync, backoff);
          backoff = Math.min(backoff * 2, 30000);
          break;
        } else {
          let body = {};
          try {
            body = await res.json();
          } catch {}
          rec.error = {
            status: res.status,
            detail:
              res.status === 401 || res.status === 403
                ? "Sign in again to send the waiting balls."
                : body.detail || "The server refused a waiting ball.",
          };
        }
        persist();
        render();
      }
    } finally {
      syncing = false;
    }
    if (rec && !rec.outbox.length && !rec.error && navigator.onLine && local) backToServer();
    else render();
  }

  async function discard() {
    rec.outbox = [];
    rec.error = null;
    rec.picks = {};
    await persist();
    if (navigator.onLine) {
      local = false;
      window.location.reload();
    } else {
      render();
    }
  }

  // --- Drawing the panel ----------------------------------------------------------------
  const esc = (s) =>
    String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const name = (id) => esc(rec.base.names[String(id)] || "—");
  const overs = (balls, bpo) => (balls % bpo ? `${Math.floor(balls / bpo)}.${balls % bpo}` : `${balls / bpo}`);
  const rate = (runs, balls, bpo) => (balls ? ((runs * bpo) / balls).toFixed(2) : null);
  let message = "";
  let messageTimer = null;

  function toast(text) {
    message = text;
    clearTimeout(messageTimer);
    messageTimer = setTimeout(() => {
      message = "";
      if (local) render();
    }, 4000);
    if (local) render();
  }

  function syncBar() {
    const n = waiting();
    if (rec.error) {
      return `<div role="alert" class="mx-4 mt-2 rounded-xl bg-leather/15 p-3 text-sm text-leather ring-1 ring-leather/30 ring-inset">
        <p class="font-semibold">${esc(rec.error.detail)}</p>
        <p class="mt-1 text-steel/70">${n} ball${n === 1 ? "" : "s"} on this phone didn't reach the server.</p>
        <button type="button" data-local="discard" class="btn btn-secondary mt-3 h-11 text-sm">Discard them and reload</button>
      </div>`;
    }
    const online = navigator.onLine;
    const text = !online
      ? `No signal · ${n ? `${n} saved on this phone` : "scoring on this phone"}`
      : n
        ? `Sending ${n} ball${n === 1 ? "" : "s"}…`
        : "Back online";
    return `<p class="sync-bar mx-4 mt-2 flex items-center gap-2 rounded-xl bg-panel px-3 py-2 text-sm text-steel/70" data-sync="${online ? "online" : "offline"}" data-waiting="${n}">
      <span class="size-2 shrink-0 rounded-full ${online ? "bg-papaya live-dot" : "bg-steel/40"}" aria-hidden="true"></span>${text}</p>`;
  }

  function scoreStrip(inn, crease) {
    const r = inn.rules;
    const bpo = r.balls_per_over;
    const team = esc(rec.base.teams[String(inn.batting_team)] || "");
    let line;
    if (inn.target !== null) {
      const need = inn.target - inn.runs;
      const left = inn.max_legal_balls - inn.legal_balls;
      const rrr = !inn.complete && need > 0 ? rate(need, left, bpo) : null;
      line =
        need > 0
          ? `<span class="font-semibold text-steel">Need ${need}</span> off ${left} ball${left === 1 ? "" : "s"}${rrr ? ` · RRR ${rrr}` : ""}`
          : "Target reached";
    } else {
      line = `Run rate ${rate(inn.runs, inn.legal_balls, bpo) || "0.00"}`;
    }
    const rows = [];
    for (const [pid, onStrike] of [[crease.striker, true], [crease.non_striker, false]]) {
      if (pid === null || pid === undefined) continue;
      const b = inn.batters.find((x) => x.player === pid) || { runs: 0, balls: 0 };
      rows.push(`<p class="flex items-center justify-between ${onStrike ? "" : "text-steel/60"}">
        <span class="flex items-center gap-2 truncate"><span class="size-1.5 shrink-0 rounded-full ${onStrike ? "bg-papaya" : "bg-transparent"}" aria-hidden="true"></span><span class="truncate ${onStrike ? "font-semibold" : ""}">${name(pid)}</span>${onStrike ? '<span class="sr-only"> (on strike)</span>' : ""}</span>
        <span><span class="font-semibold">${b.runs}</span> <span class="text-steel/60">(${b.balls})</span></span></p>`);
    }
    if (crease.bowler !== null && crease.bowler !== undefined) {
      const l = inn.bowlers.find((x) => x.player === crease.bowler);
      const fig = l ? `${overs(l.legal_balls, bpo)}-${l.maidens}-${l.runs}-${l.wickets}` : "0-0-0-0";
      rows.push(`<p class="mt-1 flex items-center justify-between border-t border-steel/10 pt-2 text-steel/60"><span class="truncate">${name(crease.bowler)} <span class="text-steel/60">bowling</span></span><span>${fig}</span></p>`);
    }
    // This over: the one in progress, or the one just finished until the next ball.
    const over = inn.over;
    const cells = over ? over.cells.slice() : [];
    const legal = cells.filter((c) => c.legal).length;
    const n = Math.floor(inn.legal_balls / bpo) + 1;
    const done = inn.balls_this_over === 0 && inn.deliveries_this_over === 0 && inn.legal_balls;
    const label = done ? `Over ${n - 1} done` : `Over ${n}`;
    const shown = done || inn.deliveries_this_over ? cells : [];
    const filled = done || inn.deliveries_this_over ? legal : 0;
    const marks = shown
      .map((c, i) => `<li class="cell cell-${c.tone}${i === shown.length - 1 ? " cell-newest" : ""}">${esc(c.mark)}</li>`)
      .concat(Array.from({ length: Math.max(bpo - filled, 0) }, () => '<li class="cell cell-empty"></li>'))
      .join("");
    return `<section class="px-4 pt-2" aria-label="Score">
      <div class="flex items-baseline justify-between"><p class="label">${team}${inn.super_over ? ' · <span class="text-papaya">Super over</span>' : ""}</p>
      <p class="label">${inn.target !== null ? `Target ${inn.target}` : `Innings ${inn.number}`}</p></div>
      <div class="mt-1 flex items-end justify-between gap-4">
        <p class="text-[56px] leading-none font-extrabold tracking-tight tabular-nums" data-local-score>${inn.runs}<span class="text-steel/40">/</span>${inn.wickets}</p>
        <p class="pb-1 text-right tabular-nums"><span class="text-2xl font-semibold">${overs(inn.legal_balls, bpo)}</span><span class="text-steel/60"> / ${overs(inn.max_legal_balls, bpo)} ov</span></p>
      </div>
      <p class="mt-2 text-sm tabular-nums text-steel/60">${line}</p>
      ${rows.length ? `<div class="mt-3 grid gap-1 rounded-2xl bg-panel p-3 text-[15px] tabular-nums">${rows.join("")}</div>` : ""}
      <div class="mt-3"><p class="label mb-2">${label}</p><ol class="flex gap-2 overflow-x-auto pb-1" aria-label="This over">${marks}</ol></div>
    </section>`;
  }

  function toastHtml() {
    return message ? `<p role="status" class="toast bg-panel text-steel/80">${esc(message)}</p>` : "";
  }

  function undoButton(cls, text, now) {
    const can = rec.outbox.length || now.canUndo;
    return `<button type="button" data-local="undo" class="${cls}" ${can ? "" : "disabled"}>${text}</button>`;
  }

  function pickHtml(step, now) {
    const opts = step.options.length
      ? step.options.map((p) => `<button type="button" data-local="pick" data-role="${step.role}" data-player="${p}" class="row-btn">${name(p)}</button>`).join("")
      : '<p class="text-steel/60">Nobody is available.</p>';
    return `<section class="mt-auto px-4 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))]">${toastHtml()}
      <h2 class="mt-2 mb-3 text-lg font-semibold">${esc(step.title)}</h2><div class="grid gap-2">${opts}</div>
      <div class="mt-4">${undoButton("btn btn-secondary h-12 text-sm", "Undo last ball", now)}</div></section>`;
  }

  function overHtml(inn, now) {
    const done = inn.end_reason === "target_reached" ? "Target reached" : inn.end_reason === "all_out" ? "All out" : "Overs done";
    return `<section class="mt-auto px-4 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))]">${toastHtml()}
      <div class="mt-2 rounded-2xl bg-panel p-5"><p class="label">That ends the innings · ${done}</p>
      <p class="mt-2 text-3xl font-extrabold tracking-tight tabular-nums">${inn.runs}/${inn.wickets}</p>
      <p class="mt-1 text-sm text-steel/60">Connect to carry on. The next innings starts once these balls reach the server.</p></div>
      <div class="mt-4">${undoButton("btn btn-secondary h-12 text-sm", "Undo last ball", now)}</div></section>`;
  }

  function padHtml(inn, crease, now) {
    const batters = [[crease.striker, "striker"], [crease.non_striker, "non_striker"]].filter(([p]) => p !== null && p !== undefined);
    const who = batters
      .map(([p, end]) => `<label class="row-btn"><input class="sr-only" type="radio" name="out_end" value="${end}" ${end === "striker" ? "checked" : ""}><span class="truncate">${name(p)}</span></label>`)
      .join("");
    const fielders = inn.bowling_lineup.map((p) => [p, name(p)]);
    const kinds = [["bowled", "Bowled"], ["caught", "Caught"], ["run_out", "Run out"], ["lbw", "LBW"], ["stumped", "Stumped"], ["hit_wicket", "Hit wicket"], ["hit_ball_twice", "Hit twice"], ["obstructing_field", "Obstructing"]];
    return `<form id="localball" class="mt-auto flex flex-col gap-2 px-4 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
      ${toastHtml()}
      <fieldset class="flex gap-2" aria-label="Extras for the next ball">
        <label class="chip"><input type="radio" name="delivery" value="wide" data-toggle>Wide</label>
        <label class="chip"><input type="radio" name="delivery" value="no_ball" data-toggle>No ball</label>
        <span class="w-1" aria-hidden="true"></span>
        <label class="chip"><input type="radio" name="runs_as" value="bye" data-toggle>Bye</label>
        <label class="chip"><input type="radio" name="runs_as" value="leg_bye" data-toggle>Leg bye</label>
      </fieldset>
      <div class="grid grid-cols-3 gap-2">
        ${undoButton("key key-quiet", "Undo", now)}
        <button type="button" class="key key-quiet key-wicket" data-open="wicket">Wicket</button>
        <button type="button" class="key key-quiet" data-local="more">More</button>
        <button name="runs" value="3" class="key">3</button>
        <button name="runs" value="4b" class="key key-boundary" aria-label="Four (boundary)">4</button>
        <button name="runs" value="6b" class="key key-boundary" aria-label="Six">6</button>
        <button name="runs" value="0" class="key" aria-label="Dot ball">0</button>
        <button name="runs" value="1" class="key">1</button>
        <button name="runs" value="2" class="key">2</button>
      </div>
      <dialog id="wicket" class="sheet wicket-sheet" aria-labelledby="wicket-title">
        <div class="flex items-center justify-between"><h2 id="wicket-title" class="text-xl font-bold">Wicket</h2>
        <button type="button" data-close class="-mr-2 size-11 text-steel/50" aria-label="Close"><svg viewBox="0 0 20 20" class="mx-auto size-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="m5 5 10 10M15 5 5 15"/></svg></button></div>
        <p class="mt-1 text-sm text-steel/50">Wide or no ball? Set it on the pad first.</p>
        <fieldset class="mt-4"><legend class="label mb-2">How out</legend><div class="grid grid-cols-2 gap-2">
          ${kinds.map(([v, t]) => `<label class="row-btn"><input class="sr-only" type="radio" name="wicket_type" value="${v}">${t}</label>`).join("")}
        </div></fieldset>
        <fieldset class="when-either-end mt-5"><legend class="label mb-2">Who's out</legend><div class="grid grid-cols-2 gap-2">${who}</div></fieldset>
        <fieldset class="when-run-out mt-5"><legend class="label mb-2">Runs completed</legend><div class="flex gap-2">
          ${[0, 1, 2, 3].map((r) => `<label class="chip"><input type="radio" name="wicket_runs" value="${r}" ${r ? "" : "checked"}>${r}</label>`).join("")}</div>
          <legend class="label mt-4 mb-2">Broken at</legend><div class="flex gap-2">
          <label class="chip"><input type="radio" name="crease_end" value="striker">Striker's end</label>
          <label class="chip"><input type="radio" name="crease_end" value="non_striker">Bowler's end</label></div></fieldset>
        <fieldset class="when-fielder mt-5"><legend class="label mb-2">Fielder</legend><div class="grid grid-cols-2 gap-2">
          ${fielders.map(([p, n]) => `<label class="row-btn"><input class="sr-only" type="radio" name="fielder" value="${p}"><span class="truncate">${n}</span></label>`).join("")}</div>
          <label class="when-run-out mt-3"><span class="label mb-1 block">Assist (optional)</span>
          <select name="second_fielder" class="h-12 w-full rounded-xl bg-panel-2 px-3 text-steel"><option value="">No assist</option>
          ${fielders.map(([p, n]) => `<option value="${p}">${n}</option>`).join("")}</select></label></fieldset>
        <div class="sticky -bottom-5 -mx-5 mt-6 bg-panel/95 px-5 pt-3 pb-5 backdrop-blur">
          <p data-sheet-error role="alert" class="mb-3 text-sm font-medium text-leather" hidden></p>
          <button name="action" value="wicket" class="btn btn-danger">Out</button></div>
      </dialog>
    </form>`;
  }

  let current = null; // {inn, crease} behind the pad now on screen
  function render() {
    if (!local || !rec) return;
    const now = derive();
    const inn = now.inn;
    const step = E.nextStep(inn, rec.picks);
    const crease = step.crease || { striker: inn.striker, non_striker: inn.non_striker, bowler: inn.current_bowler, alone: inn.alone };
    current = { inn, crease };
    let body;
    if (step.kind === "innings_over") body = overHtml(inn, now);
    else if (step.kind === "pick") body = pickHtml(step, now);
    else body = padHtml(inn, crease, now);
    const m = rec.base;
    const teams = Object.values(m.teams).map(esc);
    root.innerHTML = `<header class="flex items-center gap-3 px-4 pt-3 pb-1">
        <a href="${esc(root.dataset.back)}" class="-ml-2 flex size-11 items-center justify-center rounded-full text-steel/60" aria-label="Back to matches">
        <svg viewBox="0 0 20 20" class="size-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12.5 4.5 7 10l5.5 5.5"/></svg></a>
        <p class="min-w-0 flex-1 truncate text-sm text-steel/60">${teams[0]} <span class="text-steel/50">v</span> ${teams[1]}</p>
      </header>
      ${syncBar()}
      <div class="flex flex-1 flex-col" aria-live="polite" data-local-panel>${scoreStrip(inn, crease)}${body}</div>`;
  }

  // --- Taps on the local panel -----------------------------------------------------------
  root.addEventListener("submit", (e) => {
    if (!local || e.target.id !== "localball") return;
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target, e.submitter || undefined));
    if (!current || !current.crease) return;
    const ev = E.eventFromTap(current.crease, tapFrom(data));
    const why = E.problem(current.inn, ev);
    if (why) {
      // In the wicket sheet, say it there and keep the sheet (and its choices) open.
      const sheetError = e.submitter && e.submitter.closest("dialog")?.querySelector("[data-sheet-error]");
      if (sheetError) {
        sheetError.textContent = why;
        sheetError.hidden = false;
      } else {
        toast(why);
      }
      return;
    }
    queueBall(ev);
  });

  root.addEventListener("click", (e) => {
    const el = e.target.closest("[data-local]");
    if (!local || !el) return;
    const what = el.dataset.local;
    if (what === "undo") undo();
    else if (what === "discard") discard();
    else if (what === "more") toast("Retire, penalty and bowler change need a signal.");
    else if (what === "pick") {
      rec.picks = Object.assign({}, rec.picks, { [el.dataset.role]: Number(el.dataset.player) });
      persist();
      render();
    }
  });

  // Keep the cached page and its assets for a reload with no signal.
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
    if (window.caches) {
      const urls = [location.pathname, ...[...document.querySelectorAll("script[src], link[rel=stylesheet], link[rel=manifest]")].map((el) => el.src || el.href)];
      caches.open("qlutch-pages").then((c) => c.addAll(urls)).catch(() => {});
    }
  }

  // Test hook (e2e): what is waiting, without reaching into IndexedDB.
  window.QlutchOffline = { waiting, isLocal: () => local, sync, flushed: () => writes };

  start();
})();
