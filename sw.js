const C="kainos-v39";
self.addEventListener("install",e=>self.skipWaiting());
// senos versijos kešai ištrinami – kitaip caches.match() galėtų grąžinti pasenusius duomenis
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>clients.claim())));
// tinklas pirma (kad matytum šviežias kainas), jei nėra ryšio – kešas.
// Raktas be „?…“ (atnaujinimo tikrinimas prideda laiką), kad kešas neaugtų ir visada turėtų naujausią failą.
self.addEventListener("fetch",e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=="GET"||u.origin!==location.origin)return;
  const key=u.origin+u.pathname;
  e.respondWith(fetch(e.request,{cache:"no-cache"}).then(r=>{if(r.ok){const c=r.clone();caches.open(C).then(k=>k.put(key,c))}return r}).catch(()=>caches.match(key)));
});
