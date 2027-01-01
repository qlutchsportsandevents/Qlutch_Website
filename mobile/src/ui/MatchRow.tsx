import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { Pressable, StyleSheet, View } from "react-native";

import { sportOf } from "@/lib/sports";

import { Text } from "./Text";
import { color, radius } from "./theme";

type Props = {
  sport: string;
  title: string;
  line: string;
  note?: string;
  live?: boolean;
  onPress: () => void;
};

export function MatchRow({ sport, title, line, note, live, onPress }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={[note, title, line].filter(Boolean).join(". ")}
      onPress={onPress}
      style={({ pressed }) => [styles.row, live && styles.live, pressed && { backgroundColor: color.panel2 }]}
    >
      <MaterialCommunityIcons name={sportOf(sport).icon} size={24} color={live ? color.papaya : color.steel70} />
      <View style={{ flex: 1, gap: 2 }}>
        {note ? (
          <Text kind="label" numberOfLines={1}>
            {note}
          </Text>
        ) : null}
        <Text kind="strong" numberOfLines={2}>
          {title}
        </Text>
        <Text style={styles.line}>{line}</Text>
      </View>
      <MaterialCommunityIcons name="chevron-right" size={22} color={color.steel55} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: {
    minHeight: 72,
    paddingHorizontal: 14,
    paddingVertical: 12,
    flexDirection: "row",
    alignItems: "center",
    gap: 14,
    borderRadius: radius.machined,
    borderLeftWidth: 4,
    borderLeftColor: "transparent",
    backgroundColor: color.panel,
  },
  live: { borderLeftColor: color.papaya },
  line: { color: color.steel70, fontSize: 15, lineHeight: 21 },
});
