import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { useRouter } from "expo-router";
import { Pressable, StyleSheet, View } from "react-native";

import { inProgress, summary } from "@/lib/derive";
import { useMatches } from "@/lib/matches";
import { SPORTS } from "@/lib/sports";
import { MatchRow } from "@/ui/MatchRow";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

export default function Score() {
  const router = useRouter();
  // The one you're most likely in the middle of.
  const current = useMatches().find(inProgress);
  return (
    <Screen title="Score a match">
      {current && (
        <View style={{ gap: 8 }}>
          <Text kind="label">Carry on</Text>
          <MatchRow
            live
            sport={current.sport}
            title={`${current.names.a} v ${current.names.b}`}
            line={summary(current).line}
            onPress={() => router.push({ pathname: "/match/[id]", params: { id: current.id } })}
          />
        </View>
      )}
      <View style={{ gap: 8 }}>
        <Text kind="label">New match</Text>
        <View style={styles.list}>
          {SPORTS.map((s) => (
            <Pressable
              key={s.id}
              accessibilityRole="button"
              accessibilityLabel={`New ${s.name.toLowerCase()} match`}
              onPress={() => router.push({ pathname: "/new/[sport]", params: { sport: s.id } })}
              style={({ pressed }) => [styles.row, pressed && { backgroundColor: color.panel3 }]}
            >
              <MaterialCommunityIcons name={s.icon} size={28} color={color.steel} />
              <Text kind="title" style={{ flex: 1 }}>
                {s.name}
              </Text>
              <MaterialCommunityIcons name="chevron-right" size={24} color={color.steel55} />
            </Pressable>
          ))}
        </View>
      </View>
      <Text style={{ color: color.steel70 }}>
        Works without signal and without an account. Everything is saved on this phone as you go.
      </Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  list: { gap: 2, borderRadius: radius.machined, overflow: "hidden" },
  row: {
    minHeight: 68,
    paddingHorizontal: 16,
    flexDirection: "row",
    alignItems: "center",
    gap: 16,
    backgroundColor: color.panel,
  },
});
