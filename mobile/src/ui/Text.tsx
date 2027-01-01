import { Text as RNText, StyleSheet, type TextProps } from "react-native";

import { color, font } from "./theme";

type Kind = "display" | "title" | "body" | "strong" | "label" | "score";

/** How far the phone's text-size setting may stretch each kind. The score is already as big as
 * its place allows; words can grow by half before the scorer's buttons run out of room. */
const GROWS: Record<Kind, number> = {
  score: 1,
  display: 1.1,
  title: 1.2,
  label: 1.4,
  body: 1.5,
  strong: 1.5,
};

/** All text in the app. Numbers line up (tabular figures) everywhere. */
export function Text({ kind = "body", style, ...rest }: TextProps & { kind?: Kind }) {
  return <RNText maxFontSizeMultiplier={GROWS[kind]} {...rest} style={[styles.base, styles[kind], style]} />;
}

const styles = StyleSheet.create({
  base: { color: color.steel, fontVariant: ["tabular-nums"] },
  display: { fontFamily: font.display, fontSize: 40, lineHeight: 42, textTransform: "uppercase" },
  title: { fontFamily: font.display, fontSize: 22, lineHeight: 26, textTransform: "uppercase" },
  score: { fontFamily: font.display, fontSize: 56, lineHeight: 60 },
  body: { fontFamily: font.body, fontSize: 16, lineHeight: 24 },
  strong: { fontFamily: font.strong, fontSize: 16, lineHeight: 22 },
  label: {
    fontFamily: font.strong,
    fontSize: 12,
    lineHeight: 16,
    letterSpacing: 1.4,
    textTransform: "uppercase",
    color: color.steel70,
  },
});
