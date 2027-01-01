/** Cricket: one tap a ball. Who's in and who's bowling are asked when they change. */
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";

import { other, type Side } from "@/engine/base";
import {
  availableBatters,
  current,
  DOT,
  eligibleBowlers,
  oversText,
  type BallEvent,
  type BatterLine,
  type Innings,
  type Player,
  type Setup,
  type Tone,
  type WicketKind,
} from "@/engine/cricket";
import { cricketView } from "@/lib/derive";
import { thump } from "@/lib/haptics";
import { setClose, type StoredMatch } from "@/lib/matches";
import { Button } from "@/ui/Button";
import { Sheet } from "@/ui/Sheet";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

import { Bar } from "./Bar";
import { Done } from "./Done";
import { useScorer } from "./useScorer";
import { WicketSheet } from "./WicketSheet";

type Props = { match: StoredMatch; onShare: () => void; onClose: () => void };

/** Chosen for the next ball, before it's bowled. */
type Picks = {
  striker?: Player;
  non_striker?: Player;
  bowler?: Player;
  /** The batters are at the other ends from where the score says. */
  swapped?: boolean;
};
type Open = "wide" | "no_ball" | "bye" | "leg_bye" | "wicket" | "more" | "bowler" | "retire" | null;
type Crease = { striker: Player; non_striker: Player | null; bowler: Player };

export const playerName = (match: StoredMatch, ref: Player | null): string =>
  ref ? (match.players[ref[0] as Side][Number(ref.slice(1)) - 1] ?? ref) : "";

export function CricketScorer({ match, onShare, onClose }: Props) {
  const { add, undo, problem, canUndo } = useScorer(match);
  const [picks, setPicks] = useState<Picks>({});
  const [open, setOpen] = useState<Open>(null);
  const { setup, state, result } = cricketView(match);
  const inn = current(state);
  const name = (ref: Player | null) => playerName(match, ref);
  const close = () => setOpen(null);

  const send = (event: BallEvent) => {
    close();
    if (add(event)) {
      setPicks({});
      if (event.wicket) thump();
    }
  };
  const goBack = () => {
    setPicks({});
    undo();
  };
  const bar = (
    <Bar problem={problem} canUndo={canUndo} onUndo={goBack}>
      {!state.finished && !match.close && (
        <Button kind="secondary" label="More" onPress={() => setOpen("more")} style={styles.each} />
      )}
    </Bar>
  );

  if (match.close || (state.finished && result.kind !== "awaiting_bowl_out")) {
    return (
      <View style={styles.fill}>
        <ScrollView>
          <Done
            result={result.text}
            detail={state.innings
              .filter((i) => i.batters.length > 0)
              .map((i) => `${match.names[i.batting]} ${i.runs}/${i.wickets} (${overs(setup, i)})`)
              .join("\n")}
            onShare={onShare}
            onClose={onClose}
          />
        </ScrollView>
        {bar}
      </View>
    );
  }
  if (state.finished) {
    return (
      <View style={styles.fill}>
        <View style={[styles.fill, styles.ask]}>
          <Text kind="display">Match tied</Text>
          {match.quick ? (
            <>
              <Text>Who won the bowl-out?</Text>
              {(["a", "b"] as const).map((side) => (
                <Button
                  key={side}
                  kind="secondary"
                  label={match.names[side]}
                  onPress={() => setClose(match.id, { kind: "bowl_out", side })}
                />
              ))}
            </>
          ) : (
            <Text>The organiser records who won the bowl-out, on the website.</Text>
          )}
        </View>
        {bar}
      </View>
    );
  }

  const crease = whoIsWhere(inn, picks);
  const missing = nextPick(setup, inn, crease);
  const ready = missing === null ? (crease as Crease) : null;
  const ball = (change: Partial<BallEvent>) => {
    if (!ready) return;
    const replaced = inn.deliveries_this_over > 0 && ready.bowler !== inn.current_bowler;
    send({ ...DOT, ...ready, bowler_replaced: replaced, ...change });
  };

  return (
    <View style={styles.fill}>
      <ScrollView contentContainerStyle={styles.top}>
        <ScoreLine match={match} setup={setup} inn={inn} />
        <View style={styles.people}>
          {[crease.striker, crease.non_striker].map((p, i) =>
            p ? (
              <Batter
                key={p}
                name={name(p)}
                line={inn.batters.find((b) => b.player === p)}
                onStrike={i === 0}
              />
            ) : null,
          )}
          {crease.bowler && (
            <View style={[styles.person, styles.bowler]}>
              <Text style={styles.personName} numberOfLines={1}>
                {name(crease.bowler)}
              </Text>
              <Text kind="strong">{figures(setup, inn, crease.bowler)}</Text>
            </View>
          )}
        </View>
        <Over inn={inn} />
      </ScrollView>

      {missing ? (
        <Picker
          key={`${missing.what}-${inn.number}`}
          title={missing.title}
          options={missing.options.map((ref) => ({ ref, name: name(ref), note: missing.note(ref) }))}
          onPick={(ref) => setPicks({ ...picks, [missing.what]: ref })}
        />
      ) : (
        <View style={styles.pad}>
          {inn.free_hit && (
            <Text kind="strong" style={styles.freeHit}>
              Free hit
            </Text>
          )}
          <View style={styles.keys}>
            {[0, 1, 2, 3, 4, 6].map((n) => (
              <Key
                key={n}
                label={n === 0 ? "•" : String(n)}
                spoken={n === 0 ? "Dot ball" : n > 3 ? `${n}, boundary` : `${n} run${n === 1 ? "" : "s"}`}
                big
                accent={n > 3}
                onPress={() => ball({ runs: n, boundary: n > 3 })}
              />
            ))}
          </View>
          <View style={styles.keys}>
            <Key label="Wide" onPress={() => setOpen("wide")} />
            <Key label="No-ball" onPress={() => setOpen("no_ball")} />
            <Key label="Bye" onPress={() => setOpen("bye")} />
            <Key label="Leg bye" onPress={() => setOpen("leg_bye")} />
          </View>
          <Pressable
            accessibilityRole="button"
            onPress={() => setOpen("wicket")}
            style={({ pressed }) => [styles.wicket, pressed && { opacity: 0.8 }]}
          >
            <Text kind="title" style={{ color: color.carbon }}>
              Wicket
            </Text>
          </Pressable>
        </View>
      )}
      {bar}

      {open === "wide" && (
        <Sheet title="Wide" onClose={close}>
          <Runs
            label="Runs they ran as well"
            options={[0, 1, 2, 3, 4]}
            text={(n) => (n === 0 ? "None" : n === 4 ? "4, to the rope" : String(n))}
            onPick={(n) => ball({ extra: "wide", extra_runs: n, boundary: n === 4 })}
          />
        </Sheet>
      )}
      {open === "no_ball" && (
        <Sheet title="No-ball" onClose={close}>
          <Runs
            label="Off the bat"
            options={[0, 1, 2, 3, 4, 6]}
            text={(n) => (n === 0 ? "None" : String(n))}
            onPick={(n) => ball({ extra: "no_ball", runs: n, boundary: n > 3 })}
          />
          <Runs
            label="Or byes"
            options={[1, 2, 3, 4]}
            onPick={(n) => ball({ extra: "no_ball", extra_runs: n, boundary: n === 4 })}
          />
          <Runs
            label="Or leg byes"
            options={[1, 2, 3, 4]}
            onPick={(n) =>
              ball({ extra: "no_ball", extra_runs: n, no_ball_extra: "leg_bye", boundary: n === 4 })
            }
          />
        </Sheet>
      )}
      {(open === "bye" || open === "leg_bye") && (
        <Sheet title={open === "bye" ? "Byes" : "Leg byes"} onClose={close}>
          <Runs
            label="Runs"
            options={[1, 2, 3, 4]}
            text={(n) => (n === 4 ? "4, to the rope" : String(n))}
            onPick={(n) => ball({ extra: open, extra_runs: n, boundary: n === 4 })}
          />
        </Sheet>
      )}
      {open === "wicket" && ready && (
        <WicketSheet
          crease={ready}
          freeHit={inn.free_hit}
          fielders={fielders(match, inn)}
          name={name}
          onClose={close}
          onSave={ball}
        />
      )}
      {open === "bowler" && (
        <Sheet title="New bowler for this over" onClose={close}>
          {fielders(match, inn)
            .filter((p) => p !== inn.current_bowler && !inn.barred_bowlers.includes(p))
            .map((p) => (
              <Button
                key={p}
                kind="secondary"
                label={name(p)}
                onPress={() => {
                  setPicks({ ...picks, bowler: p });
                  close();
                }}
              />
            ))}
        </Sheet>
      )}
      {open === "retire" && (
        <RetireSheet
          batters={[inn.striker, inn.non_striker].filter((p) => p !== null)}
          name={name}
          onClose={close}
          onPick={(player_out, kind) =>
            send({ ...DOT, kind: "retirement", wicket: { kind, player_out, fielders: [] } })
          }
        />
      )}
      {open === "more" && (
        <Sheet title="More" onClose={close}>
          {ready && (
            <Runs
              label="Runs all run, or with overthrows"
              options={[4, 5, 6, 7]}
              onPick={(n) => ball({ runs: n })}
            />
          )}
          <View style={styles.set}>
            <Text kind="label">Players</Text>
            {ready?.non_striker && (
              <Button
                kind="secondary"
                label={`${name(ready.non_striker)} is on strike`}
                onPress={() => {
                  setPicks({ ...picks, swapped: !picks.swapped });
                  close();
                }}
              />
            )}
            {(inn.striker || inn.non_striker) && (
              <Button kind="secondary" label="A batter retires" onPress={() => setOpen("retire")} />
            )}
            {inn.deliveries_this_over > 0 && (
              <Button
                kind="secondary"
                label="Someone else finishes the over"
                onPress={() => setOpen("bowler")}
              />
            )}
          </View>
          <View style={styles.set}>
            <Text kind="label">5 penalty runs</Text>
            {(["batting", "fielding"] as const).map((to) => (
              <Button
                key={to}
                kind="secondary"
                label={`To ${match.names[to === "batting" ? inn.batting : other(inn.batting)]}`}
                onPress={() => send({ ...DOT, kind: "penalty", penalty_runs: 5, penalty_to: to })}
              />
            ))}
          </View>
          {match.quick && (
            <Button
              kind="danger"
              label="Call the match off"
              onPress={() => {
                close();
                setClose(match.id, { kind: "abandon" });
              }}
            />
          )}
        </Sheet>
      )}
    </View>
  );
}

const overs = (setup: Setup, inn: Innings) =>
  oversText(inn.legal_balls, setup.rules.balls_per_over);

const fielders = (match: StoredMatch, inn: Innings): Player[] => {
  const side = other(inn.batting);
  return match.players[side].map((_, i) => `${side}${i + 1}`);
};

function whoIsWhere(inn: Innings, picks: Picks): Partial<Crease> {
  const striker = inn.striker ?? picks.striker;
  const non_striker = inn.alone ? null : (inn.non_striker ?? picks.non_striker);
  // Mid-over a pick only replaces the bowler; at the start of an over there isn't one yet.
  const bowler = picks.bowler ?? inn.current_bowler ?? undefined;
  return picks.swapped && striker && non_striker
    ? { striker: non_striker, non_striker: striker, bowler }
    : { striker, non_striker, bowler };
}

type Missing = {
  what: "striker" | "non_striker" | "bowler";
  title: string;
  options: Player[];
  note: (ref: Player) => string;
};

/** The next thing to ask before a ball can be bowled, or null. */
function nextPick(setup: Setup, inn: Innings, crease: Partial<Crease>): Missing | null {
  const start = inn.batters.length === 0;
  if (!crease.striker || crease.non_striker === undefined) {
    const what = crease.striker ? "non_striker" : "striker";
    const taken = [crease.striker, crease.non_striker];
    return {
      what,
      title: !start ? "Who’s in next?" : what === "striker" ? "Who faces first?" : "And at the other end?",
      options: availableBatters(setup, inn).filter((p) => !taken.includes(p)),
      note: (p) => (inn.batters.some((b) => b.player === p) ? "retired, back in" : ""),
    };
  }
  if (!crease.bowler) {
    // Overs usually alternate, so whoever bowled the one before last comes first.
    const recent = [...inn.deliveries].reverse().find((d) => d.over === inn.overs - 2)?.bowler;
    const options = eligibleBowlers(setup, inn);
    return {
      what: "bowler",
      title: start ? "Who bowls first?" : "Who bowls next?",
      options: [...options].sort((a, b) => Number(b === recent) - Number(a === recent)),
      note: (p) => (inn.bowlers.some((b) => b.player === p) ? figures(setup, inn, p) : ""),
    };
  }
  return null;
}

/** "1.3-0-12-2": overs, maidens, runs, wickets. */
function figures(setup: Setup, inn: Innings, ref: Player): string {
  const b = inn.bowlers.find((line) => line.player === ref);
  if (!b) return "0-0-0-0";
  return `${oversText(b.legal_balls, setup.rules.balls_per_over)}-${b.maidens}-${b.runs}-${b.wickets}`;
}

function ScoreLine({ match, setup, inn }: { match: StoredMatch; setup: Setup; inn: Innings }) {
  const left = inn.max_legal_balls - inn.legal_balls;
  const need = inn.target === null ? null : inn.target - inn.runs;
  const rate = inn.legal_balls ? (inn.runs / inn.legal_balls) * setup.rules.balls_per_over : 0;
  const title =
    (inn.super_over ? "Super over · " : inn.number === 2 && !inn.batters.length ? "Innings break · " : "") +
    match.names[inn.batting];
  return (
    <View accessible accessibilityLiveRegion="polite">
      <Text kind="label" numberOfLines={1}>
        {title}
      </Text>
      <View style={styles.scoreRow}>
        <Text kind="score" style={styles.score}>
          {inn.runs}/{inn.wickets}
        </Text>
        <View style={{ flex: 1 }}>
          <Text kind="strong">
            {overs(setup, inn)} of {oversText(inn.max_legal_balls, setup.rules.balls_per_over)} overs
          </Text>
          <Text style={{ color: color.steel70 }}>
            {need === null
              ? inn.legal_balls > 0 && `${rate.toFixed(1)} an over`
              : `Need ${need} from ${left} ${left === 1 ? "ball" : "balls"}`}
          </Text>
        </View>
      </View>
    </View>
  );
}

function Batter({ name, line, onStrike }: { name: string; line?: BatterLine; onStrike: boolean }) {
  return (
    <View style={styles.person} accessible accessibilityLabel={`${name}${onStrike ? ", on strike" : ""}, ${line?.runs ?? 0} from ${line?.balls ?? 0}`}>
      <View style={[styles.strike, onStrike && { backgroundColor: color.papaya }]} />
      <Text kind={onStrike ? "strong" : "body"} style={styles.personName} numberOfLines={1}>
        {name}
      </Text>
      <Text kind="strong">{line?.runs ?? 0}</Text>
      <Text style={styles.balls}>({line?.balls ?? 0})</Text>
    </View>
  );
}

const TONE: Record<Tone, { back: string; text: string }> = {
  dot: { back: color.panel, text: color.steel70 },
  run: { back: color.panel2, text: color.steel },
  boundary: { back: color.steel, text: color.carbon },
  wicket: { back: color.leather, text: color.carbon },
  extra: { back: color.panel3, text: color.steel },
};

/** The over being bowled, or the last one once it's finished. */
function Over({ inn }: { inn: Innings }) {
  const balls = inn.deliveries.filter((d) => d.over === inn.overs - 1);
  if (!balls.length) return null;
  const total = balls[balls.length - 1].score - (inn.deliveries[inn.deliveries.length - balls.length - 1]?.score ?? 0);
  return (
    <View style={styles.over}>
      <Text kind="label">{inn.deliveries_this_over ? "This over" : `Last over, ${total}`}</Text>
      <View style={styles.balls_row}>
        {balls.map((d, i) => (
          <View key={i} style={[styles.ball, { backgroundColor: TONE[d.tone].back }]}>
            <Text kind="strong" style={{ color: TONE[d.tone].text, fontSize: 14 }}>
              {d.mark === "0" ? "•" : d.mark}
            </Text>
          </View>
        ))}
      </View>
    </View>
  );
}

type KeyProps = {
  label: string;
  spoken?: string;
  onPress: () => void;
  big?: boolean;
  accent?: boolean;
};

function Key({ label, spoken, onPress, big, accent }: KeyProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={spoken ?? label}
      onPress={onPress}
      style={({ pressed }) => [
        styles.key,
        big && styles.keyBig,
        accent && { backgroundColor: color.panel3 },
        pressed && { backgroundColor: color.steel55 },
      ]}
    >
      <Text kind={big ? "display" : "strong"} style={styles.keyText}>
        {label}
      </Text>
    </Pressable>
  );
}

type RunsProps = {
  label: string;
  options: number[];
  text?: (n: number) => string;
  onPick: (n: number) => void;
};

function Runs({ label, options, text = String, onPick }: RunsProps) {
  return (
    <View style={styles.set}>
      <Text kind="label">{label}</Text>
      <View style={styles.keys}>
        {options.map((n) => (
          <Key key={n} label={text(n)} spoken={`${label}: ${text(n)}`} onPress={() => onPick(n)} />
        ))}
      </View>
    </View>
  );
}

type PickerProps = {
  title: string;
  options: { ref: Player; name: string; note: string }[];
  onPick: (ref: Player) => void;
};

function Picker({ title, options, onPick }: PickerProps) {
  return (
    <View style={styles.picker}>
      <Text kind="title" accessibilityLiveRegion="polite">
        {title}
      </Text>
      <ScrollView contentContainerStyle={{ gap: 4 }}>
        {options.map((o) => (
          <Pressable
            key={o.ref}
            accessibilityRole="button"
            onPress={() => onPick(o.ref)}
            style={({ pressed }) => [styles.option, pressed && { backgroundColor: color.panel3 }]}
          >
            <Text kind="strong" style={{ flex: 1 }} numberOfLines={1}>
              {o.name}
            </Text>
            <Text style={{ color: color.steel70 }}>{o.note}</Text>
          </Pressable>
        ))}
      </ScrollView>
    </View>
  );
}

type RetireProps = {
  batters: Player[];
  name: (ref: Player) => string;
  onClose: () => void;
  onPick: (ref: Player, kind: WicketKind) => void;
};

function RetireSheet({ batters, name, onClose, onPick }: RetireProps) {
  return (
    <Sheet title="Retiring" onClose={onClose}>
      {batters.map((p) => (
        <View key={p} style={styles.set}>
          <Text kind="label">{name(p)}</Text>
          <Button kind="secondary" label="Hurt, may come back" onPress={() => onPick(p, "retired_hurt")} />
          <Button
            kind="secondary"
            label="By choice, not out"
            onPress={() => onPick(p, "retired_not_out")}
          />
          <Button kind="secondary" label="Retired out" onPress={() => onPick(p, "retired_out")} />
        </View>
      ))}
    </Sheet>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  each: { flex: 1 },
  set: { gap: 8 },
  ask: { padding: 20, gap: 12, justifyContent: "center" },
  top: { paddingHorizontal: 16, paddingBottom: 8, gap: 12 },
  scoreRow: { flexDirection: "row", alignItems: "center", gap: 16 },
  score: { fontSize: 72, lineHeight: 78 },
  people: { gap: 2, borderRadius: radius.machined, overflow: "hidden" },
  person: {
    minHeight: 44,
    paddingRight: 14,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    backgroundColor: color.panel,
  },
  personName: { flex: 1 },
  bowler: { paddingLeft: 14, marginTop: 2 },
  strike: { width: 4, alignSelf: "stretch", backgroundColor: "transparent" },
  balls: { color: color.steel70, minWidth: 36, textAlign: "right" },
  over: { gap: 6 },
  balls_row: { flexDirection: "row", flexWrap: "wrap", gap: 4 },
  ball: {
    minWidth: 34,
    height: 34,
    paddingHorizontal: 6,
    borderRadius: radius.machined,
    alignItems: "center",
    justifyContent: "center",
  },
  pad: { paddingHorizontal: 12, paddingBottom: 8, gap: 6 },
  freeHit: { color: color.papaya, textAlign: "center" },
  keys: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  key: {
    flexGrow: 1,
    flexBasis: "22%",
    minHeight: 56,
    paddingHorizontal: 4,
    borderRadius: radius.key,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: color.panel2,
  },
  keyText: { textAlign: "center" },
  keyBig: { flexBasis: "31%", minHeight: 68 },
  wicket: {
    minHeight: 60,
    borderRadius: radius.key,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: color.leather,
  },
  picker: { flexShrink: 1, minHeight: "45%", paddingHorizontal: 12, paddingBottom: 8, gap: 8 },
  option: {
    minHeight: 56,
    paddingHorizontal: 14,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    borderRadius: radius.machined,
    backgroundColor: color.panel2,
  },
});
