// Helper for the installed app. It always asks the internet first, so a new version of the
// directory shows up as soon as you are online. The saved copy is only used when you are offline.
const CACHE = 'ons-directory-v1';

self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  // Only the app's own files and its one script library. Never the database (supabase.co).
  const mine = u.origin === self.location.origin || u.hostname === 'cdn.jsdelivr.net';
  if (r.method !== 'GET' || !mine) return;
  e.respondWith(
    fetch(r)
      .then(res => {
        if (res.ok || res.type === 'opaque') { const copy = res.clone(); caches.open(CACHE).then(c => c.put(r, copy)); }
        return res;
      })
      .catch(() => caches.match(r).then(hit => hit || Response.error()))
  );
});
