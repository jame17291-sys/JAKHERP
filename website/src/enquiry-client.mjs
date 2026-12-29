import { firstTouch } from './attribution.mjs';
const entry = typeof window === 'undefined' ? undefined : firstTouch(window);

// Keep the existing mail/API contract while making the demo note optional.
export function prepareDemoMessage(message, workflow = '', contact = false, country = '', day = '') {
  const note = typeof message === 'string' ? message.trim() : '';
  if (contact) return note;
  const lines = [workflow && `Workflow: ${workflow}`, country && `Country: ${country}`, day && `Preferred day: ${day}`].filter(Boolean);
  const context = lines.length ? `${lines.join('\n')}\n\n` : '';
  return `Request for a JAKH product demonstration.\n\n${context}${note}`.trim();
}

export async function sendEnquiry(payload, fetchImpl = globalThis.fetch) {
  try {
    const json = JSON.stringify({ ...payload, entry });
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

// Partner programme forms (owner, 3 December 2026). They use the same /api/enquiries contract:
// the extra answers go into the message text, like the demo form's workflow and country.
export const PARTNER_AGREEMENT_VERSION = Object.freeze({ number: '1.1', date: '2026-12-03', label: ['Version 1.1, 3 December 2026', 'الإصدار 1.1، 3 ديسمبر 2026'] });

export function preparePartnerMessage({ joiningAs = '', country = '', about = '' } = {}) {
  const lines = [`Joining as: ${joiningAs === 'company' ? 'A company' : 'An individual or freelancer'}`,
    country.trim() && `Country: ${country.trim()}`,
    `Partner agreement: accepted, version ${PARTNER_AGREEMENT_VERSION.number} (${PARTNER_AGREEMENT_VERSION.date})`].filter(Boolean);
  const note = about.trim();
  return `Application to join the JAKH referral partner programme.\n\n${lines.join('\n')}${note ? `\n\n${note}` : ''}`;
}

export function prepareReferralMessage({ partnerName = '', partnerEmail = '', country = '', users = '', notes = '' } = {}) {
  const lines = [`Referral registered by partner: ${partnerName.trim()} <${partnerEmail.trim()}>`,
    country.trim() && `Client country: ${country.trim()}`,
    users.trim() && `Expected users: ${users.trim()}`,
    'The partner confirms the client agreed to be contacted by JAKH.'].filter(Boolean);
  const note = notes.trim();
  return `${lines.join('\n')}${note ? `\n\n${note}` : ''}`;
}
