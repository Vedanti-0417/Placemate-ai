// Run with:  npm test   (uses Node's built-in test runner, no extra packages)
import assert from "node:assert/strict";
import { test } from "node:test";
import { createWaker } from "./serverWake.js";

// A fake clock: sleeping just moves time forward, so tests run instantly
function fakeTime() {
  let t = 1_000_000;
  return { now: () => t, sleep: async (ms) => { t += ms; } };
}

const ok = { ok: true };
const unavailable = { ok: false, status: 503 };

function makeWaker(responses, extra = {}) {
  const clock = fakeTime();
  const calls = [];
  const fetchFn = async (url) => {
    calls.push(url);
    const next = responses.length > 1 ? responses.shift() : responses[0];
    if (next instanceof Error) throw next;
    return next;
  };
  const waker = createWaker({ baseUrl: "https://api.test", fetchFn, ...clock, ...extra });
  return { waker, calls, clock };
}

test("an awake server is checked once, with no banner", async () => {
  const { waker, calls } = makeWaker([ok]);
  const seen = [];
  waker.subscribe((s) => seen.push(s));
  assert.equal(await waker.ensureAwake(), true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0], "https://api.test/api/health");
  assert.deepEqual(seen, []); // status never left "ok"
});

test("a recently confirmed server is not pinged again", async () => {
  const { waker, calls } = makeWaker([ok]);
  await waker.ensureAwake();
  await waker.ensureAwake();
  await waker.ensureAwake();
  assert.equal(calls.length, 1);
});

test("server is re-checked after the fresh period (free hosting may have gone to sleep)", async () => {
  const { waker, calls, clock } = makeWaker([ok]);
  await waker.ensureAwake();
  await clock.sleep(9 * 60 * 1000);
  await waker.ensureAwake();
  assert.equal(calls.length, 2);
});

test("cold start: keeps trying, shows the waking banner, then recovers", async () => {
  const { waker, calls } = makeWaker([new TypeError("Failed to fetch"), unavailable, unavailable, ok]);
  const seen = [];
  waker.subscribe((s) => seen.push(s));
  assert.equal(await waker.ensureAwake(), true);
  assert.equal(calls.length, 4);
  assert.deepEqual(seen, ["waking", "ok"]);
  assert.equal(waker.getStatus(), "ok");
});

test("gives up after the maximum wait and reports 'down'", async () => {
  const { waker } = makeWaker([unavailable], { maxWaitMs: 30_000, pollMs: 3_000 });
  const seen = [];
  waker.subscribe((s) => seen.push(s));
  assert.equal(await waker.ensureAwake(), false);
  assert.equal(seen.at(-1), "down");
  assert.equal(waker.getStatus(), "down");
});

test("many simultaneous requests share ONE wait", async () => {
  const { waker, calls } = makeWaker([unavailable, unavailable, ok]);
  const results = await Promise.all([waker.ensureAwake(), waker.ensureAwake(), waker.ensureAwake()]);
  assert.deepEqual(results, [true, true, true]);
  assert.equal(calls.length, 3); // 3 pings in total, not 9
});

test("a successful real request counts as proof the server is awake", async () => {
  const { waker, calls } = makeWaker([ok]);
  waker.markOk();
  await waker.ensureAwake();
  assert.equal(calls.length, 0);
});

test("invalidate() forces a fresh check (used after a network failure)", async () => {
  const { waker, calls } = makeWaker([ok]);
  await waker.ensureAwake();
  waker.invalidate();
  await waker.ensureAwake();
  assert.equal(calls.length, 2);
});

test("recovers from 'down' when the server comes back", async () => {
  const { waker } = makeWaker([unavailable, unavailable, ok], { maxWaitMs: 3_000, pollMs: 3_000 });
  assert.equal(await waker.ensureAwake(), false);
  assert.equal(waker.getStatus(), "down");
  assert.equal(await waker.ensureAwake(), true);
  assert.equal(waker.getStatus(), "ok");
});
