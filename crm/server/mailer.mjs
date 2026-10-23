// Email to customers through Brevo (the website's verified sender domain). Every
// attempt is logged in the emails table; failures never leak provider text.
const EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;

export function createMailer(env, { fetchImpl = fetch, url = 'https://api.brevo.com/v3/smtp/email' } = {}) {
  const key = env.BREVO_API_KEY;
  const from = env.CRM_MAIL_FROM || env.CRM_NOTIFY_FROM;
  if (!key || key.length < 32 || /[\u0000-\u001f]/.test(key) || !EMAIL.test(from || '')) return null;
  return async function send({ to, cc = [], replyTo, fromName, subject, text, html, attachments = [] }) {
    const body = {
      sender: { email: from, name: fromName || 'JAKH' }, to: [{ email: to }], subject, textContent: text,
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

export const isEmail = value => typeof value === 'string' && value.length <= 254 && EMAIL.test(value);
