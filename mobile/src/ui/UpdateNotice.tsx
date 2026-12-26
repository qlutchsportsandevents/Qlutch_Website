import { Linking, StyleSheet, View } from "react-native";

import { outdated } from "@/lib/api";
import { useStore } from "@/lib/store";

import { Button } from "./Button";
import { Text } from "./Text";
import { color, radius } from "./theme";

const STORE = "https://play.google.com/store/apps/details?id=in.qlutch.app";

/** Shown once the server has said this version is too old. */
export function UpdateNotice() {
  if (!useStore(outdated)) return null;
  return (
    <View style={styles.panel}>
      <Text kind="title">Update Qlutch</Text>
      <Text>
        This version is too old to go online. You can still score, and your matches are safe on this
        phone.
      </Text>
      <Button label="Open Google Play" onPress={() => void Linking.openURL(STORE)} />
    </View>
  );
}

const styles = StyleSheet.create({
  panel: { padding: 16, gap: 10, borderRadius: radius.machined, backgroundColor: color.panel },
});
