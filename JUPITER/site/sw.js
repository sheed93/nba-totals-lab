'use strict';
/* Network first, last copy kept for reading offline. */
const CACHE = 'jupiter-v23';
const SHELL = ['./', 'index.html', 'style.css', 'odds.js', 'live.js', 'app.js', 'replay.json', 'duel_season.json', 'icon.svg', 'manifest.json'];
self.addEventListener('install', event => event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL.map(file => new Request(file, {cache: 'no-cache'})))).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil(caches.keys()
  .then(keys => Promise.all(keys.filter(k => k.startsWith('jupiter-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  const data = url.hostname === 'raw.githubusercontent.com' && url.pathname.includes('/jupiter/site/');
  if (event.request.method !== 'GET' || (!data && url.origin !== self.location.origin)) return;
  const key = url.origin + url.pathname;  // The ?t= stamp must not create one copy per refresh.
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const answer = await fetch(event.request, {cache: 'no-cache'});
      if (answer.ok) await cache.put(key, answer.clone());
      return answer;
    } catch (error) {
      const kept = await cache.match(key);
      if (kept) return kept;
      throw error;
    }
  })());
});
