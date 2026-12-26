import { Pressable, StyleSheet, type StyleProp, type ViewStyle } from "react-native";

import { Text } from "./Text";
import { color, radius } from "./theme";

type Kind = "primary" | "secondary" | "danger";
type Props = {
  label: string;
  onPress: () => void;
  kind?: Kind;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
};

const LOOK: Record<Kind, { back: string; text: string }> = {
  primary: { back: color.papaya, text: color.papayaInk },
  secondary: { back: color.panel2, text: color.steel },
  danger: { back: color.panel2, text: color.leather },
};

export function Button({ label, onPress, kind = "primary", disabled = false, style }: Props) {
  const look = LOOK[kind];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        { backgroundColor: look.back },
        pressed && styles.pressed,
        disabled && styles.off,
        style,
      ]}
    >
      <Text kind="strong" style={{ color: look.text, textAlign: "center" }}>
        {label}
      </Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: 52,
    paddingHorizontal: 16,
    borderRadius: radius.machined,
    alignItems: "center",
    justifyContent: "center",
  },
  pressed: { opacity: 0.8, transform: [{ scale: 0.98 }] },
  off: { opacity: 0.4 },
});
