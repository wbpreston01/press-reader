// Press Reader offline cache: app and catalog refresh in the background, books and audio are kept once opened.
const C = 'press-reader-v2';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(['./', './manifest.webmanifest', './icon-180.png', './icon-512.png']).catch(() => {}))); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || e.request.headers.has('range')) return;
  const fresh = u.origin === location.origin || /app\.html$|catalog\.json$|index\.json$|audio\.json$/.test(u.pathname);
  e.respondWith(caches.open(C).then(async c => {
    const hit = await c.match(e.request);
    const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; });
    if (hit && !fresh) return hit;
    if (hit) { net.catch(() => {}); return hit; }
    return net;
  }));
});
