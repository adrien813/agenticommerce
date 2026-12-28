'use strict';
// Seuls le moteur et les paquets dont le nom contient leur empreinte sont réutilisables.
// Le navigateur recharge toujours la page HTML pour connaître la version courante.
const files = new Set(ASSET_PATHS);
const cacheName = 'neolias2-moteur-et-decors';
self.addEventListener('install', event => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    await self.clients.claim();
    try {
      const cache = await caches.open(cacheName);
      for (const key of await cache.keys()) {
        if (!files.has(new URL(key.url).pathname)) await cache.delete(key);
      }
    } catch { /* Stockage bloqué, le jeu fonctionne sur le réseau. */ }
  })());
});

self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin ||
      !files.has(url.pathname) || url.search || request.headers.has('range')) return;
  let finish;
  event.waitUntil(new Promise(resolve => {finish = resolve;}));
  event.respondWith((async () => {
    let cache, copying;
    try {
      try {
        cache = await caches.open(cacheName);
        if (!['reload','no-store'].includes(request.cache)) {
          const saved = await cache.match(request);
          if (saved) return saved;
        }
      } catch { /* Le refus du stockage ne bloque pas la requête. */ }
      const result = await fetch(request);
      if (cache && result.status === 200 && result.type === 'basic' &&
          !result.headers.get('content-type')?.includes('text/html')) {
        const copy = result.clone();
        copying = (async () => {
          const space = await self.navigator.storage?.estimate?.();
          if (space?.quota && space.quota-space.usage < 100*1024*1024) {
            copy.body?.cancel().catch(()=>{});
            return;
          }
          await cache.put(request,copy);
        })().catch(()=>{});
      }
      return result;
    } finally { finish(copying); }
  })());
});
