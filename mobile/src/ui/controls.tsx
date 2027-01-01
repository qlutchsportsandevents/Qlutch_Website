/** Form controls, all at least 48 high. */
import { Pressable, StyleSheet, Switch, TextInput, View, type TextInputProps } from "react-native";

import { Text } from "./Text";
import { color, font, radius } from "./theme";

type ChipsProps<T> = {
  label?: string;
  options: readonly { value: T; label: string }[];
  value: T | null | undefined;
  onChange: (value: T) => void;
};

/** Pick one of a few. */
export function Chips<T extends string | number | boolean>(props: ChipsProps<T>) {
  const { label, options, value, onChange } = props;
  return (
    <View style={styles.group} accessibilityRole="radiogroup" accessibilityLabel={label}>
      {label && <Text kind="label">{label}</Text>}
      <View style={styles.chips}>
        {options.map((o) => {
          const on = o.value === value;
          return (
            <Pressable
              key={String(o.value)}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              onPress={() => onChange(o.value)}
              style={[styles.chip, on && styles.chipOn]}
            >
              <Text kind="strong" style={{ color: on ? color.carbon : color.steel }}>
                {o.label}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

type StepperProps = {
  label: string;
  value: number;
  min: number;
  max: number;
  onChange: (value: number) => void;
};

export function Stepper({ label, value, min, max, onChange }: StepperProps) {
  const step = (by: number) => onChange(Math.min(max, Math.max(min, value + by)));
  const key = (sign: string, by: number, off: boolean) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={by > 0 ? `More: ${label}` : `Fewer: ${label}`}
      disabled={off}
      onPress={() => step(by)}
      style={({ pressed }) => [styles.step, pressed && styles.pressed, off && styles.off]}
    >
      <Text kind="title">{sign}</Text>
    </Pressable>
  );
  return (
    <View style={styles.line}>
      <Text style={{ flex: 1 }}>{label}</Text>
      {key("−", -1, value <= min)}
      <Text kind="title" style={styles.number} accessibilityLiveRegion="polite">
        {value}
      </Text>
      {key("+", 1, value >= max)}
    </View>
  );
}

type ToggleProps = { label: string; value: boolean; onChange: (value: boolean) => void };

export function Toggle({ label, value, onChange }: ToggleProps) {
  return (
    <View style={styles.line}>
      <Text style={{ flex: 1 }}>{label}</Text>
      <Switch
        accessibilityLabel={label}
        value={value}
        onValueChange={onChange}
        trackColor={{ true: color.papaya, false: color.panel3 }}
        thumbColor={color.steel}
      />
    </View>
  );
}

export function Field({ label, style, ...rest }: TextInputProps & { label: string }) {
  return (
    <View style={styles.group}>
      <Text kind="label">{label}</Text>
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={color.steel55}
        selectionColor={color.papaya}
        autoCorrect={false}
        maxFontSizeMultiplier={1.5}
        {...rest}
        style={[styles.field, style]}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  group: { gap: 8 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: {
    minHeight: 48,
    minWidth: 48,
    paddingHorizontal: 16,
    justifyContent: "center",
    alignItems: "center",
    borderRadius: radius.machined,
    backgroundColor: color.panel2,
  },
  chipOn: { backgroundColor: color.steel },
  line: { minHeight: 52, flexDirection: "row", alignItems: "center", gap: 8 },
  step: {
    width: 52,
    height: 48,
    alignItems: "center",
    justifyContent: "center",
    borderRadius: radius.machined,
    backgroundColor: color.panel2,
  },
  number: { minWidth: 40, textAlign: "center" },
  pressed: { backgroundColor: color.panel3 },
  off: { opacity: 0.35 },
  field: {
    minHeight: 52,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderRadius: radius.machined,
    borderWidth: 1,
    borderColor: color.line,
    backgroundColor: color.panel2,
    color: color.steel,
    fontFamily: font.body,
    fontSize: 16,
  },
});
