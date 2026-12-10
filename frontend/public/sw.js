/* Raahi Offline Service Worker (v13: open value-first UX + safe private API isolation) */
const CACHE_VERSION = "raahi-pwa-v13";
const SHELL_ROUTES = [
  "/manifest.webmanifest",
  "/logo.png",
  "/icon-192.png",
  "/icon-512.png",
];
const HASHED_ASSET_RE = /^\/_next\/static\/(?:chunks|css|media)\/.*[.-][a-f0-9]{8,}\./i;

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

  // Never intercept Next.js dev HMR, webpack hot updates, or unhashed dev chunks
  if (
    url.pathname.includes("webpack") ||
    url.pathname.includes("hot-update") ||
    url.pathname.startsWith("/_next/static/development/")
  ) {
    return;
  }

  // Immutable content-hashed Next production chunks: Cache-First cleanly
  if (HASHED_ASSET_RE.test(url.pathname)) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((resp) => {
          if (resp && resp.status === 200) {
            const clone = resp.clone();
            caches.open(CACHE_VERSION).then((c) => c.put(request, clone));
          }
          return resp;
        });
      })
    );
    return;
  }

  // Static icons & manifest: Stale-While-Revalidate
  if (url.pathname.endsWith(".png") || url.pathname === "/manifest.webmanifest") {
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

  // Skip caching authenticated or private user API requests (offline trip bundles use localStorage)
  if (
    request.headers.get("authorization") ||
    url.pathname.startsWith("/api/auth") ||
    url.pathname.startsWith("/api/profiles") ||
    url.pathname.startsWith("/api/plans") ||
    url.pathname.startsWith("/api/budget")
  ) {
    return;
  }

  // App pages & public GET API responses: Network-First + Cache Fallback (prevents stale dev UI)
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
