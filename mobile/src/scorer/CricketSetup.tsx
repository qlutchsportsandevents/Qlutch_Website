/** Before a tournament cricket match: who's playing, and the toss. Needs signal, once. */
import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";

import type { Side } from "@/engine/base";
import type { CricketRules } from "@/engine/cricket";
import { ApiError } from "@/lib/api";
import { adopt, type FullServerMatch, type StoredMatch, type Toss } from "@/lib/matches";
import { authed } from "@/lib/session";
import { Button } from "@/ui/Button";
import { Chips } from "@/ui/controls";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

const SIDES = ["a", "b"] as const;

export function CricketSetup({ match }: { match: StoredMatch }) {
  const size = (match.rules as CricketRules).players_per_side;
  const [picked, setPicked] = useState<Record<Side, number[]>>(() => ({
    a: likely(match, "a", size),
    b: likely(match, "b", size),
  }));
  const [toss, setToss] = useState<Partial<Toss>>({});
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const flip = (side: Side, id: number) =>
    setPicked((now) => ({
      ...now,
      [side]: now[side].includes(id) ? now[side].filter((p) => p !== id) : [...now[side], id],
    }));
  const start = async () => {
    setBusy(true);
    setProblem(null);
    try {
      const body = { ...picked, toss: toss.side, decision: toss.decision };
      adopt(await authed<FullServerMatch>(`/matches/${match.server_id}/setup/`, { method: "POST", body }));
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        // Someone else has started it: carry on from there.
        adopt(await authed<FullServerMatch>(`/matches/${match.server_id}/`));
        return;
      }
      setProblem(
        error instanceof ApiError ? error.message : "You need signal to record the toss. Try again.",
      );
      setBusy(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.page}>
      {SIDES.map((side) => (
        <View key={side} style={styles.side}>
          <Text kind="title">{match.names[side]}</Text>
          <Text style={{ color: picked[side].length === size ? color.steel70 : color.papaya }}>
            {picked[side].length} of {size} picked, in batting order
          </Text>
          {match.pool[side].map((p) => {
            const place = picked[side].indexOf(p.id);
            return (
              <Pressable
                key={p.id}
                accessibilityRole="checkbox"
                accessibilityLabel={place >= 0 ? `${p.name}, number ${place + 1}` : p.name}
                accessibilityState={{ checked: place >= 0 }}
                onPress={() => flip(side, p.id)}
                style={[styles.player, place >= 0 && styles.on]}
              >
                <Text kind="strong" style={styles.place}>
                  {place >= 0 ? place + 1 : ""}
                </Text>
                <Text kind={place >= 0 ? "strong" : "body"} style={{ flex: 1 }}>
                  {p.name}
                </Text>
              </Pressable>
            );
          })}
          {match.pool[side].length === 0 && <Text>No players on this team’s list yet.</Text>}
        </View>
      ))}
      <Chips
        label="Who won the toss?"
        value={toss.side}
        onChange={(side) => setToss({ ...toss, side })}
        options={SIDES.map((s) => ({ value: s, label: match.names[s] }))}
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
      {problem && <Text style={{ color: color.leather }}>{problem}</Text>}
      <Button
        label={busy ? "Starting…" : "Start the match"}
        disabled={busy || !toss.side || !toss.decision}
        onPress={() => void start()}
      />
    </ScrollView>
  );
}

/** What the captain picked. Failing that, everyone, if there's nobody to leave out. */
function likely(match: StoredMatch, side: Side, size: number): number[] {
  if (match.picked[side].length) return match.picked[side];
  const pool = match.pool[side];
  return pool.length <= size ? pool.map((p) => p.id) : [];
}

const styles = StyleSheet.create({
  page: { padding: 16, paddingBottom: 40, gap: 24 },
  side: { gap: 4 },
  player: {
    minHeight: 48,
    paddingHorizontal: 14,
    flexDirection: "row",
    alignItems: "center",
    borderRadius: radius.machined,
    backgroundColor: color.panel,
  },
  on: { backgroundColor: color.panel3 },
  place: { width: 32, color: color.papaya },
});
