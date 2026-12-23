/* 保险配置明白卡 · service worker v1.8 */
var CACHE = "bxmbk-v1.9.1";
var PRECACHE = [
  "./",
  "index.html",
  "hark.css",
  "hark.js",
  "hark-hero.css",
  "hark-cards.css",
  "hark-cards.js",
  "hark-charts.css",
  "hark-charts.js",
  "hark-map.css",
  "hark-map.js",
  "hark-shop.css",
  "hark-trip.css",
  "pdf.min.js",
  "pdf.worker.min.js",
  "pingan-clause-library.js",
  "manifest.webmanifest",
  "icon.svg",
  "icon-192.png",
  "icon-512.png"
];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (c) {
      /* 逐个缓存：某个文件缺失也不影响其余文件 */
      return Promise.all(PRECACHE.map(function (u) {
        return c.add(new Request(u, { cache: "reload" })).catch(function () {});
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        if (k !== CACHE && k.indexOf("bxmbk-") === 0) return caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener("fetch", function (e) {
  var req = e.request;
  if (req.method !== "GET") return;
  var url;
  try { url = new URL(req.url); } catch (x) { return; }
  /* 跨域（AI 接口、Google 字体等）一律直通，不缓存 */
  if (url.origin !== self.location.origin) return;

  e.respondWith(
    caches.open(CACHE).then(function (c) {
      return c.match(req, { ignoreSearch: req.mode === "navigate" }).then(function (hit) {
        var update = fetch(req).then(function (res) {
          if (res && res.ok && res.type === "basic") c.put(req, res.clone()).catch(function () {});
          return res;
        }).catch(function () { return null; });
        if (hit) {
          e.waitUntil(update);
          return hit;
        }
        return update.then(function (res) {
          if (res) return res;
          if (req.mode === "navigate") {
            return c.match("index.html").then(function (h) { return h || c.match("./"); }).then(function (h) {
              return h || new Response("离线且未缓存", { status: 503, headers: { "Content-Type": "text/plain; charset=utf-8" } });
            });
          }
          return new Response("", { status: 504 });
        });
      });
    })
  );
});
