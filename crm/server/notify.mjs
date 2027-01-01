// An email to the owner when a website enquiry arrives. The enquiry is already
// saved; a failed email is logged as a fixed event and never loses the enquiry.
import { alertSender } from './mailer.mjs';
import { COMPANY_SIZES, CONTACT_TOPICS, ENQUIRY_KINDS, ROLES } from './domain.mjs';

const EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;

export function notifierSettings(env) {
  const { BREVO_API_KEY: key, CRM_NOTIFY_TO: to, CRM_NOTIFY_FROM: from, PUBLIC_ORIGIN: origin } = env;
  if (!key || key.length < 32 || /[\u0000-\u001f]/.test(key) || !EMAIL.test(to || '') || !EMAIL.test(from || '')) return null;
  return { key, to, from, senders: [alertSender(env), from].filter(Boolean), origin: origin || '' };
}

export function enquiryEmail(enquiry, { origin }, dueLabel) {
  const kind = ENQUIRY_KINDS[enquiry.kind];
  const lines = [
    `${kind} from ${enquiry.name}${enquiry.company ? ` (${enquiry.company})` : ''}.`, '',
    `Email: ${enquiry.email}`,
  ];
  if (enquiry.phone) lines.push(`Phone: ${enquiry.phone}`);
  if (enquiry.role) lines.push(`Role: ${ROLES[enquiry.role]}`);
  if (enquiry.company_size) lines.push(`Company size: ${COMPANY_SIZES[enquiry.company_size]}`);
  if (enquiry.contact_topic) lines.push(`Topic: ${CONTACT_TOPICS[enquiry.contact_topic]}`);
  lines.push(`Language: ${enquiry.language === 'ar' ? 'Arabic' : 'English'}`, `Reply due: ${dueLabel}`, '', enquiry.message, '');
  if (origin) lines.push(`Open in JAKH CRM: ${origin}/#/enquiries/${enquiry.id}`);
  return { subject: `New ${kind.toLowerCase()}: ${enquiry.name}${enquiry.company ? `, ${enquiry.company}` : ''}`, text: lines.join('\n') };
}

export function createNotifier(env, { fetchImpl = fetch, url = 'https://api.brevo.com/v3/smtp/email' } = {}) {
  const settings = notifierSettings(env);
  if (!settings) return null;
  return async function notify(enquiry, dueLabel) {
    const { subject, text } = enquiryEmail(enquiry, settings, dueLabel);
    const post = sender => fetchImpl(url, {
      method: 'POST', signal: AbortSignal.timeout(15_000),
        headers: { 'api-key': settings.key, 'content-type': 'application/json', accept: 'application/json' },
        body: JSON.stringify({ sender: { email: sender, name: 'JAKH CRM' }, to: [{ email: settings.to }], replyTo: { email: enquiry.email }, subject, textContent: text }),
      });
    try {
      let response;
      for (const sender of settings.senders) {   // the alerts' own sender, and the usual one if it is refused
        response = await post(sender);
        if (response.ok) break;
      }
      if (!response.ok) console.warn(JSON.stringify({ event: 'crm_notify_failure', status: response.status }));
      return response.ok;
    } catch {
      console.warn(JSON.stringify({ event: 'crm_notify_failure' }));
      return false;
    }
  };
}
