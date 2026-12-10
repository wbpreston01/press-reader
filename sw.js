// Press Reader offline cache: app and catalog refresh in the background, books and audio are kept once opened.
// It also marks the app cross-origin isolated so the natural voice can use every phone core. (v5)
const C = 'press-reader-v2';
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(['./', './kworker.js', './manifest.webmanifest', './icon-180.png', './icon-512.png']).catch(() => {}))); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
function iso(r){
  if (!r || r.type === 'opaque' || r.status === 0) return r;
  const h = new Headers(r.headers); h.set('Cross-Origin-Opener-Policy', 'same-origin'); h.set('Cross-Origin-Embedder-Policy', 'credentialless');
  return new Response(r.body, {status: r.status, statusText: r.statusText, headers: h});
}
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || e.request.headers.has('range')) return;
  // the voice model keeps its own cache; don't store it twice
  if (/huggingface\.co|hf\.co|xethub|cdn-lfs/.test(u.hostname)) return;
  const same = u.origin === location.origin;
  const fresh = same || /app\.html$|catalog\.json$|index\.json$|audio\.json$|george\.json$/.test(u.pathname);
  // the app page itself: newest from the network first, so fixes arrive on the next open
  if (e.request.mode === 'navigate') return e.respondWith(caches.open(C).then(c => fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return iso(r); }).catch(() => c.match(e.request).then(h => iso(h) || c.match('./').then(iso)))));
  e.respondWith(caches.open(C).then(async c => {
    const hit = await c.match(e.request);
    const net = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; });
    let r;
    if (hit && !fresh) r = hit;
    else if (hit) { net.catch(() => {}); r = hit; }
    else r = await net;
    return same ? iso(r) : r;
  }));
});
