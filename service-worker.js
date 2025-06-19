const CACHE_NAME = 'drinkio-cache-v1';
const urlsToCache = [
  '/',
  '/index.html',
  '/styles2.css',
  '/main2.js',
  '/drink-manifest.webmanifest',
  '/static/icon192.png',
  '/static/icon512.png'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        console.log('Opened cache');
        return cache.addAll(urlsToCache);
      })
  );
});

self.addEventListener('fetch', event => {
  event.respondWith(
    caches.match(event.request)
      .then(response => {
        if (response) {
          return response;
        }
        return fetch(event.request);
      })
  );
});
