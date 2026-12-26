/** Football: a clock, goals, cards and a shoot-out. */
import { useEffect, useState } from "react";
import { ScrollView, StyleSheet, View } from "react-native";

import type { Side } from "@/engine/base";
import {
  minutesBefore,
  periodLength,
  type FootballRules,
  type FootballState,
} from "@/engine/football";
import { resultText } from "@/engine/words";
import { sportRules, sportState } from "@/lib/derive";
import { thump } from "@/lib/haptics";
import type { StoredMatch } from "@/lib/matches";
import { Button } from "@/ui/Button";
import { Chips, Field } from "@/ui/controls";
import { Sheet } from "@/ui/Sheet";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

import { Bar } from "./Bar";
import { Done } from "./Done";
import { useScorer } from "./useScorer";

type Props = { match: StoredMatch; onShare: () => void; onClose: () => void };
type Open = { kind: "goal" | "card"; side: Side; at: number } | { kind: "more" } | null;

const SIDES = ["a", "b"] as const;
const ORDINAL = ["First", "Second", "Third", "Fourth"];

function periodName(rules: FootballRules, period: number): string {
  if (period > rules.periods) {
    return period === rules.periods + 1 ? "Extra time, first half" : "Extra time, second half";
  }
  if (rules.periods === 1) return "Match";
  return `${ORDINAL[period - 1]} ${rules.periods === 2 ? "half" : "quarter"}`;
}

export function FootballScorer({ match, onShare, onClose }: Props) {
  const { add, undo, problem, canUndo } = useScorer(match);
  const [open, setOpen] = useState<Open>(null);
  const rules = sportRules(match, "football");
  const state = sportState(match) as FootballState;
  const { names } = match;
  const playing = state.phase === "playing";
  const close = () => setOpen(null);
  const done = state.phase === "done";
  const events = [...state.goals, ...state.cards].sort(
    (a, b) => a.period - b.period || clockOrder(a.minute) - clockOrder(b.minute),
  );

  return (
    <View style={styles.fill}>
      <ScrollView contentContainerStyle={styles.page}>
        {done ? (
          <Done
            result={resultText("football", state, names)}
            detail={`${names.a} ${state.score.a}–${state.score.b} ${names.b}`}
            onShare={onShare}
            onClose={onClose}
          />
        ) : (
          <>
            <Clock rules={rules} state={state} />
            <View style={styles.sides}>
              {SIDES.map((side) => (
                <View key={side} style={styles.side}>
                  <Text kind="title" numberOfLines={2} style={styles.name}>
                    {names[side]}
                  </Text>
                  <Text kind="score" style={styles.goals}>
                    {state.score[side]}
                  </Text>
                  {playing && (
                    <Button
                      label="Goal"
                      onPress={() => setOpen({ kind: "goal", side, at: Date.now() })}
                      style={styles.goal}
                    />
                  )}
                </View>
              ))}
            </View>
            {state.phase === "shootout" && (
              <Shootout
                match={match}
                state={state}
                onKick={(side, scored) => {
                  add({ kind: "kick", side, scored, at: Date.now() });
                }}
              />
            )}
          </>
        )}
        {events.length > 0 && (
          <View style={styles.log}>
            {events.map((e, i) => (
              <View key={i} style={styles.entry}>
                <Text kind="strong" style={styles.minute}>
                  {e.minute}’
                </Text>
                {"card" in e ? (
                  <View
                    accessible
                    accessibilityLabel={`${e.card} card`}
                    style={[styles.card, { backgroundColor: e.card === "red" ? color.leather : CARD }]}
                  />
                ) : (
                  <Text kind="strong">Goal</Text>
                )}
                <Text style={{ flex: 1 }}>
                  {e.name ? `${e.name}, ` : ""}
                  {names[e.side]}
                  {"own" in e && e.own ? " (own goal)" : ""}
                  {"penalty" in e && e.penalty ? " (penalty)" : ""}
                </Text>
              </View>
            ))}
          </View>
        )}
      </ScrollView>

      {(state.phase === "ready" || state.phase === "break") && (
        <Button
          label={state.period === 0 ? "Kick off" : `Start ${lower(periodName(rules, state.period + 1))}`}
          onPress={() => add({ kind: "start", at: Date.now() })}
          style={styles.main}
        />
      )}
      {playing && (
        <Button
          kind="secondary"
          label={`End ${lower(periodName(rules, state.period))}`}
          onPress={() => add({ kind: "end", at: Date.now() })}
          style={styles.main}
        />
      )}
      <Bar problem={problem} canUndo={canUndo} onUndo={undo}>
        {playing && (
          <Button
            kind="secondary"
            label="Card"
            onPress={() => setOpen({ kind: "card", side: "a", at: Date.now() })}
            style={styles.each}
          />
        )}
        {!done && (
          <Button kind="secondary" label="More" onPress={() => setOpen({ kind: "more" })} style={styles.each} />
        )}
      </Bar>

      {open && open.kind !== "more" && (
        <Detail
          match={match}
          open={open}
          onClose={close}
          onSave={(event) => {
            if (add(event) && event.kind === "goal") thump();
            close();
          }}
        />
      )}
      {open?.kind === "more" && (
        <Sheet title="End the match early" onClose={close}>
          {SIDES.map((side) => (
            <Button
              key={side}
              kind="secondary"
              label={`${names[side]} ${state.phase === "ready" ? "didn’t turn up" : "can’t carry on"}`}
              onPress={() => {
                const kind = state.phase === "ready" ? "walkover" : "retire";
                add({ kind, side, at: Date.now() });
                close();
              }}
            />
          ))}
          <Button
            kind="danger"
            label="Call the match off"
            onPress={() => {
              add({ kind: "abandon", at: Date.now() });
              close();
            }}
          />
        </Sheet>
      )}
    </View>
  );
}

const lower = (s: string) => s[0].toLowerCase() + s.slice(1);
/** "45+2" -> 47, to put goals and cards in order. */
const clockOrder = (minute: string) =>
  minute.split("+").reduce((sum, n) => sum + Number(n), 0);

function Clock({ rules, state }: { rules: FootballRules; state: FootballState }) {
  const [now, setNow] = useState(() => Date.now());
  const running = state.started_at !== null;
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [running]);

  if (state.phase === "ready") return <Text kind="label">Not started</Text>;
  if (state.phase === "shootout") return <Text kind="label">Penalty shoot-out</Text>;
  if (state.started_at === null) {
    return <Text kind="label">{periodName(rules, state.period)} over</Text>;
  }
  const seconds = Math.max(0, Math.floor((now - state.started_at) / 1000));
  const full = periodLength(rules, state.period) * 60;
  const over = seconds >= full;
  const forgotten = seconds > full + 1800; // nobody ended the period: stop counting
  const total = minutesBefore(rules, state.period) * 60 + (forgotten ? full : seconds);
  const two = (n: number) => String(n).padStart(2, "0");
  return (
    <View style={styles.clock}>
      <Text kind="label">{periodName(rules, state.period)}</Text>
      <Text kind="display" style={over && { color: color.papaya }}>
        {two(Math.floor(total / 60))}:{two(total % 60)}
        {forgotten && "+"}
      </Text>
      {over && <Text kind="label">Added time</Text>}
    </View>
  );
}

type KickProps = {
  match: StoredMatch;
  state: FootballState;
  onKick: (side: Side, scored: boolean) => void;
};

function Shootout({ match, state, onKick }: KickProps) {
  const [first, setFirst] = useState<Side | null>(null);
  const next = state.next_kick ?? first;
  return (
    <View style={styles.shootout}>
      {SIDES.map((side) => (
        <View key={side} style={styles.kicks}>
          <Text style={{ flexGrow: 1 }} numberOfLines={1}>
            {match.names[side]}
          </Text>
          {state.kicks[side].map((hit, i) => (
            <Text key={i} kind="strong" style={{ color: hit ? color.steel : color.leather }}>
              {hit ? "●" : "✕"}
            </Text>
          ))}
        </View>
      ))}
      {next === null ? (
        <>
          <Text kind="label">Who kicks first?</Text>
          {SIDES.map((side) => (
            <Button key={side} kind="secondary" label={match.names[side]} onPress={() => setFirst(side)} />
          ))}
        </>
      ) : (
        <>
          <Text kind="label">{match.names[next]} to kick</Text>
          <View style={styles.row}>
            <Button label="Scored" onPress={() => onKick(next, true)} style={styles.each} />
            <Button kind="secondary" label="Missed" onPress={() => onKick(next, false)} style={styles.each} />
          </View>
        </>
      )}
    </View>
  );
}

type DetailProps = {
  match: StoredMatch;
  open: { kind: "goal" | "card"; side: Side; at: number };
  onClose: () => void;
  onSave: (event: Parameters<ReturnType<typeof useScorer>["add"]>[0]) => void;
};

/** Who scored, or who was booked. The time is when the button was first tapped. */
function Detail({ match, open, onClose, onSave }: DetailProps) {
  const { kind, at } = open;
  const [side, setSide] = useState(open.side);
  const [how, setHow] = useState<"open" | "penalty" | "own">("open");
  const [card, setCard] = useState<"yellow" | "red">("yellow");
  const [name, setName] = useState("");
  const [player, setPlayer] = useState<number | null>(null);
  // An own goal is scored by someone on the other side.
  const pool = match.pool[kind === "goal" && how === "own" ? (side === "a" ? "b" : "a") : side];

  const save = () => {
    const who = { side, name: name.trim(), player, at };
    if (kind === "card") onSave({ kind, card, ...who });
    else onSave({ kind, own: how === "own", penalty: how === "penalty", ...who });
  };

  return (
    <Sheet title={kind === "goal" ? `Goal for ${match.names[side]}` : "Card"} onClose={onClose}>
      <Button label={kind === "goal" ? "Save goal" : `Save ${card} card`} onPress={save} />
      {kind === "goal" ? (
        <Chips
          label="How"
          value={how}
          onChange={setHow}
          options={[
            { value: "open", label: "Goal" },
            { value: "penalty", label: "Penalty" },
            { value: "own", label: "Own goal" },
          ]}
        />
      ) : (
        <>
          <Chips
            label="Card"
            value={card}
            onChange={setCard}
            options={[
              { value: "yellow", label: "Yellow" },
              { value: "red", label: "Red" },
            ]}
          />
          <Chips
            label="Team"
            value={side}
            onChange={(s) => {
              setSide(s);
              setPlayer(null);
            }}
            options={SIDES.map((s) => ({ value: s, label: match.names[s] }))}
          />
        </>
      )}
      {pool.length > 0 && (
        <Chips
          label="Player, if you know"
          value={player}
          onChange={(id) => {
            setPlayer(id);
            setName(pool.find((p) => p.id === id)?.name ?? "");
          }}
          options={pool.map((p) => ({ value: p.id, label: p.name }))}
        />
      )}
      {pool.length === 0 && (
        <Field
          label="Player, if you know"
          value={name}
          onChangeText={setName}
          maxLength={40}
          returnKeyType="done"
          onSubmitEditing={save}
        />
      )}
    </Sheet>
  );
}

/** The one place a yellow is used: it's the card itself. */
const CARD = "#f5c518";

const styles = StyleSheet.create({
  fill: { flex: 1 },
  each: { flex: 1 },
  row: { flexDirection: "row", gap: 8 },
  page: { padding: 12, gap: 12 },
  clock: { flexDirection: "row", alignItems: "baseline", gap: 12, minHeight: 44 },
  sides: { flexDirection: "row", gap: 4 },
  side: {
    flex: 1,
    padding: 14,
    gap: 8,
    borderRadius: radius.machined,
    backgroundColor: color.panel,
  },
  name: { minHeight: 52 },
  goals: { fontSize: 110, lineHeight: 118, textAlign: "center" },
  goal: { minHeight: 72 },
  main: { marginHorizontal: 12, marginBottom: 8 },
  log: { gap: 2, borderRadius: radius.machined, overflow: "hidden" },
  entry: {
    minHeight: 48,
    paddingHorizontal: 14,
    paddingVertical: 10,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    backgroundColor: color.panel,
  },
  minute: { minWidth: 44, color: color.steel70 },
  card: { width: 12, height: 17, borderRadius: 2 },
  shootout: { gap: 8, padding: 14, borderRadius: radius.machined, backgroundColor: color.panel },
  kicks: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 8, minHeight: 32 },
});
