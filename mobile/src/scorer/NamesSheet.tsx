import { useState } from "react";

import { cleanName } from "@/engine/base";
import { rename, type StoredMatch } from "@/lib/matches";
import { Button } from "@/ui/Button";
import { Field } from "@/ui/controls";
import { Sheet } from "@/ui/Sheet";

const SIDES = ["a", "b"] as const;

/** Put a name right, at any point in the match. Nobody's place or score changes. */
export function NamesSheet({ match, onClose }: { match: StoredMatch; onClose: () => void }) {
  const [names, setNames] = useState(match.names);
  const [players, setPlayers] = useState(match.players);
  const save = () => {
    const or = (typed: string, before: string) => cleanName(typed, 60) || before;
    const both = <T,>(of: (side: "a" | "b") => T) => ({ a: of("a"), b: of("b") });
    rename(
      match.id,
      both((s) => or(names[s], match.names[s])),
      both((s) => players[s].map((p, i) => or(p, match.players[s][i]))),
    );
    onClose();
  };
  return (
    <Sheet title="Change names" onClose={onClose}>
      <Button label="Save" onPress={save} />
      {SIDES.map((side, i) => [
        <Field
          key={side}
          label={match.sport === "cricket" ? `Team ${i + 1}` : `Side ${i + 1}`}
          value={names[side]}
          onChangeText={(text) => setNames({ ...names, [side]: text })}
          maxLength={60}
          autoCapitalize="words"
        />,
        ...players[side].map((name, n) => (
          <Field
            key={side + n}
            label={`${names[side]}, number ${n + 1}`}
            value={name}
            onChangeText={(text) =>
              setPlayers({ ...players, [side]: players[side].map((p, k) => (k === n ? text : p)) })
            }
            selectTextOnFocus
            maxLength={60}
            autoCapitalize="words"
          />
        )),
      ])}
    </Sheet>
  );
}
