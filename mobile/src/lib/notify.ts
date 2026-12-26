/** Notifications this phone shows itself, at a time it was given. Nothing comes from a server. */
import * as Notifications from "expo-notifications";
import { AndroidImportance } from "expo-notifications";

import type { Reminder } from "./reminderPlan";

const CHANNEL = "reminders";

export async function allowed(): Promise<boolean> {
  // Android only asks once an app has a channel to show them in.
  await Notifications.setNotificationChannelAsync(CHANNEL, {
    name: "Match reminders",
    importance: AndroidImportance.HIGH,
  });
  return (await Notifications.requestPermissionsAsync()).granted;
}

export async function scheduled(): Promise<Reminder[]> {
  const all = await Notifications.getAllScheduledNotificationsAsync();
  return all.map(({ identifier, content }) => ({
    id: identifier,
    at: Number(content.data?.at),
    title: content.title ?? "",
    body: content.body ?? "",
  }));
}

export async function schedule({ id, at, title, body }: Reminder): Promise<void> {
  await Notifications.scheduleNotificationAsync({
    identifier: id,
    content: { title, body, data: { at } },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.DATE,
      date: at,
      channelId: CHANNEL,
    },
  });
}

export const cancel = (id: string): Promise<void> =>
  Notifications.cancelScheduledNotificationAsync(id);

/** Show them while the app is open too, and say when one is tapped. */
export function listen(onTap: () => void): () => void {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowBanner: true,
      shouldShowList: true,
      shouldPlaySound: true,
      shouldSetBadge: false,
    }),
  });
  if (Notifications.getLastNotificationResponse()) {
    Notifications.clearLastNotificationResponse(); // the tap that opened the app
    onTap();
  }
  const taps = Notifications.addNotificationResponseReceivedListener(onTap);
  return () => taps.remove();
}
