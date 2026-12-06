// A small JavaScript copy of the scoring engine's rules for ONE innings, so the scorer can
// keep scoring without a signal. It starts from the server's snapshot
// (matches/offline.py: innings_snapshot) and applies deliveries the same way
// scoring/engine.py does. It is checked field by field against the Python engine in
// matches/tests/test_offline_parity.py. The server stays the authority: every ball is
// replayed there, strictly, when it syncs.
//
// Plain script (no build step): it sets window.QlutchEngine, or module.exports in Node.
(function (root) {
  "use strict";

  const STRIKER_ONLY = ["bowled", "caught", "lbw", "stumped", "hit_wicket", "hit_ball_twice"];
  const VALID_OFF_WIDE = ["stumped", "run_out", "hit_wicket", "obstructing_field"];
  const VALID_OFF_NO_BALL = ["run_out", "obstructing_field", "hit_ball_twice"];
  const RUNS_MAY_COUNT = ["run_out", "obstructing_field"];
  const BOWLER_CREDITED = ["bowled", "caught", "lbw", "stumped", "hit_wicket"];
  const FIELDER_REQUIRED = ["caught", "stumped"];

  const clone = (x) => JSON.parse(JSON.stringify(x));

  function batter(inn, p) {
    return inn.batters.find((b) => b.player === p);
  }
  function bowlerLine(inn, p) {
    let line = inn.bowlers.find((b) => b.player === p);
    if (!line) {
      line = { player: p, legal_balls: 0, runs: 0, wickets: 0, maidens: 0 };
      inn.bowlers.push(line);
    }
    return line;
  }

  // engine.available_batters
  function availableBatters(inn) {
    const atCrease = [inn.striker, inn.non_striker];
    const fresh = inn.batting_lineup.filter((p) => !batter(inn, p));
    let returning = [];
    if (inn.rules.retired_may_return) {
      returning = inn.batters
        .filter(
          (b) =>
            b.status === "retired" &&
            !atCrease.includes(b.player) &&
            (!b.retired_by_rule || fresh.length === 0),
        )
        .map((b) => b.player);
    }
    return fresh.concat(returning);
  }

  function underQuota(inn, p) {
    const quota = inn.super_over ? null : inn.rules.max_overs_per_bowler;
    if (quota === null || quota === undefined) return true;
    const line = inn.bowlers.find((b) => b.player === p);
    const bowled = line ? line.legal_balls : 0;
    const bpo = inn.rules.balls_per_over;
    return bowled + bpo <= quota * bpo;
  }

  // engine.eligible_bowlers
  function eligibleBowlers(inn) {
    const lineup = inn.bowling_lineup;
    const strict = lineup.filter((b) => !inn.barred_bowlers.includes(b) && underQuota(inn, b));
    if (strict.length) return strict;
    const notBarred = lineup.filter((b) => !inn.barred_bowlers.includes(b));
    return notBarred.length ? notBarred : lineup.slice();
  }

  function vacancies(inn) {
    const ends = [];
    if (inn.striker === null) ends.push("striker");
    if (inn.non_striker === null && !inn.alone) ends.push("non_striker");
    return ends;
  }

  // What has to be chosen before the next ball, given the scorer's picks so far.
  // picks: {striker, non_striker, bowler}. Mirrors matches/scorer.py resolve_crease.
  function nextStep(inn, picks) {
    picks = picks || {};
    if (inn.complete) return { kind: "innings_over" };
    const crease = { striker: inn.striker, non_striker: inn.non_striker, alone: inn.alone };
    const pool = availableBatters(inn);
    if (crease.striker === null && pool.includes(picks.striker) && picks.striker !== crease.non_striker) {
      crease.striker = picks.striker;
    }
    if (
      crease.non_striker === null && !inn.alone &&
      pool.includes(picks.non_striker) && picks.non_striker !== crease.striker
    ) {
      crease.non_striker = picks.non_striker;
    }
    const free = pool.filter((p) => p !== crease.striker && p !== crease.non_striker);
    const opening = inn.batters.length === 0;
    if (crease.striker === null) {
      return { kind: "pick", role: "striker", options: free,
               title: opening ? "Who's on strike?" : "New batter on strike", crease };
    }
    if (crease.non_striker === null && !inn.alone) {
      return { kind: "pick", role: "non_striker", options: free,
               title: opening ? "Who's at the other end?" : "New batter at the other end", crease };
    }
    if (inn.deliveries_this_over === 0) {
      const eligible = eligibleBowlers(inn);
      if (eligible.includes(picks.bowler)) {
        crease.bowler = picks.bowler;
      } else {
        const over = Math.floor(inn.legal_balls / inn.rules.balls_per_over) + 1;
        return { kind: "pick", role: "bowler", options: eligible, title: `Who bowls over ${over}?`, crease };
      }
    } else {
      crease.bowler = inn.current_bowler;
    }
    return { kind: "ready", crease };
  }

  // scoring/scorecard.py ball_mark, then matches/scorer.py delivery_cell.
  function cell(ev, rules, legal) {
    let base;
    if (ev.extra === "wide") base = `${rules.wide_runs + ev.extra_runs}wd`;
    else if (ev.extra === "no_ball") {
      if (ev.runs) base = `nb${ev.runs}`;
      else if (ev.extra_runs) base = `nb${ev.extra_runs}${ev.no_ball_extra === "bye" ? "b" : "lb"}`;
      else base = "nb";
    } else if (ev.extra === "bye") base = `${ev.extra_runs}b`;
    else if (ev.extra === "leg_bye") base = `${ev.extra_runs}lb`;
    else base = String(ev.runs);
    const mark = ev.wicket ? (base === "0" ? "W" : `${base}+W`) : base;
    const total = ev.extra === "wide" ? rules.wide_runs + ev.extra_runs
      : (ev.extra === "no_ball" ? rules.no_ball_runs : 0) + ev.runs + ev.extra_runs;
    let tone;
    if (ev.wicket) tone = "wicket";
    else if (ev.boundary) tone = "boundary";
    else if (!legal || ev.extra !== "none") tone = "extra";
    else if (total === 0) tone = "dot";
    else tone = "run";
    return { mark: mark === "0" ? "·" : mark, tone, legal };
  }

  // A friendly reason this delivery can't be recorded, or "" if it can. A subset of
  // engine._validate_delivery: the checks a tap on the pad can get wrong.
  function problem(inn, ev) {
    const w = ev.wicket;
    if (!w) return "";
    const label = w.kind.replace(/_/g, " ");
    if (ev.extra === "wide" && !VALID_OFF_WIDE.includes(w.kind)) return `A batter can't be out ${label} off a wide.`;
    if (ev.extra === "no_ball" && !VALID_OFF_NO_BALL.includes(w.kind)) return `A batter can't be out ${label} off a no-ball.`;
    if (ev.extra !== "no_ball" && inn.free_hit && !VALID_OFF_NO_BALL.includes(w.kind)) {
      return "Free hit: only run out, obstructing the field or hitting the ball twice.";
    }
    if (STRIKER_ONLY.includes(w.kind) && w.player_out !== ev.striker) return `Only the striker can be out ${label}.`;
    if (!RUNS_MAY_COUNT.includes(w.kind) && (ev.runs || ev.extra_runs || ev.boundary)) return `No runs can be scored when out ${label}.`;
    if (FIELDER_REQUIRED.includes(w.kind) && !(w.fielders || []).length) {
      return w.kind === "caught" ? "Choose who took the catch." : "Choose who made the stumping.";
    }
    return "";
  }

  function dismiss(inn, w, bowler) {
    const p = w.player_out;
    const line = batter(inn, p);
    const teamWicket = !["retired_hurt", "retired_not_out"].includes(w.kind);
    line.status = teamWicket ? "out" : "retired";
    if (BOWLER_CREDITED.includes(w.kind) && bowler !== null) bowlerLine(inn, bowler).wickets += 1;
    if (teamWicket) inn.wickets += 1;
    if (inn.striker === p) inn.striker = null;
    else if (inn.non_striker === p) inn.non_striker = null;
  }

  function applyRetireRule(inn) {
    const limit = inn.rules.retire_at_runs;
    if (limit === null || limit === undefined || (inn.target !== null && inn.runs >= inn.target)) return;
    for (const p of [inn.striker, inn.non_striker]) {
      if (p === null) continue;
      const line = batter(inn, p);
      if (line.runs >= limit && !line.returned && availableBatters(inn).length) {
        line.retired_by_rule = true;
        dismiss(inn, { kind: "retired_not_out", player_out: p }, null);
      }
    }
  }

  function resolveVacancies(inn) {
    if (inn.max_wickets !== null && inn.wickets >= inn.max_wickets) return true;
    const need = vacancies(inn).length;
    if (need === 0) return false;
    const available = availableBatters(inn);
    if (available.length >= need) return false;
    const survivors = [inn.striker, inn.non_striker].filter((p) => p !== null);
    if (inn.rules.last_batter_bats_alone && survivors.length + available.length === 1) {
      inn.striker = survivors.length ? survivors[0] : null;
      inn.non_striker = null;
      inn.alone = true;
      return false;
    }
    return true;
  }

  function placeBatters(inn, ev) {
    for (const p of [ev.striker, ev.non_striker]) {
      if (p === null || p === undefined) continue;
      const line = batter(inn, p);
      if (!line) {
        inn.batters.push({ player: p, status: "batting", runs: 0, balls: 0, returned: false, retired_by_rule: false });
      } else if (line.status !== "batting") {
        line.returned = line.status === "retired";
        line.status = "batting";
      }
    }
    inn.striker = ev.striker;
    inn.non_striker = ev.non_striker === undefined ? null : ev.non_striker;
    inn.alone = inn.non_striker === null;
  }

  // engine._deliver + _settle, for one delivery. Returns a new innings; never mutates.
  function deliver(innIn, evIn) {
    const inn = clone(innIn);
    const ev = Object.assign(
      { runs: 0, boundary: false, extra: "none", extra_runs: 0, no_ball_extra: "bye", wicket: null, non_striker: null },
      evIn,
    );
    const rules = inn.rules;
    placeBatters(inn, ev);

    if (inn.deliveries_this_over === 0) {
      inn.over_bowlers = [ev.bowler];
      const index = inn.over ? inn.over.index + 1 : 0;
      inn.over = { index, bowlers: [ev.bowler], bowler_runs: 0, cells: [] };
    } else if (!inn.over_bowlers.includes(ev.bowler)) {
      inn.over_bowlers.push(ev.bowler);
      inn.over.bowlers.push(ev.bowler);
    }
    inn.current_bowler = ev.bowler;
    const bowler = bowlerLine(inn, ev.bowler);

    const wasFreeHit = inn.free_hit;
    const isWide = ev.extra === "wide";
    const isNb = ev.extra === "no_ball";
    const legal = !((isWide && rules.wide_rebowl) || (isNb && rules.no_ball_rebowl));
    const batRuns = isWide ? 0 : ev.runs;
    const wides = isWide ? rules.wide_runs + ev.extra_runs : 0;
    const noBalls = isNb ? rules.no_ball_runs : 0;
    const byeKind = isNb ? ev.no_ball_extra : ev.extra;
    const byes = byeKind === "bye" || byeKind === "leg_bye" ? ev.extra_runs : 0;
    const total = batRuns + wides + noBalls + byes;
    const charged = batRuns + wides + noBalls;

    inn.runs += total;
    const striker = batter(inn, ev.striker);
    striker.runs += batRuns;
    if (!isWide) striker.balls += 1;

    bowler.runs += charged;
    if (legal) {
      bowler.legal_balls += 1;
      inn.legal_balls += 1;
      inn.balls_this_over += 1;
    }
    inn.deliveries_this_over += 1;
    inn.over.bowler_runs += charged;

    const crossings = ev.boundary ? 0 : batRuns + ev.extra_runs;
    if (crossings % 2 && !inn.alone) [inn.striker, inn.non_striker] = [inn.non_striker, inn.striker];

    if (ev.wicket) {
      const w = ev.wicket;
      if (w.end) {
        const p = w.player_out;
        if ((w.end === "striker" && inn.non_striker === p) || (w.end === "non_striker" && inn.striker === p)) {
          [inn.striker, inn.non_striker] = [inn.non_striker, inn.striker];
        }
      }
      dismiss(inn, w, ev.bowler);
    }

    inn.free_hit = rules.free_hit && (isNb || (wasFreeHit && isWide));
    applyRetireRule(inn);
    const allOut = resolveVacancies(inn);
    inn.over.cells.push(cell(ev, rules, legal));

    if (legal && inn.balls_this_over === rules.balls_per_over) {
      if (inn.over.bowlers.length === 1 && inn.over.bowler_runs === 0) {
        bowlerLine(inn, inn.over.bowlers[0]).maidens += 1;
      }
      inn.barred_bowlers = rules.allow_consecutive_overs ? [] : inn.over_bowlers.slice().sort((a, b) => a - b);
      inn.balls_this_over = 0;
      inn.deliveries_this_over = 0;
      inn.over_bowlers = [];
      inn.current_bowler = null;
      if (!inn.alone) [inn.striker, inn.non_striker] = [inn.non_striker, inn.striker];
    }

    // engine._settle (the innings closes; opening the next one needs the server).
    if (inn.target !== null && inn.runs >= inn.target) close(inn, "target_reached");
    else if (allOut) close(inn, "all_out");
    else if (inn.legal_balls >= inn.max_legal_balls) close(inn, "overs_complete");
    return inn;
  }

  function close(inn, reason) {
    inn.complete = true;
    inn.end_reason = reason;
    inn.free_hit = false;
  }

  // Build a delivery from the pad, the way BallForm.to_event does on the server.
  // tap: {runs, boundary, delivery: legal|wide|no_ball, runs_as: bat|bye|leg_bye,
  //       wicket: {kind, out_end, runs, crease_end, fielder, second_fielder}}
  function eventFromTap(crease, tap) {
    let runs = tap.runs || 0;
    let boundary = !!tap.boundary;
    let wicket = null;
    if (tap.wicket && tap.wicket.kind) {
      const t = tap.wicket;
      const outEnd = t.out_end || "striker";
      const player = STRIKER_ONLY.includes(t.kind) || outEnd === "striker" ? crease.striker : crease.non_striker;
      const fielders = [t.fielder, t.second_fielder].filter((f) => f);
      wicket = { kind: t.kind, player_out: player, fielders, end: null };
      if (t.kind === "run_out") wicket.end = t.crease_end || outEnd;
      runs = RUNS_MAY_COUNT.includes(t.kind) ? t.runs || 0 : 0;
      boundary = false;
    }
    const ev = {
      kind: "delivery",
      striker: crease.striker,
      non_striker: crease.alone ? null : crease.non_striker,
      bowler: crease.bowler,
      runs: 0, boundary, extra: "none", extra_runs: 0, no_ball_extra: "bye", wicket,
    };
    const delivery = tap.delivery || "legal";
    const runsAs = tap.runs_as || "bat";
    if (delivery === "wide") Object.assign(ev, { extra: "wide", extra_runs: runs });
    else if (delivery === "no_ball") {
      ev.extra = "no_ball";
      if (runsAs === "bat") ev.runs = runs;
      else Object.assign(ev, { extra_runs: runs, no_ball_extra: runsAs });
    } else if (runsAs === "bat") ev.runs = runs;
    else Object.assign(ev, { extra: runsAs, extra_runs: runs });
    return ev;
  }

  const api = { deliver, nextStep, availableBatters, eligibleBowlers, eventFromTap, problem, cell };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.QlutchEngine = api;
})(typeof window !== "undefined" ? window : globalThis);
