import * as Haptics from "expo-haptics";
import { Platform } from "react-native";

const quietly = (run: () => Promise<void>) => () => {
  if (Platform.OS !== "web") run().catch(() => {}); // a phone without a motor is fine
};

/** A light tick for every point or ball. */
export const tick = quietly(() => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light));
/** A game, a wicket, a goal, the match. */
export const thump = quietly(() =>
  Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success),
);
/** That wasn't allowed. */
export const refuse = quietly(() =>
  Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error),
);
