import { useLocalSearchParams } from "expo-router";
import * as WebBrowser from "expo-web-browser";
import { useState } from "react";
import { Pressable, RefreshControl, StyleSheet, View } from "react-native";

import { API_URL } from "@/lib/api";
import { day, moment } from "@/lib/dates";
import { useTournament, type Fixture, type Tournament } from "@/lib/tournaments";
import { sportOf } from "@/lib/sports";
import { Button } from "@/ui/Button";
import { Chips } from "@/ui/controls";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

export { Crashed as ErrorBoundary } from "@/ui/Crashed";

const open = (path: string) => void WebBrowser.openBrowserAsync(API_URL + path);

/** One tournament: its matches and its tables. Entering and the leaders are on the website. */
export default function TournamentScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { data: t, failed, reload } = useTournament(slug);
  const [tab, setTab] = useState<"matches" | "table">("matches");
  const [pulling, setPulling] = useState(false);
  const pull = async () => {
    setPulling(true);
    await reload();
    setPulling(false);
  };
  return (
    <Screen
      back
      title={t?.name ?? "Tournament"}
      refreshControl={<RefreshControl refreshing={pulling} onRefresh={pull} tintColor={color.papaya} />}
    >
      {!t && !failed && <Text style={styles.quiet}>Loading…</Text>}
      {!t && failed && (
        <View style={styles.panel}>
          <Text kind="title">{failed === "missing" ? "Nothing here" : "Can’t reach Qlutch"}</Text>
          <Text style={styles.quiet}>
            {failed === "missing" ? "This tournament isn’t public." : "Check your signal and try again."}
          </Text>
          {failed === "offline" && <Button label="Try again" onPress={() => void pull()} />}
        </View>
      )}
      {t && (
        <>
          <Text style={styles.quiet}>
            {[sportOf(t.sport).name, t.status_text, t.venue, day(t.starts_on)].filter(Boolean).join(" · ")}
          </Text>
          {failed && (
            <Text accessibilityLiveRegion="polite" style={styles.quiet}>
              No connection. This may be old.
            </Text>
          )}
          {t.takes_entries && <Button label="Enter your team" onPress={() => open(`${t.url}register/`)} />}
          {t.tables.length > 0 && (
            <Chips
              options={[
                { value: "matches", label: "Matches" },
                { value: "table", label: t.tables.length > 1 ? "Tables" : "Table" },
              ]}
              value={tab}
              onChange={setTab}
            />
          )}
          {tab === "table" && t.tables.length > 0 ? <Tables t={t} /> : <Fixtures t={t} />}
          {t.has_leaders && (
            <Button kind="secondary" label="Leaders" onPress={() => open(`${t.url}leaders/`)} />
          )}
        </>
      )}
    </Screen>
  );
}

function Fixtures({ t }: { t: Tournament }) {
  if (!t.stages.length) {
    return (
      <View style={styles.panel}>
        <Text kind="title">Fixtures soon</Text>
        <Text style={styles.quiet}>{t.run_by} announces them once entries close.</Text>
      </View>
    );
  }
  return t.stages.map((stage, i) => (
    <View key={i} style={styles.set}>
      <Text kind="title" accessibilityRole="header">
        {stage.name || "Matches"}
      </Text>
      {stage.matches.map((m) => (
        <FixtureRow key={m.id} match={m} />
      ))}
    </View>
  ));
}

function FixtureRow({ match: m }: { match: Fixture }) {
  const what = [m.code || (m.number && `Match ${m.number}`), m.group && `Group ${m.group}`];
  const line = m.live ? "Being played now" : m.result_text || moment(m.scheduled_at) || "Time to be set";
  const side = (s: "a" | "b") => (
    <Text
      kind="strong"
      numberOfLines={1}
      style={(!m.decided[s] || (m.winner !== null && m.winner !== s)) && { color: color.steel70 }}
    >
      {m[s]}
    </Text>
  );
  const label = [...what, `${m.a} v ${m.b}`, line].filter(Boolean).join(". ");
  return (
    <Pressable
      accessible
      accessibilityRole={m.url ? "link" : undefined}
      accessibilityLabel={label}
      disabled={!m.url}
      onPress={() => m.url && open(m.url)}
      style={({ pressed }) => [styles.fixture, m.live && styles.live, pressed && { backgroundColor: color.panel2 }]}
    >
      <Text kind="label">{what.filter(Boolean).join(" · ")}</Text>
      {side("a")}
      {side("b")}
      <Text style={[styles.line, m.live && { color: color.papaya }]}>{line}</Text>
    </Pressable>
  );
}

function Tables({ t }: { t: Tournament }) {
  return t.tables.map((table, i) => (
    <View key={i} style={styles.set}>
      {table.name !== "" && (
        <Text kind="title" accessibilityRole="header">
          {table.name}
        </Text>
      )}
      <View style={styles.table}>
        <View style={styles.row} importantForAccessibility="no-hide-descendants">
          <Text kind="label" style={styles.team}>
            Team
          </Text>
          <Text kind="label" maxFontSizeMultiplier={1.1} style={styles.cell}>
            P
          </Text>
          <Text kind="label" maxFontSizeMultiplier={1.1} style={styles.decider}>
            {t.decider.short}
          </Text>
          <Text kind="label" maxFontSizeMultiplier={1.1} style={styles.cell}>
            Pts
          </Text>
        </View>
        {table.rows.map((r) => (
          <View
            key={r.position}
            accessible
            accessibilityLabel={[
              `${r.position}. ${r.team}`,
              `Played ${r.played}, ${r.record}`,
              `${t.decider.name} ${r.decider}`,
              `${r.points} points`,
              r.qualifies && "Goes through as it stands",
            ]
              .filter(Boolean)
              .join(", ")}
            style={[styles.row, styles.ruled]}
          >
            <Text kind="strong" style={[styles.position, r.qualifies && { color: color.papaya }]}>
              {r.position}
            </Text>
            <View style={{ flex: 1 }}>
              <Text kind="strong" maxFontSizeMultiplier={1.2} numberOfLines={2}>
                {r.team}
              </Text>
              <Text maxFontSizeMultiplier={1.2} style={styles.line}>
                {r.record}
              </Text>
            </View>
            <Text maxFontSizeMultiplier={1.1} style={[styles.quiet, styles.cell]}>
              {r.played}
            </Text>
            <Text maxFontSizeMultiplier={1.1} style={[styles.quiet, styles.decider]}>
              {r.decider}
            </Text>
            <Text kind="strong" maxFontSizeMultiplier={1.1} style={styles.cell}>
              {r.points}
            </Text>
          </View>
        ))}
      </View>
      {table.qualifiers > 0 && (
        <Text style={styles.quiet}>
          The top {table.qualifiers === 1 ? "team goes" : `${table.qualifiers} go`} through.
        </Text>
      )}
    </View>
  ));
}

const styles = StyleSheet.create({
  quiet: { color: color.steel70 },
  panel: { padding: 16, gap: 8, borderRadius: radius.machined, backgroundColor: color.panel },
  set: { gap: 8 },
  fixture: {
    paddingHorizontal: 14,
    paddingVertical: 12,
    gap: 2,
    borderRadius: radius.machined,
    borderLeftWidth: 4,
    borderLeftColor: "transparent",
    backgroundColor: color.panel,
  },
  live: { borderLeftColor: color.papaya },
  line: { color: color.steel70, fontSize: 15, lineHeight: 21 },
  table: { paddingHorizontal: 12, borderRadius: radius.machined, backgroundColor: color.panel },
  row: { minHeight: 44, paddingVertical: 8, flexDirection: "row", alignItems: "center", gap: 4 },
  ruled: { borderTopWidth: 1, borderTopColor: color.line },
  team: { flex: 1 },
  position: { width: 22 },
  cell: { width: 34, textAlign: "right" },
  /** Wide enough for a net run rate: "+12.345". */
  decider: { width: 62, textAlign: "right" },
});
