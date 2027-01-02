'use strict';
/* Network first, last copy kept for reading offline. */
const CACHE = 'venus-v1';
const SHELL = ['./', 'index.html', '../../JUPITER/site/style.css', '../../JUPITER/site/live.js', 'venus.css', 'app.js', 'study.json', 'icon.svg', 'manifest.json'];
self.addEventListener('install', event => event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL.map(file => new Request(file, {cache: 'no-cache'})))).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil(caches.keys()
  .then(keys => Promise.all(keys.filter(k => k.startsWith('venus-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  const data = url.hostname === 'raw.githubusercontent.com' && url.pathname.includes('/venus/site/');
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
