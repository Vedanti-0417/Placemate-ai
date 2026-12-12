// Free hosting puts the backend to sleep after ~15 idle minutes, and waking takes up to a minute.
// During that time the browser sees failed requests, which looked like "the backend is not running".
// This module PATIENTLY waits for the server before real requests are sent, and tells the UI
// when it is waiting so a "waking up" banner can be shown. Pure logic: easy to unit test.

export function createWaker({
  baseUrl,
  fetchFn = (...args) => fetch(...args),
  now = () => Date.now(),
  sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms)),
  freshForMs = 8 * 60 * 1000, // we re-check before the 15-minute sleep point
  maxWaitMs = 120_000, // give up after 2 minutes
  pollMs = 3_000,
  bannerAfterMs = 2_500, // do not flash the banner for a fast server
  attemptTimeoutMs = 10_000,
} = {}) {
  let lastOk = -Infinity;
  let status = "ok"; // ok | waking | down
  let pending = null; // one shared wait, even if many requests start at once
  const listeners = new Set();

  const setStatus = (next) => {
    if (next === status) return;
    status = next;
    listeners.forEach((cb) => cb(next));
  };

  async function ping() {
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = controller ? setTimeout(() => controller.abort(), attemptTimeoutMs) : null;
    try {
      const res = await fetchFn(`${baseUrl}/api/health`, { signal: controller?.signal, cache: "no-store" });
      return res.ok;
    } catch {
      return false; // network error, CORS-less 502/503 from a waking server, timeout...
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  function ensureAwake() {
    if (now() - lastOk < freshForMs) return Promise.resolve(true);
    if (pending) return pending;

    pending = (async () => {
      const start = now();
      const bannerTimer = setTimeout(() => setStatus("waking"), bannerAfterMs);
      try {
        for (;;) {
          if (await ping()) {
            lastOk = now();
            setStatus("ok");
            return true;
          }
          const waited = now() - start;
          if (waited >= maxWaitMs) {
            setStatus("down");
            return false;
          }
          if (waited >= bannerAfterMs) setStatus("waking");
          await sleep(pollMs);
        }
      } finally {
        clearTimeout(bannerTimer);
        pending = null;
      }
    })();
    return pending;
  }

  return {
    ensureAwake,
    markOk: () => {
      lastOk = now();
      setStatus("ok");
    },
    invalidate: () => {
      lastOk = -Infinity; // next request will check the server again first
    },
    subscribe: (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    getStatus: () => status,
  };
}
