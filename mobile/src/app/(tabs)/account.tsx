import Constants from "expo-constants";
import * as WebBrowser from "expo-web-browser";
import { useState } from "react";
import { StyleSheet, View } from "react-native";

import { API_URL } from "@/lib/api";
import { deleteAccount, signIn, signOut, useUser } from "@/lib/session";
import { Button } from "@/ui/Button";
import { Screen } from "@/ui/Screen";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

export default function Account() {
  const user = useUser();
  const [busy, setBusy] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const go = async (work: () => Promise<unknown>, failed: string) => {
    setBusy(true);
    setMessage(null);
    try {
      await work();
    } catch {
      setMessage(failed);
    }
    setBusy(false);
  };
  const remove = () =>
    go(async () => {
      await deleteAccount();
      setDeleting(false);
      setMessage("Your account has been deleted.");
    }, "That didn’t work. Check your signal and try again.");
  const page = (path: string) => void WebBrowser.openBrowserAsync(API_URL + path);

  return (
    <Screen title="Account">
      {message && <Text accessibilityLiveRegion="polite">{message}</Text>}
      {user ? (
        <View style={styles.panel}>
          <Text kind="title">{user.name}</Text>
          <Text style={styles.quiet}>{user.email}</Text>
          <Button kind="secondary" label="Your profile and teams" onPress={() => page("/me/")} />
          <Button kind="secondary" label="Sign out" onPress={signOut} />
        </View>
      ) : (
        <View style={styles.panel}>
          <Text kind="title">Sign in to share matches</Text>
          <Text style={styles.quiet}>
            Put your matches online for anyone to follow, and score the tournaments you’ve been asked
            to. You don’t need an account to score on this phone.
          </Text>
          <Button
            label={busy ? "One moment…" : "Sign in"}
            disabled={busy}
            onPress={() => void go(signIn, "Sign-in didn’t work. Check your signal and try again.")}
          />
        </View>
      )}
      <View style={{ gap: 8 }}>
        <Button kind="secondary" label="Privacy" onPress={() => page("/privacy/")} />
        <Button kind="secondary" label="Rules" onPress={() => page("/rules/")} />
        {user && !deleting && (
          <Button kind="danger" label="Delete my account" onPress={() => setDeleting(true)} />
        )}
      </View>
      {user && deleting && (
        <View style={styles.panel}>
          <Text kind="title">Delete your account?</Text>
          <Text>
            Your sign-in, your profile and the quick matches you put online are deleted straight away.
            Tournament scorecards stay, with your name taken off. This can’t be undone.
          </Text>
          <Text style={styles.quiet}>Matches saved on this phone stay on this phone.</Text>
          <Button
            kind="danger"
            label={busy ? "Deleting…" : "Yes, delete my account"}
            disabled={busy}
            onPress={() => void remove()}
          />
          <Button kind="secondary" label="Keep it" onPress={() => setDeleting(false)} />
        </View>
      )}
      <Text kind="label">Version {Constants.expoConfig?.version}</Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  panel: { padding: 16, gap: 10, borderRadius: radius.machined, backgroundColor: color.panel },
  quiet: { color: color.steel70 },
});
