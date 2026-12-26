import { useFocusEffect, useRouter } from "expo-router";
import { useCallback, useState } from "react";
import { RefreshControl, View } from "react-native";

import { summary } from "@/lib/derive";
import { adopt, useMatches, type FullServerMatch, type ServerMatch } from "@/lib/matches";
import { remindOf, setReminders, useReminders } from "@/lib/reminders";
import { reminders } from "@/lib/reminderPlan";
import { authed, useUser } from "@/lib/session";
import { Button } from "@/ui/Button";
import { Toggle } from "@/ui/controls";
import { MatchRow } from "@/ui/MatchRow";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color } from "@/ui/theme";

export default function Matches() {
  const router = useRouter();
  const user = useUser();
  const here = useMatches();
  const [online, setOnline] = useState<ServerMatch[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const [pulling, setPulling] = useState(false);
  const open = (id: string) => router.push({ pathname: "/match/[id]", params: { id } });

  const load = useCallback(async () => {
    if (!user) return setOnline([]);
    try {
      const { matches } = await authed<{ matches: ServerMatch[] }>("/matches/");
      setOnline(matches);
      void remindOf(matches);
      setProblem(null);
    } catch {
      setProblem("Couldn’t check for matches you’ve been asked to score.");
    }
  }, [user]);
  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );
  const pull = async () => {
    setPulling(true);
    await load();
    setPulling(false);
  };
  /** Bring a match from the server onto this phone, to score it here. */
  const bring = async (id: number) => {
    try {
      open(adopt(await authed<FullServerMatch>(`/matches/${id}/`)));
    } catch {
      setProblem("Couldn’t open that match. Check your signal and try again.");
    }
  };

  const known = new Set(here.map((m) => m.server_id));
  const elsewhere = online.filter((m) => !known.has(m.id));
  const finished = (m: ServerMatch) => m.status === "completed" || m.status === "abandoned";
  const lists: [string, ServerMatch[]][] = [
    // What's being played comes first; the rest stay in the order they're played.
    ["To score", elsewhere.filter((m) => !finished(m)).sort((a, b) => playing(b) - playing(a))],
    ["Finished", elsewhere.filter(finished)],
  ];
  const list = ([title, matches]: (typeof lists)[number]) =>
    matches.length > 0 && (
      <View key={title} style={{ gap: 4 }}>
        <Text kind="label" style={{ marginBottom: 4 }}>
          {title}
        </Text>
        {matches.map((m) => (
          <MatchRow
            key={m.id}
            sport={m.sport}
            note={m.tournament ?? undefined}
            title={`${m.a.name} v ${m.b.name}`}
            line={m.result_text || when(m)}
            live={playing(m) === 1}
            onPress={() => void bring(m.id)}
          />
        ))}
      </View>
    );

  return (
    <Screen
      title="My matches"
      refreshControl={
        user ? <RefreshControl refreshing={pulling} onRefresh={pull} tintColor={color.papaya} /> : undefined
      }
    >
      {problem && <Text style={{ color: color.steel70 }}>{problem}</Text>}
      {list(lists[0])}
      <Reminders matches={online} />
      {here.length > 0 && (
        <View style={{ gap: 4 }}>
          <Text kind="label" style={{ marginBottom: 4 }}>
            On this phone
          </Text>
          {here.map((m) => {
            const { status, line } = summary(m);
            return (
              <MatchRow
                key={m.id}
                sport={m.sport}
                note={m.tournament ?? undefined}
                title={`${m.names.a} v ${m.names.b}`}
                line={line}
                live={status === "live"}
                // A match shared from the server may have moved on since it was last open.
                onPress={() => (m.server_id && !m.quick && user ? void reopen(m.id, m.server_id, open) : open(m.id))}
              />
            );
          })}
        </View>
      )}
      {list(lists[1])}
      {here.length === 0 && elsewhere.length === 0 && (
        <View style={{ gap: 12 }}>
          <Text style={{ color: color.steel70 }}>Matches you score are kept here.</Text>
          <Button label="Score a match" onPress={() => router.navigate("/score")} />
        </View>
      )}
    </Screen>
  );
}

/** Offered once there's a match to be reminded of, and kept in sight while it's on. */
function Reminders({ matches }: { matches: ServerMatch[] }) {
  const on = useReminders();
  const [refused, setRefused] = useState(false);
  const [now] = useState(() => Date.now());
  if (!on && !reminders(matches, now).length) return null;
  return (
    <View style={{ gap: 4 }}>
      <Toggle
        label="Remind me about an hour before I score"
        value={on}
        onChange={(next) => void setReminders(next, matches).then((ok) => setRefused(!ok))}
      />
      {refused && (
        <Text accessibilityLiveRegion="polite" style={{ color: color.steel70 }}>
          Notifications are off for Qlutch. Turn them on in your phone’s settings first.
        </Text>
      )}
    </View>
  );
}

const playing = (m: ServerMatch) =>
  Number(m.status === "live" || m.status === "innings_break");

async function reopen(id: string, serverId: number, open: (id: string) => void): Promise<void> {
  try {
    adopt(await authed<FullServerMatch>(`/matches/${serverId}/`));
  } catch {
    // No signal: what's on the phone is good enough to carry on with.
  }
  open(id);
}

function when(m: ServerMatch): string {
  if (m.status === "live") return "Being played now";
  if (!m.scheduled_at) return "Time to be set";
  return new Date(m.scheduled_at).toLocaleString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}
