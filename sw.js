// MERCEK service worker: uygulama gibi yüklenebilmesi için. Sayfalar her zaman ağdan gelir (fiyatlar güncel kalsın);
// yalnızca stil, betik ve ikonlar önbelleğe alınır. İnternet yoksa kısa bir "çevrimdışı" sayfası gösterilir.
const CACHE = 'mercek-v2';
const ASSETS = ['/static/style.css', '/static/kenar.js', '/static/grafik.js', '/static/form.js', '/static/logo.svg', '/static/ikon-192.png'];
const OFFLINE = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<title>MERCEK</title><body style="font-family:system-ui;background:#f6f7f0;color:#20543f;display:grid;place-items:center;height:100vh;margin:0;text-align:center">' +
  '<div><h2>İnternet bağlantısı yok</h2><p>MERCEK güncel fiyatları gösterebilmek için internete ihtiyaç duyar.<br>Bağlantı gelince sayfayı yenile.</p></div>';
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  if (u.pathname.startsWith('/static/')) {
    e.respondWith(fetch(r).then(res => { const cp = res.clone(); caches.open(CACHE).then(c => c.put(r, cp)); return res; }).catch(() => caches.match(r)));
  } else if (r.mode === 'navigate') {
    e.respondWith(fetch(r).catch(() => new Response(OFFLINE, {headers: {'Content-Type': 'text/html; charset=utf-8'}})));
  }
});
