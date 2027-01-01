import { StyleSheet, View } from "react-native";

import { summary } from "@/lib/derive";
import { keepMine, patch, takeTheirs, theirCopy, type StoredMatch } from "@/lib/matches";
import { deleteMatch, syncAll } from "@/lib/sync";
import { Button } from "@/ui/Button";
import { Text } from "@/ui/Text";
import { color, radius } from "@/ui/theme";

/** Something about this match can't be sent. The scoring here is safe either way. */
export function ProblemPanel({ match, onGone }: { match: StoredMatch; onGone: () => void }) {
  const { problem } = match;
  if (!problem) return null;
  if (problem.kind === "conflict") {
    return (
      <View style={styles.panel}>
        <Text kind="title">Someone else scored this too</Text>
        <Text>Which score is right? The other one will be replaced.</Text>
        <Button
          kind="secondary"
          label={`Theirs: ${summary(theirCopy(match)).line}`}
          onPress={() => takeTheirs(match.id)}
        />
        <Button
          kind="secondary"
          label={`Mine: ${summary(match).line}`}
          onPress={() => keepMine(match.id)}
        />
      </View>
    );
  }
  return (
    <View style={styles.panel}>
      <Text kind="title">Not going online</Text>
      <Text>{problem.message} It’s still safe on this phone.</Text>
      {problem.kind === "refused" && (
        <Button kind="secondary" label="Try again" onPress={() => retry(match)} />
      )}
      {match.quick ? (
        <Button
          kind="secondary"
          label="Keep it on this phone only"
          onPress={() =>
            patch(match.id, { shared: false, problem: null, server_id: null, share_url: null })
          }
        />
      ) : (
        <Button
          kind="danger"
          label="Remove it from this phone"
          onPress={() => void deleteMatch(match.id).then(onGone)}
        />
      )}
    </View>
  );
}

const retry = (match: StoredMatch) => {
  patch(match.id, { problem: null });
  syncAll();
};

const styles = StyleSheet.create({
  panel: {
    marginHorizontal: 12,
    marginBottom: 8,
    padding: 16,
    gap: 8,
    borderRadius: radius.machined,
    borderLeftWidth: 4,
    borderLeftColor: color.leather,
    backgroundColor: color.panel,
  },
});
