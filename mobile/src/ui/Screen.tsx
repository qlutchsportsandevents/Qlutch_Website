import MaterialCommunityIcons from "@expo/vector-icons/MaterialCommunityIcons";
import { useRouter } from "expo-router";
import type { ReactNode } from "react";
import {
  KeyboardAvoidingView,
  Pressable,
  ScrollView,
  StyleSheet,
  type ScrollViewProps,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Text } from "./Text";
import { color } from "./theme";
import { UpdateNotice } from "./UpdateNotice";

type Props = {
  title: string;
  children: ReactNode;
  /** Show a back arrow above the title. */
  back?: boolean;
  refreshControl?: ScrollViewProps["refreshControl"];
};

/** A scrolling page with a big title, clear of the status bar and the keyboard. */
export function Screen({ title, children, back = false, refreshControl }: Props) {
  const { top, bottom } = useSafeAreaInsets();
  const router = useRouter();
  return (
    <KeyboardAvoidingView behavior="padding" style={styles.page}>
      <ScrollView
        contentContainerStyle={[
          styles.content,
          { paddingTop: top + (back ? 4 : 20), paddingBottom: bottom + 32 },
        ]}
        keyboardShouldPersistTaps="handled"
        refreshControl={refreshControl}
      >
        {back && (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Back"
            onPress={() => router.back()}
            style={styles.back}
          >
            <MaterialCommunityIcons name="arrow-left" size={24} color={color.steel} />
          </Pressable>
        )}
        <Text kind="display" accessibilityRole="header">
          {title}
        </Text>
        <UpdateNotice />
        {children}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: color.carbon },
  content: { paddingHorizontal: 16, gap: 16 },
  back: { width: 48, height: 48, marginLeft: -12, marginBottom: -8, alignItems: "center", justifyContent: "center" },
});
