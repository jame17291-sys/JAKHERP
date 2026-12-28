// Website enquiry intake: the same request the website server already sends to
// JAKH ERP (website/server/enquiries.mjs), re-validated here with the same rules
// as jakh_branding's clean_submission, stored once per submission ID.
import { get, insert } from './db.mjs';
import { COMPANY_SIZES, CONTACT_TOPICS, ENQUIRY_KINDS, ROLES } from './domain.mjs';

export const MAX_INTAKE_BYTES = 8192;
const EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;
const SUBMISSION = /^[A-Za-z0-9-]{16,64}$/;
const CONTROL = /[\u0000-\u0008\u000b-\u001f\u007f]/;
const SINGLE_LINE_CONTROL = /[\u0000-\u001f\u007f]/;

function line(value, low, high) {
  return typeof value === 'string' && !SINGLE_LINE_CONTROL.test(value) && value.trim().length >= low && value.trim().length <= high;
}

export function cleanSubmission(payload) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return null;
  const { type: kind, name, email, company = '', message, phone = '', role = '', companySize = '', contactTopic = '', language = 'en', submissionId } = payload;
  if (!Object.hasOwn(ENQUIRY_KINDS, kind ?? '') || !line(name, 2, 100) || !line(company, kind === 'resource' || kind === 'partner' ? 0 : 1, 120)
      || !line(email, 3, 254) || !EMAIL.test(email.trim())
      || typeof message !== 'string' || CONTROL.test(message) || message.trim().length < 10 || message.trim().length > 3000
      || typeof phone !== 'string' || phone.length > 40 || SINGLE_LINE_CONTROL.test(phone)
      || typeof role !== 'string' || (role !== '' && !Object.hasOwn(ROLES, role))
      || typeof companySize !== 'string' || (companySize !== '' && !Object.hasOwn(COMPANY_SIZES, companySize))
      || typeof contactTopic !== 'string' || (contactTopic !== '' && !Object.hasOwn(CONTACT_TOPICS, contactTopic))
      || !['en', 'ar'].includes(language) || typeof submissionId !== 'string' || !SUBMISSION.test(submissionId)) {
    return null;
  }
  return {
    submission_id: submissionId, kind, name: name.trim(), email: email.trim(), company: company.trim() || null,
    message: message.replace(/\r\n/g, '\n').trim(), phone: phone.trim() || null, role: role || null,
    company_size: companySize || null, contact_topic: contactTopic || null, language,
  };
}

// The website marks likely spam (website/server/enquiries.mjs spamReasons). Only
// known reason codes are kept; anything else is ignored and the enquiry is new.
const SPAM_REASON_TEXT = {
  'too-fast': 'sent seconds after the form opened', 'link-in-name': 'a web link in the name or company',
  'promotion-link': 'a link alongside promotional wording', 'many-links': 'three or more links', 'spam-words': 'typical spam wording', 'unexpected-script': 'written mostly in an unexpected alphabet',
};

/** Returns a note for a likely-spam enquiry, or null when the website did not flag it. */
export function spamNote(payload) {
  const reasons = payload?.spamReasons;
  if (!Array.isArray(reasons) || reasons.length > 5) return null;
  const known = [...new Set(reasons.filter(reason => Object.hasOwn(SPAM_REASON_TEXT, reason)))];
  return known.length ? `Filed as likely spam by the website: ${known.map(reason => SPAM_REASON_TEXT[reason]).join('; ')}. Move it back to New if it is real.` : null;
}

/** Returns { id, created }. A repeated submission ID returns the stored enquiry. */
export function storeEnquiry(db, values, now, { origin = 'website', receivedAt, status = 'new', followUp = null, notes = null, repliedAt = null } = {}) {
  const existing = get(db, 'SELECT id FROM enquiries WHERE submission_id = ?', values.submission_id);
  if (existing) return { id: existing.id, created: false };
  const iso = new Date(now).toISOString();
  const received = receivedAt || iso;
  const known = get(db, 'SELECT id, company_id FROM contacts WHERE email = ? ORDER BY id LIMIT 1', values.email);
  const id = insert(db, 'enquiries', {
    ...values, received_at: received, status, replied_at: repliedAt, follow_up_date: followUp, notes,
    contact_id: known?.id ?? null, origin, updated_at: iso, version: 1,
  });
  insert(db, 'activities', {
    kind: 'system', body: origin === 'email' ? 'Email received at the support address.' : `${ENQUIRY_KINDS[values.kind]} received from the ${origin === 'website' ? 'website' : origin}.`,
    occurred_at: received, enquiry_id: id, company_id: known?.company_id ?? null, contact_id: known?.id ?? null, created_at: iso,
  });
  return { id, created: true };
}
