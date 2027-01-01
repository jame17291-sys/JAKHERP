// Email to customers through Brevo (the website's verified sender domain). Every
// attempt is logged in the emails table; failures never leak provider text.
const EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;

export function createMailer(env, { fetchImpl = fetch, url = 'https://api.brevo.com/v3/smtp/email' } = {}) {
  const key = env.BREVO_API_KEY;
  const from = env.CRM_MAIL_FROM || env.CRM_NOTIFY_FROM;
  if (!key || key.length < 32 || /[\u0000-\u001f]/.test(key) || !EMAIL.test(from || '')) return null;
  return async function send({ to, cc = [], replyTo, from: sender, fromName, subject, text, html, attachments = [] }) {
    const body = {
      sender: { email: EMAIL.test(sender || '') ? sender : from, name: fromName || 'JAKH' }, to: [{ email: to }], subject, textContent: text,
      ...(html ? { htmlContent: html } : {}), ...(replyTo ? { replyTo: { email: replyTo } } : {}),
      ...(cc.length ? { cc: cc.map(email => ({ email })) } : {}),
      ...(attachments.length ? { attachment: attachments.map(file => ({ name: file.name, content: file.content.toString('base64') })) } : {}),
    };
    const response = await fetchImpl(url, {
      method: 'POST', signal: AbortSignal.timeout(30_000),
      headers: { 'api-key': key, 'content-type': 'application/json', accept: 'application/json' }, body: JSON.stringify(body),
    });
    if (!response.ok) {
      console.warn(JSON.stringify({ event: 'crm_mail_failure', status: response.status }));
      throw Object.assign(new Error('The mail service did not accept the email. Nothing was sent.'), { status: 502 });
    }
    return true;
  };
}

/**
 * The sender of alerts to JAKH: CRM_ALERT_FROM, or alerts@ on the domain customers' email comes from. Its own
 * address keeps alerts apart from the usual sender, which the owner's mailbox may have learnt to treat as spam.
 */
export function alertSender(env) {
  const usual = env.CRM_MAIL_FROM || env.CRM_NOTIFY_FROM || '';
  const own = env.CRM_ALERT_FROM || (isEmail(usual) ? `alerts@${usual.split('@')[1]}` : '');
  return isEmail(own) && own !== usual ? own : null;
}

/**
 * Tells JAKH that something happened. If the mail service refuses the alerts' own sender, the alert goes from
 * the usual one: an alert is never lost to it.
 */
export async function alertOwner(mailer, env, { subject, text, fromName = 'JAKH CRM' }) {
  const to = env.CRM_NOTIFY_TO || '';
  if (!mailer || !isEmail(to)) return false;
  const message = { to, subject, text, fromName };
  const own = alertSender(env);
  try {
    if (own) {
      try {
        await mailer({ ...message, from: own });
        return true;
      } catch { /* the usual sender below */ }
    }
    await mailer(message);
    return true;
  } catch {
    console.warn(JSON.stringify({ event: 'crm_owner_alert_failure' }));
    return false;
  }
}

export const isEmail = value => typeof value === 'string' && value.length <= 254 && EMAIL.test(value);
