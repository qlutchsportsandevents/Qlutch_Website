import { useRouter } from "expo-router";
import * as WebBrowser from "expo-web-browser";
import { useState } from "react";
import { Pressable, RefreshControl, StyleSheet, View } from "react-native";

import { API_URL, outdated } from "@/lib/api";
import { day } from "@/lib/dates";
import { useLiveMatches, type LiveCricket, type LiveMatch, type LiveSport } from "@/lib/live";
import { useStore } from "@/lib/store";
import { useTournaments } from "@/lib/tournaments";
import { Button } from "@/ui/Button";
import { MatchRow } from "@/ui/MatchRow";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

export default function Live() {
  const { matches, failed, reload } = useLiveMatches();
  const tournaments = useTournaments();
  const router = useRouter();
  const [pulling, setPulling] = useState(false);
  const old = useStore(outdated);
  const pull = async () => {
    setPulling(true);
    await Promise.all([reload(), tournaments.reload()]);
    setPulling(false);
  };

  return (
    <Screen
      title="Live"
      refreshControl={
        <RefreshControl refreshing={pulling} onRefresh={pull} tintColor={color.papaya} />
      }
    >
      {failed && matches !== null && !old && (
        <Text accessibilityLiveRegion="polite" style={styles.quiet}>
          No connection. These scores may be old.
        </Text>
      )}
      {matches === null && !failed && <Text style={styles.quiet}>Loading matches…</Text>}
      {matches === null && failed && !old && (
        <View style={styles.panel}>
          <Text kind="title">Can’t reach Qlutch</Text>
          <Text style={styles.quiet}>Check your signal and try again.</Text>
          <Button label="Try again" onPress={() => void pull()} />
        </View>
      )}
      {matches?.length === 0 && (
        <View style={styles.panel}>
          <Text kind="title">No match on right now</Text>
          <Text style={styles.quiet}>Live scores show up here as soon as a match starts.</Text>
        </View>
      )}
      {matches?.map((m) => <MatchPanel key={m.id} match={m} />)}
      {!!tournaments.data?.length && (
        <View style={styles.tournaments}>
          <Text kind="label" accessibilityRole="header">
            Tournaments
          </Text>
          {tournaments.data.map((t) => (
            <MatchRow
              key={t.slug}
              sport={t.sport}
              title={t.name}
              line={[t.status_text, t.venue, day(t.starts_on)].filter(Boolean).join(" · ")}
              live={t.status === "live"}
              onPress={() => router.push({ pathname: "/tournament/[slug]", params: { slug: t.slug } })}
            />
          ))}
        </View>
      )}
    </Screen>
  );
}

function MatchPanel({ match }: { match: LiveMatch }) {
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => void WebBrowser.openBrowserAsync(API_URL + match.url)}
      style={({ pressed }) => [styles.panel, pressed && { backgroundColor: color.panel2 }]}
    >
      <View style={styles.row}>
        <Text kind="label" numberOfLines={1} style={{ flexShrink: 1 }}>
          {match.tournament}
        </Text>
        <Text kind="label" style={{ color: color.papaya }}>
          {match.status === "live" ? "Live" : "Break"}
        </Text>
      </View>
      {"sides" in match ? <SportScore match={match} /> : <CricketScore match={match} />}
    </Pressable>
  );
}

function CricketScore({ match: { teams, score } }: { match: LiveCricket }) {
  return (
    <>
      {teams.map((t) => (
        <Text key={t.name} kind="title" style={!t.batting && { color: color.steel70 }}>
          {t.name}
        </Text>
      ))}
      {score && (
        <View style={styles.scoreRow}>
          <Text kind="score">
            {score.runs}/{score.wickets}
          </Text>
          <Text style={styles.quiet}>
            {score.overs} of {score.max_overs} overs
            {score.target ? ` · target ${score.target}` : ""}
          </Text>
        </View>
      )}
    </>
  );
}

function SportScore({ match }: { match: LiveSport }) {
  return (
    <>
      {match.sides.map((s) => (
        <View key={s.name} style={styles.side}>
          <View style={[styles.serving, s.serving && { backgroundColor: color.papaya }]} />
          <Text kind="title" style={{ flex: 1 }}>
            {s.name}
          </Text>
          {s.won !== null && <Text style={styles.quiet}>{s.won}</Text>}
          <Text kind="display">{s.score}</Text>
        </View>
      ))}
      <Text style={styles.quiet}>{[match.label, match.note].filter(Boolean).join(" · ")}</Text>
    </>
  );
}

const styles = StyleSheet.create({
  panel: {
    backgroundColor: color.panel,
    borderRadius: radius.machined,
    borderTopWidth: 1,
    borderTopColor: color.line,
    padding: 16,
    gap: 8,
  },
  row: { flexDirection: "row", justifyContent: "space-between", gap: 12 },
  scoreRow: { flexDirection: "row", alignItems: "baseline", flexWrap: "wrap", gap: 12 },
  side: { flexDirection: "row", alignItems: "center", gap: 12 },
  serving: { width: 6, height: 6, borderRadius: 3 },
  tournaments: { gap: 8, marginTop: 8 },
  quiet: { color: color.steel70 },
});
