// NEXTTECH Service Worker - Offline caching strategy
const CACHE_NAME = 'nexttech-v1';
const STATIC_ASSETS = [
  '/',
  '/static/style.css',
  '/static/ui.js',
  '/static/shop.js',
  '/static/premium.js',
  '/static/theme.js',
];

const CACHE_STRATEGIES = {
  // Network first, fallback to cache
  networkFirst: [
    '/api/',
    '/checkout',
  ],
  // Cache first, fallback to network
  cacheFirst: [
    '/static/',
    '/images/',
    '/manifest.json',
  ],
  // Stale while revalidate
  staleWhileRevalidate: [
    '/product/',
    '/shop',
  ],
};

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_ASSETS);
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      );
    }).then(() => self.clients.claim())
  );
});

function getStrategy(url) {
  for (const [strategy, patterns] of Object.entries(CACHE_STRATEGIES)) {
    if (patterns.some((pattern) => url.pathname.startsWith(pattern))) {
      return strategy;
    }
  }
  return 'networkFirst';
}

async function networkFirst(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    if (cached) return cached;
    return new Response('Offline', { status: 503 });
  }
}

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;

  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch {
    return new Response('Offline', { status: 503 });
  }
}

async function staleWhileRevalidate(request) {
  const cached = await caches.match(request);
  const fetchPromise = fetch(request).then((response) => {
    if (response.ok) {
      caches.open(CACHE_NAME).then((cache) => cache.put(request, response.clone()));
    }
    return response;
  }).catch(() => cached);

  return cached || fetchPromise;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET requests
  if (request.method !== 'GET') return;

  // Skip cross-origin requests
  if (url.origin !== location.origin) return;

  const strategy = getStrategy(url);

  let responsePromise;
  switch (strategy) {
    case 'cacheFirst':
      responsePromise = cacheFirst(request);
      break;
    case 'staleWhileRevalidate':
      responsePromise = staleWhileRevalidate(request);
      break;
    case 'networkFirst':
    default:
      responsePromise = networkFirst(request);
      break;
  }

  event.respondWith(responsePromise);
});

// Background sync for offline orders
self.addEventListener('sync', (event) => {
  if (event.tag === 'checkout-sync') {
    event.waitUntil(syncOrders());
  }
});

async function syncOrders() {
  // Implementation for syncing offline orders when online
  console.log('Syncing offline orders...');
}

// Push notifications (future enhancement)
self.addEventListener('push', (event) => {
  if (!event.data) return;

  const data = event.data.json();
  const options = {
    body: data.body,
    icon: '/images/logo.png',
    badge: '/images/badge.png',
    data: data.url,
  };

  event.waitUntil(
    self.registration.showNotification(data.title, options)
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  if (event.notification.data) {
    event.waitUntil(clients.openWindow(event.notification.data));
  }
});