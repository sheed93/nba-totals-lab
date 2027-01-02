'use strict';
const CACHE='ntl-neptune-v12';
const SHELL=['./','./index.html','./neptune.html','./style.css','./app.js','./bridge_core.js','./manifest.json','./assets/icon.svg'];
const DATA_RE=/\/data\/.*\.jsonl?(?:\?.*)?$/i;
const STATIC_RE=/\/(?:index\.html|app\.js|bridge_core\.js|style\.css)(?:\?.*)?$/i;
self.addEventListener('install',event=>event.waitUntil((async()=>{const c=await caches.open(CACHE);await c.addAll(SHELL);await self.skipWaiting()})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{const keys=await caches.keys();await Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)));await self.clients.claim()})()));
async function networkFirst(request,key=request){
 const cache=await caches.open(CACHE);
 try{const response=await fetch(request,{cache:'no-store'});if(response.ok)await cache.put(key,response.clone());return response}
 catch(error){const cached=await cache.match(key);if(cached)return cached;throw error}
}
async function staleWhileRevalidate(request){
 const cache=await caches.open(CACHE);const cached=await cache.match(request);
 const update=fetch(request).then(response=>{if(response.ok)cache.put(request,response.clone());return response}).catch(()=>cached);
 return cached||await update;
}
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET')return;
 const url=new URL(event.request.url);
 if(url.origin!==self.location.origin&&url.hostname!=='raw.githubusercontent.com')return;
 // One cache entry per data file: the ?t= cache-buster must not create a new copy every refresh.
 if(DATA_RE.test(url.pathname)){event.respondWith(networkFirst(event.request,url.origin+url.pathname));return}
 // Live scores must come from the network first.
 if(url.pathname.startsWith('/api/')){event.respondWith(networkFirst(event.request));return}
 if(STATIC_RE.test(url.pathname)){event.respondWith(staleWhileRevalidate(event.request));return}
 event.respondWith(staleWhileRevalidate(event.request));
});
