/**
 * JSOMTECH Behance Draft Helper - Manifest V3 Background Service Worker
 *
 * Strictly proxies read/status requests ONLY to local JSOMTECH MEDIA ARCHIVE
 * on http://127.0.0.1:8000/api/behance/* (never touches Behance cookies or credentials).
 */

const ALLOWED_PREFIXES = [
  'http://127.0.0.1:8000/api/behance/',
  'http://localhost:8000/api/behance/',
];

function isAllowedLocalUrl(url) {
  return typeof url === 'string' && ALLOWED_PREFIXES.some((p) => url.startsWith(p));
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  const chunkSize = 0x8000;
  let binary = '';
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || !msg.type) return false;

  if (msg.type === 'JSOM_FETCH_JSON') {
    if (!isAllowedLocalUrl(msg.url)) {
      sendResponse({ ok: false, error: 'Blocked non-local URL.' });
      return false;
    }
    fetch(msg.url, {
      method: msg.method || 'GET',
      headers: msg.body ? { 'Content-Type': 'application/json' } : undefined,
      body: msg.body ? JSON.stringify(msg.body) : undefined,
    })
      .then(async (res) => {
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          sendResponse({ ok: false, error: data.detail || `HTTP ${res.status}` });
        } else {
          sendResponse({ ok: true, data });
        }
      })
      .catch((err) => {
        sendResponse({
          ok: false,
          error: `Could not reach JSOMTECH Archive backend on 127.0.0.1:8000 (${err.message}). Make sure the app is running.`,
        });
      });
    return true;
  }

  if (msg.type === 'JSOM_FETCH_FILE') {
    if (!isAllowedLocalUrl(msg.url)) {
      sendResponse({ ok: false, error: 'Blocked non-local file URL.' });
      return false;
    }
    fetch(msg.url)
      .then(async (res) => {
        if (!res.ok) {
          sendResponse({ ok: false, error: `Image fetch failed (HTTP ${res.status})` });
          return;
        }
        const contentType = res.headers.get('Content-Type') || 'image/jpeg';
        const buf = await res.arrayBuffer();
        sendResponse({
          ok: true,
          contentType,
          base64: arrayBufferToBase64(buf),
          size: buf.byteLength,
        });
      })
      .catch((err) => {
        sendResponse({ ok: false, error: `File fetch error: ${err.message}` });
      });
    return true;
  }

  return false;
});
