// What to send so the server's copy of a match becomes the phone's. The other half of
// matches/sync.py, which decides whether to accept it. No network here, so it can be tested.

export type Logged = { id: string };

export type SyncState<E extends Logged> = {
  events: E[];
  /** The server's log as it last told us, in order. */
  synced: string[];
  /** Every id ever put in a request since then, whether or not a reply came back. */
  sent: string[];
};

export type SyncRequest<E extends Logged> = { after: string | null; events: E[]; undo: string[] };

/** Events per request. The server takes 600. */
const BATCH = 400;

/** The next request, or null if the server already has everything. */
export function nextRequest<E extends Logged>(s: SyncState<E>): SyncRequest<E> | null {
  let same = 0;
  while (
    same < s.synced.length &&
    same < s.events.length &&
    s.synced[same] === s.events[same].id
  ) {
    same += 1;
  }
  // A request whose reply was lost may still have arrived. So anything we ever sent and have
  // since undone is named, or the server would take it for somebody else's scoring.
  const here = new Set(s.events.map((e) => e.id));
  const undo = [...new Set([...s.synced, ...s.sent])].filter((id) => !here.has(id));
  if (same === s.synced.length && same === s.events.length && !undo.length) return null;
  return {
    after: same ? s.synced[same - 1] : null,
    events: s.events.slice(same, same + BATCH),
    undo,
  };
}

/** Our record of the server's log once it has accepted `request`. */
export function accepted<E extends Logged>(synced: string[], request: SyncRequest<E>): string[] {
  const base = request.after === null ? 0 : synced.indexOf(request.after) + 1;
  return [...synced.slice(0, base), ...request.events.map((e) => e.id)];
}
