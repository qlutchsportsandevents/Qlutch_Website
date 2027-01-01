import { useLocalSearchParams, useRouter } from "expo-router";
import { StyleSheet, View } from "react-native";

import { dismissal, oversText, type Innings } from "@/engine/cricket";
import { cricketView } from "@/lib/derive";
import { useMatch, type StoredMatch } from "@/lib/matches";
import { playerName } from "@/scorer/Cricket";
import { Button } from "@/ui/Button";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

export { Crashed as ErrorBoundary } from "@/ui/Crashed";

/** The full scorecard of a cricket match. */
export default function Card() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const match = useMatch(id);
  const router = useRouter();
  if (!match || match.sport !== "cricket" || !match.toss) return <Screen title="Scorecard">{null}</Screen>;
  const { state, setup, result } = cricketView(match);
  const played = state.innings.filter((inn) => inn.batters.length > 0);
  return (
    <Screen title="Scorecard">
      {result.text !== "" && <Text kind="strong">{result.text}</Text>}
      {played.length === 0 && <Text style={styles.quiet}>No balls bowled yet.</Text>}
      {played.map((inn) => (
        <InningsCard key={inn.number} match={match} inn={inn} perOver={setup.rules.balls_per_over} />
      ))}
      <Button kind="secondary" label="Back to scoring" onPress={() => router.back()} />
    </Screen>
  );
}

type Props = { match: StoredMatch; inn: Innings; perOver: number };

function InningsCard({ match, inn, perOver }: Props) {
  const name = (ref: string) => playerName(match, ref);
  const x = inn.extras;
  const extras = x.wides + x.no_balls + x.byes + x.leg_byes + x.penalties;
  const parts = [
    [x.wides, "w"],
    [x.no_balls, "nb"],
    [x.byes, "b"],
    [x.leg_byes, "lb"],
    [x.penalties, "pen"],
  ].filter(([n]) => n);
  return (
    <View style={styles.innings}>
      <View style={styles.title}>
        <Text kind="title" style={{ flex: 1 }}>
          {match.names[inn.batting]}
          {inn.super_over ? ", super over" : ""}
        </Text>
        <Text kind="title">
          {inn.runs}/{inn.wickets} ({oversText(inn.legal_balls, perOver)})
        </Text>
      </View>
      <Row head cells={["Batting", "R", "B", "4", "6"]} />
      {inn.batters.map((b) => (
        <Row
          key={b.player}
          note={dismissal(b, name)}
          cells={[name(b.player), b.runs, b.balls, b.fours, b.sixes]}
        />
      ))}
      <Row
        note={parts.map(([n, label]) => `${n} ${label}`).join(", ")}
        cells={["Extras", extras, "", "", ""]}
      />
      <Row head cells={["Bowling", "O", "M", "R", "W"]} />
      {inn.bowlers.map((b) => (
        <Row
          key={b.player}
          cells={[name(b.player), oversText(b.legal_balls, perOver), b.maidens, b.runs, b.wickets]}
        />
      ))}
      {inn.fall_of_wickets.length > 0 && (
        <Text style={[styles.quiet, styles.fall]}>
          Fall of wickets:{" "}
          {inn.fall_of_wickets
            .map((f) => `${f.runs}/${f.number} ${name(f.player)} (${oversText(f.legal_balls, perOver)})`)
            .join(", ")}
        </Text>
      )}
    </View>
  );
}

function Row({ cells, note, head }: { cells: (string | number)[]; note?: string; head?: boolean }) {
  const [first, ...rest] = cells;
  return (
    <View style={[styles.row, head && styles.head]}>
      <View style={{ flex: 1 }}>
        <Text kind={head ? "label" : "strong"} numberOfLines={1}>
          {first}
        </Text>
        {note ? <Text style={styles.note}>{note}</Text> : null}
      </View>
      {rest.map((c, i) => (
        <Text key={i} kind={head ? "label" : i === 0 ? "strong" : "body"} style={styles.cell}>
          {c}
        </Text>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  quiet: { color: color.steel70 },
  innings: { borderRadius: radius.machined, overflow: "hidden", backgroundColor: color.panel },
  title: { flexDirection: "row", alignItems: "center", gap: 12, padding: 14 },
  row: {
    minHeight: 44,
    paddingHorizontal: 14,
    paddingVertical: 6,
    flexDirection: "row",
    alignItems: "center",
    borderTopWidth: 1,
    borderTopColor: color.line,
  },
  head: { minHeight: 32, backgroundColor: color.panel2 },
  note: { color: color.steel70, fontSize: 14, lineHeight: 18 },
  cell: { width: 36, textAlign: "right" },
  fall: { padding: 14, fontSize: 14, lineHeight: 20 },
});
