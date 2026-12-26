/** Badminton, pickleball and volleyball: tap the side that won the rally. */
import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";

import { other, type Side } from "@/engine/base";
import { target, type RallyRules, type RallySport, type RallyState } from "@/engine/rally";
import { resultText, scoreText } from "@/engine/words";
import { now } from "@/lib/clock";
import { sportRules, sportState } from "@/lib/derive";
import { thump } from "@/lib/haptics";
import { getMatch, patch, type StoredMatch } from "@/lib/matches";
import { Button } from "@/ui/Button";
import { Sheet } from "@/ui/Sheet";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

import { Bar } from "./Bar";
import { Done } from "./Done";
import { useScorer } from "./useScorer";

type Props = { match: StoredMatch; onShare: () => void; onClose: () => void };

export function RallyScorer({ match, onShare, onClose }: Props) {
  const { add, undo, problem, canUndo } = useScorer(match);
  const [more, setMore] = useState(false);
  const sport = match.sport as RallySport;
  const state = sportState(match) as RallyState;
  const rules = sportRules(match, sport) as RallyRules;
  const { names } = match;
  const game = state.games[state.games.length - 1];
  const left: Side = match.flipped ? "b" : "a";
  const changeEnds = state.phase === "playing" && state.ends > match.ends_seen;

  const finished = state.games.filter((g) => g.winner).length;
  const before = useRef(finished);
  useEffect(() => {
    if (finished > before.current) thump();
    before.current = finished;
  }, [finished]);

  const event = (kind: "serve" | "rally" | "retire" | "walkover", side: Side) =>
    add({ kind, side, at: now() });
  const tap = (side: Side) => event(state.phase === "ready" ? "serve" : "rally", side);
  const swap = () => patch(match.id, { flipped: !match.flipped });
  const carryOn = (swapped: boolean) =>
    patch(match.id, { ends_seen: state.ends, flipped: match.flipped !== swapped });
  const goBack = () => {
    undo();
    // Undoing past a change of ends puts the sides back, and asks again next time.
    const after = getMatch(match.id)!;
    const { ends } = sportState(after) as RallyState;
    if (ends < after.ends_seen) patch(match.id, { ends_seen: ends, flipped: !after.flipped });
  };

  if (state.phase === "done") {
    return (
      <View style={styles.fill}>
        <View style={styles.fill}>
          <Done
            result={resultText(sport, state, names)}
            detail={state.games.length > 1 ? scoreText(sport, state) : undefined}
            onShare={onShare}
            onClose={onClose}
          />
        </View>
        <Bar problem={problem} canUndo={canUndo} onUndo={goBack} />
      </View>
    );
  }

  const word = match.sport === "volleyball" ? "Set" : "Game";
  const last = state.games[state.games.length - 2];
  const serving = (side: Side) => {
    if (state.server !== side) return "";
    const number = state.server_no ? ` · server ${state.server_no}` : "";
    return `Serving${number}${state.serve_from ? ` · ${state.serve_from} court` : ""}`;
  };
  const flag = (side: Side) =>
    state.match_point.includes(side)
      ? "Match point"
      : state.game_point.includes(side)
        ? `${word} point`
        : "";

  return (
    <View style={styles.fill}>
      <View style={styles.games}>
        <Text kind="label">
          {state.phase === "ready"
            ? "Tap the side that serves first"
            : rules.best_of === 1
              ? `${word} to ${rules.points}`
              : `${word} ${state.games.length} of ${rules.best_of}, to ${target(rules, state)}`}
        </Text>
        <Text kind="label" style={{ color: color.steel }}>
          {state.games
            .filter((g) => g.winner)
            .map((g) => `${g[left]}–${g[other(left)]}`)
            .join("   ")}
        </Text>
      </View>

      {changeEnds ? (
        <View style={[styles.fill, styles.pause]}>
          {state.fresh && last?.winner && (
            <Text kind="display">
              {names[last.winner]} take {word.toLowerCase()} {finished} {last[last.winner]}–{last[other(last.winner)]}
            </Text>
          )}
          {!state.fresh && (
            <Text kind="display">
              {game[left]}–{game[other(left)]}
            </Text>
          )}
          <Text kind="title">Change ends</Text>
          <Button
            label={state.fresh ? `Swap sides, start ${word.toLowerCase()} ${state.games.length}` : "Swap sides"}
            onPress={() => carryOn(true)}
          />
          <Button label="Carry on without swapping" kind="secondary" onPress={() => carryOn(false)} />
        </View>
      ) : (
        <View style={[styles.fill, styles.court]}>
          {[left, other(left)].map((side) => (
            <Pressable
              key={side}
              accessibilityRole="button"
              accessibilityLabel={
                state.phase === "ready"
                  ? `${names[side]} serve first`
                  : `Rally to ${names[side]}. ${game[side]} points. ${serving(side)} ${flag(side)}`
              }
              onPress={() => tap(side)}
              style={({ pressed }) => [
                styles.half,
                state.server === side && styles.serving,
                pressed && styles.pressed,
              ]}
            >
              <Text kind="title" numberOfLines={3} style={styles.name}>
                {names[side]}
              </Text>
              <Text kind="score" style={[styles.points, game[side] > 9 && styles.twoDigits]}>
                {game[side]}
              </Text>
              <View style={styles.foot}>
                <Text kind="strong" style={styles.serve}>
                  {serving(side)}
                </Text>
                <Text kind="label" style={{ color: color.papaya }}>
                  {flag(side)}
                </Text>
              </View>
            </Pressable>
          ))}
        </View>
      )}

      <Bar problem={problem} canUndo={canUndo} onUndo={goBack}>
        {!changeEnds && (
          <Button kind="secondary" label="Swap" onPress={swap} style={styles.each} />
        )}
        <Button kind="secondary" label="More" onPress={() => setMore(true)} style={styles.each} />
      </Bar>

      {more && (
        <Sheet title="More" onClose={() => setMore(false)}>
          <More
            match={match}
            state={state}
            onPick={(kind, side) => {
              event(kind, side);
              setMore(false);
            }}
            onAbandon={() => {
              add({ kind: "abandon", at: now() });
              setMore(false);
            }}
          />
        </Sheet>
      )}
    </View>
  );
}

type MoreProps = {
  match: StoredMatch;
  state: RallyState;
  onPick: (kind: "serve" | "retire" | "walkover", side: Side) => void;
  onAbandon: () => void;
};

function More({ match, state, onPick, onAbandon }: MoreProps) {
  const { names } = match;
  const ready = state.phase === "ready";
  const each = (label: (name: string) => string, kind: "serve" | "retire" | "walkover") =>
    (["a", "b"] as const).map((side) => (
      <Button
        key={kind + side}
        kind="secondary"
        label={label(names[side])}
        onPress={() => onPick(kind, side)}
      />
    ));
  return (
    <>
      {state.fresh && !ready && (
        <View style={styles.set}>
          <Text kind="label">Who serves first in this {match.sport === "volleyball" ? "set" : "game"}</Text>
          {each((n) => `${n} serve first`, "serve")}
        </View>
      )}
      <View style={styles.set}>
        <Text kind="label">End the match early</Text>
        {ready
          ? each((n) => `${n} didn’t turn up`, "walkover")
          : each((n) => `${n} can’t carry on`, "retire")}
        <Button kind="danger" label="Call the match off" onPress={onAbandon} />
      </View>
    </>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  each: { flex: 1 },
  set: { gap: 8 },
  games: {
    minHeight: 40,
    paddingHorizontal: 16,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12,
  },
  court: { flexDirection: "row", gap: 4, paddingHorizontal: 12, paddingBottom: 12 },
  half: {
    flex: 1,
    padding: 14,
    justifyContent: "space-between",
    borderRadius: radius.machined,
    borderTopWidth: 4,
    borderTopColor: "transparent",
    backgroundColor: color.panel,
  },
  serving: { borderTopColor: color.papaya, backgroundColor: color.panel2 },
  pressed: { backgroundColor: color.panel3 },
  name: { minHeight: 52 },
  points: { fontSize: 150, lineHeight: 160, textAlign: "center" },
  twoDigits: { fontSize: 116 },
  foot: { minHeight: 64, justifyContent: "flex-end" },
  serve: { color: color.steel },
  pause: { justifyContent: "center", padding: 20, gap: 12 },
});
