// Qlutch service worker (M8). It keeps the scorer usable with no signal:
//  - scorer pages (/score/...): network first, the last copy when offline
//  - static files: network first so a deploy never pairs new pages with old CSS,
//    the cached copy when offline
// Scoring API calls are never cached; offline.js queues them instead.
const PAGES = "qlutch-pages";
const STATIC = "qlutch-static-v2";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => ![PAGES, STATIC].includes(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  if (req.mode === "navigate" && url.pathname.startsWith("/score/")) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok && !res.redirected) {
            const copy = res.clone();
            caches.open(PAGES).then((c) => c.put(url.pathname, copy));
          }
          return res;
        })
        .catch(() =>
          caches.match(url.pathname, { cacheName: PAGES }).then((hit) => hit || offlinePage()),
        ),
    );
    return;
  }

  if (url.pathname.startsWith("{{ static_prefix }}") || url.pathname === "/manifest.webmanifest") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(STATIC).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() =>
          caches.match(req, { cacheName: STATIC, ignoreSearch: true }).then((hit) => hit || Response.error()),
        ),
    );
  }
});

function offlinePage() {
  return new Response(
    "<!doctype html><meta name=viewport content='width=device-width'><title>Offline</title>" +
      "<body style='background:#060606;color:#ecedef;font:16px system-ui;padding:2rem'>" +
      "<p>No signal, and this page wasn't saved on the phone yet. Open the match once with a signal to score it offline.</p>",
    { headers: { "Content-Type": "text/html; charset=utf-8" } },
  );
}
