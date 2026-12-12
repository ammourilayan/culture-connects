/* Culture Connects offline helper: always tries for the newest version, falls back to the saved copy offline. */
const CACHE = "cc-v2";
const CDN = ["cdn.jsdelivr.net", "fonts.googleapis.com", "fonts.gstatic.com"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(["/", "/manifest.webmanifest", "/icons/icon-192.png", "/vendor/d3.min.js", "/vendor/supabase.js", "/vendor/jsvectormap-world.js", "/vendor/echarts-world.js", "/vendor/fonts/fonts.css", "/vendor/fonts/bricolage-grotesque-latin-wght-normal.woff2", "/vendor/fonts/bricolage-grotesque-latin-ext-wght-normal.woff2", "/vendor/fonts/literata-latin-wght-normal.woff2", "/vendor/fonts/literata-latin-ext-wght-normal.woff2", "/data/daily.js", "/data/extra.js"])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request; if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    // Newest first, saved copy when offline
    e.respondWith(fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req.mode === "navigate" ? "/" : req, copy)); }
      return res;
    }).catch(() => caches.match(req.mode === "navigate" ? "/" : req).then(r => r || caches.match("/"))));
  } else if (CDN.includes(url.hostname)) {
    // Map, fonts and libraries: saved copy first, refreshed in the background
    e.respondWith(caches.open(CACHE).then(c => c.match(req).then(hit => {
      const net = fetch(req).then(res => { if (res.ok || res.type === "opaque") c.put(req, res.clone()); return res; }).catch(() => hit);
      return hit || net;
    })));
  }
  // Everything else (like the Teachers' Lounge) goes straight to the network.
});
