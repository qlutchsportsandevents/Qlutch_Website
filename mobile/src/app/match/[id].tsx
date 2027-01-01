import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useState, type ComponentProps } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { hasUnsent, useMatch, type StoredMatch } from "@/lib/matches";
import { sportOf } from "@/lib/sports";
import { deleteMatch, useSyncStatus, type SyncStatus } from "@/lib/sync";
import { useAwake } from "@/lib/useAwake";
import { CricketScorer } from "@/scorer/Cricket";
import { CricketSetup } from "@/scorer/CricketSetup";
import { FootballScorer } from "@/scorer/Football";
import { NamesSheet } from "@/scorer/NamesSheet";
import { ProblemPanel } from "@/scorer/ProblemPanel";
import { RallyScorer } from "@/scorer/Rally";
import { ShareSheet } from "@/scorer/ShareSheet";
import { Button } from "@/ui/Button";
import { Sheet } from "@/ui/Sheet";
import { Text } from "@/ui/Text";
import { color } from "@/ui/theme";

export { Crashed as ErrorBoundary } from "@/ui/Crashed";

const STATUS: Record<SyncStatus, string> = {
  private: "On this phone",
  live: "Online",
  sending: "Sending",
  offline: "No signal, saved here",
  signed_out: "Sign in to send",
  outdated: "Update Qlutch to send",
  problem: "Not sent",
};

export default function MatchScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const match = useMatch(id);
  const router = useRouter();
  const home = () => router.dismissTo("/matches");
  if (!match) {
    return (
      <View style={styles.missing}>
        <Text kind="title">That match isn’t on this phone</Text>
        <Button label="My matches" onPress={home} />
      </View>
    );
  }
  return <Scorer match={match} onLeave={home} />;
}

function Scorer({ match, onLeave }: { match: StoredMatch; onLeave: () => void }) {
  useAwake();
  const { top } = useSafeAreaInsets();
  const router = useRouter();
  const status = useSyncStatus(match);
  const [open, setOpen] = useState<"share" | "menu" | "names" | null>(null);
  const close = () => setOpen(null);
  const share = () => setOpen("share");
  const cricket = match.sport === "cricket";
  const Body = cricket ? CricketScorer : match.sport === "football" ? FootballScorer : RallyScorer;
  const accent = status === "live" ? color.papaya : status === "problem" ? color.leather : color.steel70;

  return (
    <View style={[styles.page, { paddingTop: top }]}>
      <View style={styles.head}>
        <IconButton name="arrow-left" label="Back" onPress={onLeave} />
        <View style={{ flex: 1 }}>
          <Text kind="strong" numberOfLines={1}>
            {match.tournament ?? sportOf(match.sport).name}
          </Text>
          <Text kind="label" numberOfLines={1} style={{ color: accent }}>
            {STATUS[status]}
          </Text>
        </View>
        {cricket && match.toss && (
          <IconButton
            name="format-list-numbered"
            label="Scorecard"
            onPress={() => router.push({ pathname: "/match/card", params: { id: match.id } })}
          />
        )}
        <IconButton name="share-variant" label="Share" onPress={share} />
        <IconButton name="dots-vertical" label="Match options" onPress={() => setOpen("menu")} />
      </View>
      <ProblemPanel match={match} onGone={onLeave} />
      {cricket && !match.toss ? (
        <CricketSetup match={match} />
      ) : (
        <Body match={match} onShare={share} onClose={onLeave} />
      )}
      {open === "share" && <ShareSheet match={match} status={status} onClose={close} />}
      {open === "names" && <NamesSheet match={match} onClose={close} />}
      {open === "menu" && (
        <Sheet title={`${match.names.a} v ${match.names.b}`} onClose={close}>
          {match.quick && (
            <Button kind="secondary" label="Change names" onPress={() => setOpen("names")} />
          )}
          <DeleteButton match={match} onDeleted={onLeave} />
        </Sheet>
      )}
    </View>
  );
}

function DeleteButton({ match, onDeleted }: { match: StoredMatch; onDeleted: () => void }) {
  const [sure, setSure] = useState(false);
  const [problem, setProblem] = useState("");
  const online = match.quick && match.server_id !== null;
  const what = match.quick ? "Delete this match" : "Remove it from this phone";
  const warning = online
    ? "It’s deleted for everyone, and the link stops working. This can’t be undone."
    : match.quick
      ? "It’s only on this phone, so it will be gone for good."
      : hasUnsent(match)
        ? "Some of the scoring hasn’t been sent yet, and will be lost."
        : "The match stays on Qlutch. You can open it again from My matches.";
  const go = async () => {
    try {
      await deleteMatch(match.id);
      onDeleted();
    } catch {
      setProblem("That didn’t work. You need to be online to delete a shared match.");
    }
  };
  if (!sure) return <Button kind="danger" label={what} onPress={() => setSure(true)} />;
  return (
    <>
      <Text>{warning}</Text>
      <Button kind="danger" label={match.quick ? "Yes, delete it" : "Yes, remove it"} onPress={() => void go()} />
      {problem !== "" && <Text style={{ color: color.leather }}>{problem}</Text>}
    </>
  );
}

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

function IconButton({ name, label, onPress }: { name: IconName; label: string; onPress: () => void }) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      style={({ pressed }) => [styles.icon, pressed && { backgroundColor: color.panel2 }]}
    >
      <MaterialCommunityIcons name={name} size={24} color={color.steel} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: color.carbon },
  head: { flexDirection: "row", alignItems: "center", paddingHorizontal: 4, minHeight: 60 },
  icon: { width: 48, height: 48, alignItems: "center", justifyContent: "center" },
  missing: { flex: 1, justifyContent: "center", padding: 20, gap: 16, backgroundColor: color.carbon },
});
