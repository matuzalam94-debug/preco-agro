// Cache simples: abre offline com a última cotação baixada.
const C = "precoagro-v1";
self.addEventListener("install", e => e.waitUntil(caches.open(C).then(c => c.addAll(["./", "index.html", "manifest.json", "icon.svg"]))));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  // dados.json: rede primeiro (sempre fresco), cache se offline
  e.respondWith(fetch(e.request).then(r => { const cp = r.clone(); caches.open(C).then(c => c.put(e.request, cp)); return r; })
    .catch(() => caches.match(e.request)));
});
