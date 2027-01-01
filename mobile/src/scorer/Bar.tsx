import type { ReactNode } from "react";
import { StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Button } from "@/ui/Button";
import { Text } from "@/ui/Text";
import { color } from "@/ui/theme";

type Props = {
  problem: string | null;
  canUndo: boolean;
  onUndo: () => void;
  children?: ReactNode;
};

/** Undo and whatever else the sport needs, always at the bottom. */
export function Bar({ problem, canUndo, onUndo, children }: Props) {
  const { bottom } = useSafeAreaInsets();
  return (
    <View style={{ paddingBottom: 12 + bottom, paddingHorizontal: 12, gap: 8 }}>
      {problem && (
        <Text accessibilityLiveRegion="assertive" style={{ color: color.leather }}>
          {problem}
        </Text>
      )}
      <View style={styles.row}>
        <Button kind="secondary" label="Undo" disabled={!canUndo} onPress={onUndo} style={styles.each} />
        {children}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", gap: 8 },
  each: { flex: 1 },
});
