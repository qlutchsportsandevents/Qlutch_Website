import { useState } from "react";
import * as WebBrowser from "expo-web-browser";
import { Share } from "react-native";

import { API_URL } from "@/lib/api";
import { summary } from "@/lib/derive";
import { setShared, type StoredMatch } from "@/lib/matches";
import { signIn, useUser } from "@/lib/session";
import type { SyncStatus } from "@/lib/sync";
import { Button } from "@/ui/Button";
import { Sheet } from "@/ui/Sheet";
import { Text } from "@/ui/Text";
import { color } from "@/ui/theme";

type Props = { match: StoredMatch; status: SyncStatus; onClose: () => void };

const WAITING: Partial<Record<SyncStatus, string>> = {
  sending: "Sending the latest scores…",
  offline: "No signal. The match is safe on this phone, and goes up when you’re back online.",
  outdated: "Update Qlutch to send it. The match is safe on this phone.",
  signed_out: "Sign in again to keep the live page going.",
};

/** Put a match online, and pass its link around. */
export function ShareSheet({ match, status, onClose }: Props) {
  const user = useUser();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const { names } = match;

  const start = async () => {
    setProblem(null);
    setBusy(true);
    try {
      if (user || (await signIn())) setShared(match.id);
    } catch {
      setProblem("Sign-in didn’t work. Check your signal and try again.");
    }
    setBusy(false);
  };
  const again = async () => {
    setProblem(null);
    try {
      await signIn();
    } catch {
      setProblem("Sign-in didn’t work. Check your signal and try again.");
    }
  };
  const words = `${names.a} v ${names.b}: ${summary(match).line}`;
  const send = () =>
    void Share.share({ message: match.share_url ? `${words}\n${match.share_url}` : words });

  return (
    <Sheet title="Share" onClose={onClose}>
      {match.shared ? (
        <>
          <Text>
            {match.share_url
              ? "Anyone with the link can follow this match live."
              : status === "live"
                ? "This match isn’t public yet. The organiser decides when it is."
                : "Getting your link…"}
          </Text>
          {WAITING[status] && <Text style={{ color: color.steel70 }}>{WAITING[status]}</Text>}
          {status === "signed_out" && <Button label="Sign in" onPress={() => void again()} />}
          {match.share_url && <Button label="Send the link" onPress={send} />}
        </>
      ) : (
        <>
          <Text>
            This match is only on this phone. Put it online and anyone you send the link to can
            follow it live, with the names you’ve typed in.
          </Text>
          <Button
            label={busy ? "One moment…" : user ? "Put it online" : "Sign in and put it online"}
            disabled={busy}
            onPress={() => void start()}
          />
          <Text style={{ color: color.steel70 }}>
            By putting it online you agree to{" "}
            <Text
              accessibilityRole="link"
              onPress={() => void WebBrowser.openBrowserAsync(`${API_URL}/rules/`)}
              style={{ textDecorationLine: "underline" }}
            >
              Qlutch’s rules
            </Text>
            : no abuse, and only people who are happy to be named.
          </Text>
          <Button label="Just send the score" kind="secondary" onPress={send} />
        </>
      )}
      {problem && <Text style={{ color: color.leather }}>{problem}</Text>}
    </Sheet>
  );
}
