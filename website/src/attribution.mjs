// Only retain a short-lived, tab-local first touch. No full URLs or identifiers.
export function firstTouch(browser, now = Date.now()) {
  try {
    const { location, document, sessionStorage } = browser;
    const key = 'jakh.entry';
    const previous = JSON.parse(sessionStorage.getItem(key) || 'null');
    const ref = document.referrer ? new URL(document.referrer) : null;
    const external = ref && ref.origin !== location.origin;
    const params = new URLSearchParams(location.search);
    if (!external && !params.has('utm_source') && previous?.expires > now) return previous.entry;
    const entry = { landing: location.pathname, referrer: external ? ref.hostname : '' };
    for (const key of ['source', 'medium', 'campaign']) {
      const tag = params.get('utm_' + key);
      if (tag && /^[\p{L}\p{N} _-]{1,48}$/u.test(tag)) entry[key] = tag;
    }
    sessionStorage.setItem(key, JSON.stringify({ entry, expires: now + 1800000 }));
    return entry;
  } catch { return undefined; }
}
