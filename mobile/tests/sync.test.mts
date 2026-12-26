// Two phones and a server that loses replies, delays requests and gets undone on. The server
// here is matches/sync.py's rule (`plan`) in a few lines.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  accepted,
  nextRequest,
  type Logged,
  type SyncRequest,
  type SyncState,
} from '../src/lib/syncPlan.ts';

type Sent = SyncRequest<Logged> & { from: Phone; number: number };

class Server {
  log: string[] = [];
  undone = new Set<string>();

  seen = new Map<Phone, number>();

  /** False means refused: nothing changed. */
  take({ after, events, undo, from, number }: Sent): boolean {
    if (number <= (this.seen.get(from) ?? 0)) return false; // held up on the way
    this.seen.set(from, number);
    const base = after === null ? 0 : this.log.indexOf(after) + 1;
    if (after !== null && base === 0) return false;
    const ids = events.map((e) => e.id);
    const tail = this.log.slice(base);
    let same = 0;
    while (same < tail.length && same < ids.length && tail[same] === ids[same]) same += 1;
    const drop = tail.slice(same);
    if (drop.some((id) => !undo.includes(id))) return false;
    if (ids.slice(same).some((id) => this.undone.has(id))) return false;
    drop.forEach((id) => this.undone.add(id));
    this.log = [...this.log.slice(0, base + same), ...ids.slice(same)];
    return true;
  }
}

class Phone {
  state: SyncState<Logged> = { events: [], synced: [], sent: [] };
  static count = 0;

  tap() {
    this.state.events.push({ id: `e${(Phone.count += 1)}` });
  }
  undo() {
    this.state.events.pop();
  }
  number = 0;

  request(): Sent | null {
    const request = nextRequest(this.state);
    if (!request) return null;
    this.state.sent.push(...request.events.map((e) => e.id));
    return { ...structuredClone(request), from: this, number: (this.number += 1) };
  }
  heard(request: SyncRequest<Logged>) {
    this.state.synced = accepted(this.state.synced, request);
    this.state.sent = [];
  }
  get ids() {
    return this.state.events.map((e) => e.id);
  }
}

test('nothing to send when both agree', () => {
  assert.equal(nextRequest({ events: [], synced: [], sent: [] }), null);
  assert.equal(nextRequest({ events: [{ id: 'x' }], synced: ['x'], sent: [] }), null);
});

test('a long match goes in batches', () => {
  const server = new Server();
  const phone = new Phone();
  for (let i = 0; i < 1000; i += 1) phone.tap();
  let requests = 0;
  for (let r = phone.request(); r; r = phone.request()) {
    assert.ok(server.take(r));
    phone.heard(r);
    requests += 1;
  }
  assert.equal(requests, 3);
  assert.deepEqual(server.log, phone.ids);
});

test('one phone never conflicts with itself, whatever the network does', () => {
  // A small, repeatable random source.
  let seed = 42;
  const random = () => {
    seed = (seed * 1103515245 + 12345) % 2147483648;
    return seed / 2147483648;
  };
  for (let game = 0; game < 300; game += 1) {
    const server = new Server();
    const phone = new Phone();
    const late: Sent[] = [];
    for (let step = 0; step < 60; step += 1) {
      const roll = random();
      if (roll < 0.5) phone.tap();
      else if (roll < 0.7) phone.undo();
      else {
        const request = phone.request();
        if (!request) continue;
        const luck = random();
        if (luck < 0.2) continue; // never arrived
        if (luck < 0.35) {
          late.push(request); // will turn up later, out of order
          continue;
        }
        assert.ok(server.take(request), `game ${game}, step ${step}`);
        if (luck < 0.6) continue; // arrived, but the reply was lost
        phone.heard(request);
      }
      if (late.length && random() < 0.1) server.take(late.shift()!);
    }
    late.forEach((r) => server.take(r));
    for (let r = phone.request(), tries = 0; r; r = phone.request(), tries += 1) {
      assert.ok(tries < 5, 'should settle');
      assert.ok(server.take(r), `game ${game}, settling`);
      phone.heard(r);
    }
    assert.deepEqual(server.log, phone.ids);
  }
});

test("another phone's scoring is never overwritten", () => {
  const server = new Server();
  const [one, two] = [new Phone(), new Phone()];
  one.tap();
  const first = one.request()!;
  assert.ok(server.take(first));
  one.heard(first);
  two.state = structuredClone(one.state);
  one.tap();
  two.tap();
  assert.ok(server.take(one.request()!));
  assert.equal(server.take(two.request()!), false);
  assert.deepEqual(server.log, one.ids);
});
