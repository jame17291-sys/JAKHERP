// Keep the existing mail/API contract while making the demo note optional.
export function prepareDemoMessage(message, workflow = '', contact = false, country = '') {
  const note = typeof message === 'string' ? message.trim() : '';
  if (contact) return note;
  const lines = [workflow && `Workflow: ${workflow}`, country && `Country: ${country}`].filter(Boolean);
  const context = lines.length ? `${lines.join('\n')}\n\n` : '';
  return `Request for a JAKH product demonstration.\n\n${context}${note}`.trim();
}

export async function sendEnquiry(payload, fetchImpl = globalThis.fetch) {
  try {
    const json = JSON.stringify(payload);
    if (new TextEncoder().encode(json).byteLength > 8192) return { ok: false, reason: 'tooLong' };
    const response = await fetchImpl('/api/enquiries', { method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: json,
      signal: AbortSignal.timeout(45_000) });
    const body = await response.json();
    if (response.status === 200 && body?.ok === true) return { ok: true };
    return { ok: false, reason: response.status === 429 ? 'rate' : response.status === 413 ? 'tooLong' : response.status === 400 ? 'invalid' : response.status === 503 ? 'unavailable' : 'delivery' };
  } catch { return { ok: false, reason: 'delivery' }; }
}

export function safeArticleLink(value) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password ? url.href : null;
  } catch { return null; }
}
