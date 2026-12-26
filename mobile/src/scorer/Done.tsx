import { StyleSheet, View } from "react-native";

import { Button } from "@/ui/Button";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

type Props = { result: string; detail?: string; onShare: () => void; onClose: () => void };

/** The end of a match. Undo stays in the bar below, in case the last tap was wrong. */
export function Done({ result, detail, onShare, onClose }: Props) {
  return (
    <View style={styles.panel} accessibilityLiveRegion="polite">
      <Text kind="label">Result</Text>
      <Text kind="display">{result}</Text>
      {detail && <Text style={{ color: color.steel70 }}>{detail}</Text>}
      <View style={{ gap: 8, marginTop: 12 }}>
        <Button label="Share the result" onPress={onShare} />
        <Button label="Back to my matches" kind="secondary" onPress={onClose} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  panel: {
    margin: 12,
    padding: 20,
    gap: 8,
    borderRadius: radius.machined,
    backgroundColor: color.panel,
  },
});
