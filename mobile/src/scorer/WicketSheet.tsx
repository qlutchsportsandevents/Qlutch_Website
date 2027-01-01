import { useState } from "react";
import { View } from "react-native";

import type { BallEvent, End, Extra, Player, WicketKind } from "@/engine/cricket";
import { Button } from "@/ui/Button";
import { Chips } from "@/ui/controls";
import { Sheet } from "@/ui/Sheet";
import { Text } from "@/ui/Text";
import { color } from "@/ui/theme";

type Props = {
  crease: { striker: Player; non_striker: Player | null; bowler: Player };
  freeHit: boolean;
  fielders: Player[];
  name: (ref: Player) => string;
  onClose: () => void;
  onSave: (change: Partial<BallEvent>) => void;
};

const KINDS: { value: WicketKind; label: string }[] = [
  { value: "bowled", label: "Bowled" },
  { value: "caught", label: "Caught" },
  { value: "run_out", label: "Run out" },
  { value: "lbw", label: "LBW" },
  { value: "stumped", label: "Stumped" },
  { value: "hit_wicket", label: "Hit wicket" },
  { value: "obstructing_field", label: "Obstructing" },
  { value: "hit_ball_twice", label: "Hit twice" },
];
/** On a free hit, only these (as off a no-ball). */
const FREE_HIT: WicketKind[] = ["run_out", "obstructing_field", "hit_ball_twice"];
/** Kinds that can also happen off a wide or a no-ball. */
const OFF: Partial<Record<WicketKind, Extra[]>> = {
  run_out: ["none", "wide", "no_ball"],
  obstructing_field: ["none", "wide", "no_ball"],
  stumped: ["none", "wide"],
  hit_wicket: ["none", "wide"],
  hit_ball_twice: ["none", "no_ball"],
};
const BALL: Record<string, string> = { none: "Fair ball", wide: "Wide", no_ball: "No-ball" };

export function WicketSheet({ crease, freeHit, fielders, name, onClose, onSave }: Props) {
  const [kind, setKind] = useState<WicketKind | null>(null);
  const [extra, setExtra] = useState<Extra>("none");
  const [out, setOut] = useState<Player>(crease.striker);
  const [fielder, setFielder] = useState<Player | null>(null);
  const [runs, setRuns] = useState(0);
  const [end, setEnd] = useState<End>("striker");

  const kinds = freeHit ? KINDS.filter((k) => FREE_HIT.includes(k.value)) : KINDS;
  const either = kind === "run_out" || kind === "obstructing_field";
  const caught = kind === "caught" || kind === "stumped";
  const off = (kind && OFF[kind]) || null;

  const save = () => {
    if (!kind) return;
    const ball = off?.includes(extra) ? extra : "none";
    const ran = either ? runs : 0;
    onSave({
      extra: ball,
      // Runs on a wide are extras; otherwise they're off the bat.
      ...(ball === "wide" ? { extra_runs: ran } : { runs: ran }),
      wicket: {
        kind,
        player_out: either ? out : crease.striker,
        fielders: fielder && (caught || kind === "run_out") ? [fielder] : [],
        end: kind === "run_out" ? end : null,
      },
    });
  };

  return (
    <Sheet title="Wicket" onClose={onClose}>
      {freeHit && <Text style={{ color: color.papaya }}>Free hit: only these count.</Text>}
      <Chips label="How" options={kinds} value={kind} onChange={setKind} />
      {either && crease.non_striker && (
        <Chips
          label="Who’s out"
          value={out}
          onChange={(p) => {
            setOut(p);
            setEnd(p === crease.striker ? "striker" : "non_striker");
          }}
          options={[crease.striker, crease.non_striker].map((p) => ({ value: p, label: name(p) }))}
        />
      )}
      {either && (
        <Chips
          label="Runs completed"
          value={runs}
          onChange={setRuns}
          options={[0, 1, 2, 3].map((n) => ({ value: n, label: String(n) }))}
        />
      )}
      {kind === "run_out" && crease.non_striker && (
        <Chips
          label="Out at"
          value={end}
          onChange={setEnd}
          options={[
            { value: "striker", label: "Striker’s end" },
            { value: "non_striker", label: "Bowler’s end" },
          ]}
        />
      )}
      {(caught || kind === "run_out") && (
        <Chips
          label={kind === "caught" ? "Caught by" : kind === "stumped" ? "Stumped by" : "Fielder, if you know"}
          value={fielder}
          onChange={setFielder}
          options={fielders.map((p) => ({ value: p, label: name(p) }))}
        />
      )}
      {off && (
        <Chips
          label="The ball was a"
          value={off.includes(extra) ? extra : "none"}
          onChange={setExtra}
          options={off.map((e) => ({ value: e, label: BALL[e] }))}
        />
      )}
      <View style={{ marginTop: 4 }}>
        <Button
          kind="primary"
          label={kind ? `Save: ${name(either ? out : crease.striker)} out` : "Choose how"}
          disabled={!kind || (caught && !fielder)}
          onPress={save}
        />
      </View>
    </Sheet>
  );
}
