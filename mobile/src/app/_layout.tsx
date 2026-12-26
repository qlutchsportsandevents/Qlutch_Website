// One weight per import: the package index would bundle all eighteen.
import { Saira_400Regular } from "@expo-google-fonts/saira/400Regular";
import { Saira_600SemiBold } from "@expo-google-fonts/saira/600SemiBold";
import { SairaCondensed_800ExtraBold } from "@expo-google-fonts/saira-condensed/800ExtraBold";
import { useFonts } from "expo-font";
import { Stack } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { StatusBar } from "expo-status-bar";
import { useEffect } from "react";

import { startReminders } from "@/lib/reminders";
import { startSyncing } from "@/lib/sync";
import { color } from "@/ui/theme";

export { Crashed as ErrorBoundary } from "@/ui/Crashed";

void SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [loaded, error] = useFonts({
    Saira_400Regular,
    Saira_600SemiBold,
    SairaCondensed_800ExtraBold,
  });
  const ready = loaded || error !== null; // without the fonts the app still works

  useEffect(() => {
    if (ready) void SplashScreen.hideAsync();
  }, [ready]);

  useEffect(startSyncing, []);
  // A tapped reminder opens a screen, so there have to be screens first.
  useEffect(() => (ready ? startReminders() : undefined), [ready]);

  if (!ready) return null;
  return (
    <>
      <StatusBar style="light" />
      <Stack
        screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.carbon } }}
      />
    </>
  );
}
