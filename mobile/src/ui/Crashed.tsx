import { useRouter, type ErrorBoundaryProps } from "expo-router";
import { StyleSheet, View } from "react-native";

import { Button } from "./Button";
import { Text } from "./Text";
import { color } from "./theme";

/** In place of a screen that failed to draw. Without it, Android would close the app. */
export function Crashed({ error, retry }: ErrorBoundaryProps) {
  const router = useRouter();
  console.error(error);
  return (
    <View style={styles.page}>
      <Text kind="display">Something broke</Text>
      <Text>Everything you’ve scored is still saved on this phone.</Text>
      <Button label="Try again" onPress={() => void retry()} />
      <Button kind="secondary" label="My matches" onPress={() => router.replace("/matches")} />
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, justifyContent: "center", gap: 16, padding: 24, backgroundColor: color.carbon },
});
