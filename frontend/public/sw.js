/* Raahi Offline Service Worker (Network-First pages/API GET, Cache-First static assets) */
const CACHE_VERSION = "raahi-pwa-v1";
const SHELL_ROUTES = [
  "/",
  "/transport",
  "/explore",
  "/plan",
  "/map",
  "/budget",
  "/safety",
  "/manifest.webmanifest",
  "/icon-192.png",
  "/icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION).then((cache) => cache.addAll(SHELL_ROUTES).catch(() => {}))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_VERSION).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Static Next.js chunks & icons: Cache-First with background refresh
  if (url.pathname.startsWith("/_next/static/") || url.pathname.endsWith(".png")) {
    event.respondWith(
      caches.match(request).then((cached) => {
        const fetched = fetch(request)
          .then((resp) => {
            if (resp && resp.status === 200) {
              const clone = resp.clone();
              caches.open(CACHE_VERSION).then((c) => c.put(request, clone));
            }
            return resp;
          })
          .catch(() => cached);
        return cached || fetched;
      })
    );
    return;
  }

  // App pages & GET API responses (saved itinerary, safety helplines, budget ledger): Network-First + Cache Fallback
  event.respondWith(
    fetch(request)
      .then((resp) => {
        if (resp && resp.status === 200) {
          const clone = resp.clone();
          caches.open(CACHE_VERSION).then((c) => c.put(request, clone));
        }
        return resp;
      })
      .catch(async () => {
        const cached = await caches.match(request);
        if (cached) return cached;
        if (request.mode === "navigate") {
          const home = await caches.match("/");
          if (home) return home;
        }
        return new Response(JSON.stringify({ detail: "Offline and no cached data yet." }), {
          status: 503,
          headers: { "Content-Type": "application/json" },
        });
      })
  );
});
