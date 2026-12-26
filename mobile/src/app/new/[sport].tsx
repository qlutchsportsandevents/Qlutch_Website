import { useLocalSearchParams, useRouter } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { cleanName, type Side } from "@/engine/base";
import { DEFAULT_RULES, type CricketRules } from "@/engine/cricket";
import { cleanRules, type SportId } from "@/engine/sport";
import { kv } from "@/lib/kv";
import { createMatch, type AnySport, type NewMatch, type Toss } from "@/lib/matches";
import { PRESETS } from "@/lib/presets";
import { sportOf } from "@/lib/sports";
import { Button } from "@/ui/Button";
import { Chips, Field, Stepper, Toggle } from "@/ui/controls";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color } from "@/ui/theme";

const SIDES = ["a", "b"] as const;

/** Rules are remembered, because people play the same way every week. */
function remembered<T extends object>(sport: string, usual: T): T {
  try {
    return { ...usual, ...JSON.parse(kv.get(`last:${sport}`) ?? "{}") };
  } catch {
    return usual;
  }
}

export default function NewMatchScreen() {
  const { sport: id } = useLocalSearchParams<{ sport: string }>();
  const sport = sportOf(id);
  const router = useRouter();
  const start = (match: NewMatch) => {
    const { id: made } = createMatch(match);
    router.replace({ pathname: "/match/[id]", params: { id: made } });
  };
  return (
    <Screen title={sport.name} back>
      {sport.id === "cricket" ? (
        <Cricket onStart={start} />
      ) : (
        <Other sport={sport.id} onStart={start} />
      )}
    </Screen>
  );
}

type Start = { onStart: (match: NewMatch) => void };
type Names = Record<Side, string>;

function NameFields({ what, names, onChange }: { what: string; names: Names; onChange: (n: Names) => void }) {
  return SIDES.map((side, i) => (
    <Field
      key={side}
      label={`${what} ${i + 1}`}
      placeholder={`${what} ${i + 1}`}
      value={names[side]}
      onChangeText={(text) => onChange({ ...names, [side]: text })}
      maxLength={60}
      autoCapitalize="words"
      returnKeyType="next"
    />
  ));
}

/** What was typed, or "Team 1" if nothing was. */
const named = (names: Names, what: string): Names => ({
  a: cleanName(names.a, 60) || `${what} 1`,
  b: cleanName(names.b, 60) || `${what} 2`,
});

function Other({ sport, onStart }: Start & { sport: SportId }) {
  const presets = PRESETS[sport];
  const rally = sport !== "football";
  const [names, setNames] = useState<Names>({ a: "", b: "" });
  const [rules, setRules] = useState<Record<string, unknown>>(() =>
    remembered(sport, { ...cleanRules(sport), ...presets[0].rules }),
  );
  const set = (change: Record<string, unknown>) => setRules({ ...rules, ...change });
  const preset = presets.findIndex((p) =>
    Object.entries(p.rules).every(([key, value]) => rules[key] === value),
  );
  const what = sport === "volleyball" || !rally ? "Team" : rules.doubles ? "Pair" : "Player";
  const go = () => {
    kv.set(`last:${sport}`, JSON.stringify(rules));
    onStart({ sport, names: named(names, what), rules });
  };

  return (
    <View style={{ gap: 20 }}>
      {(sport === "badminton" || sport === "pickleball") && (
        <Chips
          value={rules.doubles as boolean}
          onChange={(doubles) => set({ doubles })}
          options={[
            { value: false, label: "Singles" },
            { value: true, label: "Doubles" },
          ]}
        />
      )}
      <NameFields what={what} names={names} onChange={setNames} />
      <Chips
        label="Length"
        value={preset}
        onChange={(i) => set(presets[i].rules)}
        options={presets.map((p, i) => ({ value: i, label: p.label }))}
      />
      {sport === "pickleball" && (
        <Chips
          label="Who can score"
          value={rules.side_out as boolean}
          onChange={(side_out) => set({ side_out })}
          options={[
            { value: true, label: "Only the serving side" },
            { value: false, label: "Either side" },
          ]}
        />
      )}
      {sport === "football" && (
        <>
          <Chips
            label="If it’s level at the end"
            value={rules.needs_winner as boolean}
            onChange={(needs_winner) => set({ needs_winner, extra_minutes: 0 })}
            options={[
              { value: false, label: "It’s a draw" },
              { value: true, label: "Play until someone wins" },
            ]}
          />
          {rules.needs_winner === true && (
            <Chips
              label="Before penalties"
              value={rules.extra_minutes as number}
              onChange={(extra_minutes) => set({ extra_minutes })}
              options={[
                { value: 0, label: "Straight to penalties" },
                { value: 5, label: "2 × 5 min extra" },
                { value: 15, label: "2 × 15 min extra" },
              ]}
            />
          )}
        </>
      )}
      <Button label="Start" onPress={go} />
    </View>
  );
}

const USUAL = {
  overs_per_innings: DEFAULT_RULES.overs_per_innings,
  max_overs_per_bowler: null as number | null,
  free_hit: true,
  wide_rebowl: true,
  no_ball_rebowl: true,
  last_batter_bats_alone: false,
  tie_handling: "super_over" as CricketRules["tie_handling"],
  size: DEFAULT_RULES.players_per_side,
};

/** Typed names first, then "Player 5" and so on up to the size of the side. */
function lineup(typed: string, size: number): string[] {
  const names = typed
    .split(/[\n,]/)
    .map((n) => cleanName(n, 60))
    .filter(Boolean);
  const blank = Array.from({ length: Math.max(0, size - names.length) }, (_, i) => `Player ${names.length + i + 1}`);
  return [...names, ...blank].slice(0, Math.max(size, 2));
}

function Cricket({ onStart }: Start) {
  const [names, setNames] = useState<Names>({ a: "", b: "" });
  const [typed, setTyped] = useState<Names>({ a: "", b: "" });
  const [rules, setRules] = useState(() => remembered("cricket", USUAL));
  const [toss, setToss] = useState<Partial<Toss>>({});
  const [more, setMore] = useState(false);
  const set = (change: Partial<typeof USUAL>) => setRules({ ...rules, ...change });
  const teams = named(names, "Team");
  const { size, ...playing } = rules;

  const go = () => {
    kv.set("last:cricket", JSON.stringify(rules));
    onStart({
      sport: "cricket" satisfies AnySport,
      names: teams,
      players: { a: lineup(typed.a, size), b: lineup(typed.b, size) },
      rules: playing,
      toss: toss as Toss,
    });
  };

  return (
    <View style={{ gap: 20 }}>
      <NameFields what="Team" names={names} onChange={setNames} />
      <View>
        <Stepper label="Overs each" value={rules.overs_per_innings} min={1} max={50} onChange={(n) => set({ overs_per_innings: n })} />
        <Stepper label="Players a side" value={size} min={2} max={15} onChange={(n) => set({ size: n })} />
      </View>
      {SIDES.map((side) => (
        <Field
          key={side}
          label={`${teams[side]} players`}
          placeholder={"One name on each line, in batting order.\nLeave it blank for Player 1, Player 2…"}
          value={typed[side]}
          onChangeText={(text) => setTyped({ ...typed, [side]: text })}
          multiline
          autoCapitalize="words"
          style={{ minHeight: 88, textAlignVertical: "top" }}
        />
      ))}
      <Chips
        label="Who won the toss?"
        value={toss.side}
        onChange={(side) => setToss({ ...toss, side })}
        options={SIDES.map((s) => ({ value: s, label: teams[s] }))}
      />
      <Chips
        label="They chose to"
        value={toss.decision}
        onChange={(decision) => setToss({ ...toss, decision })}
        options={[
          { value: "bat", label: "Bat" },
          { value: "bowl", label: "Bowl" },
        ]}
      />
      {more ? (
        <View>
          <Toggle label="Free hit after a no-ball" value={rules.free_hit} onChange={(v) => set({ free_hit: v })} />
          <Toggle label="Bowl a wide again" value={rules.wide_rebowl} onChange={(v) => set({ wide_rebowl: v })} />
          <Toggle label="Bowl a no-ball again" value={rules.no_ball_rebowl} onChange={(v) => set({ no_ball_rebowl: v })} />
          <Toggle
            label="The last batter can bat alone"
            value={rules.last_batter_bats_alone}
            onChange={(v) => set({ last_batter_bats_alone: v })}
          />
          <Toggle
            label="Limit each bowler’s overs"
            value={rules.max_overs_per_bowler !== null}
            onChange={(v) =>
              set({ max_overs_per_bowler: v ? Math.ceil(rules.overs_per_innings / 5) : null })
            }
          />
          {rules.max_overs_per_bowler !== null && (
            <Stepper
              label="Overs for each bowler"
              value={rules.max_overs_per_bowler}
              min={1}
              max={50}
              onChange={(n) => set({ max_overs_per_bowler: n })}
            />
          )}
          <View style={{ height: 12 }} />
          <Chips
            label="If the scores are level"
            value={rules.tie_handling}
            onChange={(tie_handling) => set({ tie_handling })}
            options={[
              { value: "super_over", label: "Super over" },
              { value: "bowl_out", label: "Bowl-out" },
              { value: "shared", label: "It’s a tie" },
            ]}
          />
        </View>
      ) : (
        <Button kind="secondary" label="Change the rules" onPress={() => setMore(true)} />
      )}
      {(!toss.side || !toss.decision) && (
        <Text style={{ color: color.steel70 }}>Record the toss to start.</Text>
      )}
      <Button label="Start" disabled={!toss.side || !toss.decision} onPress={go} />
    </View>
  );
}
