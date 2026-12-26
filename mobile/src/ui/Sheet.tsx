import type { ReactNode } from "react";
import { KeyboardAvoidingView, Modal, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { Text } from "./Text";
import { color, radius } from "./theme";

type Props = { title: string; onClose: () => void; children: ReactNode };

/** Choices that slide up from the bottom, in reach of a thumb. Mount it to open it. */
export function Sheet({ title, onClose, children }: Props) {
  const { bottom } = useSafeAreaInsets();
  return (
    <Modal transparent animationType="slide" onRequestClose={onClose} statusBarTranslucent>
      <KeyboardAvoidingView behavior="padding" style={styles.fill}>
        <Pressable style={styles.fill} accessibilityLabel="Close" onPress={onClose} />
        <View style={styles.sheet}>
          <View style={styles.head}>
            <Text kind="title" accessibilityRole="header" style={{ flex: 1 }}>
              {title}
            </Text>
            <Pressable accessibilityRole="button" onPress={onClose} style={styles.close}>
              <Text kind="strong" style={{ color: color.steel70 }}>
                Close
              </Text>
            </Pressable>
          </View>
          <ScrollView
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={[styles.content, { paddingBottom: 20 + bottom }]}
          >
            {children}
          </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1 },
  sheet: {
    maxHeight: "85%",
    backgroundColor: color.panel,
    borderTopWidth: 1,
    borderTopColor: color.line,
    borderTopLeftRadius: radius.key,
    borderTopRightRadius: radius.key,
    boxShadow: "0 -12px 60px rgba(0,0,0,0.8)",
  },
  head: { flexDirection: "row", alignItems: "center", paddingLeft: 16, paddingTop: 8 },
  close: { minHeight: 48, justifyContent: "center", paddingHorizontal: 16 },
  content: { paddingHorizontal: 16, paddingTop: 4, gap: 16 },
});
