import { randomUUID } from 'node:crypto';
import { request as httpRequest } from 'node:http';
import { request as httpsRequest } from 'node:https';
import { isIP } from 'node:net';

const MAX_BODY_BYTES = 8192;
const WINDOW_MS = 15 * 60 * 1000;
const MAX_ATTEMPTS = 5;
const MAX_BUCKETS = 10_000;
const SINGLE_LINE_CONTROL = /[\u0000-\u001f\u007f]/;
const EMAIL = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$/;
const PHONE = /^[0-9٠-٩۰-۹+(). xX#-]*$/;
const PHONE_DIGIT = /[0-9٠-٩۰-۹]/;
const ROLES = { owner: 'Owner', director: 'Director', commercial: 'Commercial', finance: 'Finance', operations: 'Operations', it: 'IT', other: 'Other' };
const COMPANY_SIZES = new Set(['1-10', '11-50', '51-200', '201-500', '500+']);
const CONTACT_TOPICS = { sales: 'Sales', implementation: 'Implementation', support: 'Support', privacy: 'Privacy', other: 'Other' };
// Partner programme (owner, 3 December 2026): a partner application (company optional, for
// freelancers) and a referral a partner registers (the client is the enquirer, the partner is in the message).
const SUBJECTS = { demo: 'JAKH demo enquiry', contact: 'JAKH contact enquiry', resource: 'JAKH checklist request', partner: 'JAKH partner application', referral: 'JAKH partner referral' };
const SMTP_ERROR_CODES = new Set(['EAUTH', 'EENVELOPE', 'EMESSAGE', 'ESOCKET', 'ECONNECTION', 'ETIMEDOUT', 'EDNS', 'ETLS', 'ESTREAM']);
const SMTP_COMMANDS = new Set(['CONN', 'EHLO', 'HELO', 'STARTTLS', 'AUTH', 'AUTH PLAIN', 'AUTH LOGIN', 'AUTH XOAUTH2', 'MAIL FROM', 'RCPT TO', 'DATA', 'RSET', 'QUIT']);

function logSmtpFailure(error) {
  // Never serialize the exception: message/response/envelope can contain mail
  // addresses, credentials or visitor input. Only fixed operational identifiers
  // and a bounded numeric SMTP status may reach the private service log.
  const details = { event: 'enquiry_smtp_failure' };
  if (error && typeof error === 'object') {
    if (SMTP_ERROR_CODES.has(error.code)) details.code = error.code;
    if (Number.isInteger(error.responseCode) && error.responseCode >= 100 && error.responseCode <= 599) details.responseCode = error.responseCode;
    if (SMTP_COMMANDS.has(error.command)) details.command = error.command;
  }
  console.warn(JSON.stringify(details));
}

function emailAddress(value) {
  return typeof value === 'string' && value.length <= 254 && EMAIL.test(value);
}

function singleLine(value, min, max) {
  return typeof value === 'string' && !SINGLE_LINE_CONTROL.test(value)
    && value.trim().length >= min && value.trim().length <= max;
}

const markets = { egypt: 'Egypt', uae: 'United Arab Emirates', saudi: 'Saudi Arabia',
  gcc: 'Other Gulf countries', region: 'Other Middle East markets', multiple: 'Multiple Middle East / Egypt markets' };

function marketName(key) {
  return typeof key === 'string' && Object.hasOwn(markets, key) ? markets[key] : '';
}

// Treat these labels as visitor-provided hints. Never use them to grant access or commission.
export function entryNote(entry) {
  if (!entry || typeof entry.landing !== 'string' || entry.landing.length > 100 ||
      !/^\/(?:en|ar)\/(?:[a-z0-9-]+\/)*$/.test(entry.landing)) return '';
  const parts = ['Landing ' + entry.landing];
  if (typeof entry.referrer === 'string' && /^[a-z0-9.-]{1,100}$/i.test(entry.referrer))
    parts.push('Referrer ' + entry.referrer);
  for (const key of ['source', 'medium', 'campaign']) {
    if (typeof entry[key] === 'string' && /^[\p{L}\p{N} _-]{1,48}$/u.test(entry[key]))
      parts.push(key + ' ' + entry[key]);
  }
  return '\n\nWebsite visit (unverified) · ' + parts.join(' · ');
}

export function validateEnquiry(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const { name, email, company = '', message, type, website = '', phone = '', role = '', companySize = '', contactTopic = '', language = 'en' } = value;
  if (typeof type !== 'string' || !Object.hasOwn(SUBJECTS, type)
      || !singleLine(name, 2, 100) || !singleLine(company, type === 'resource' || type === 'partner' ? 0 : 1, 120)
      || !singleLine(email, 3, 254) || !emailAddress(email.trim())
      || typeof website !== 'string' || website.trim() !== ''
      || typeof message !== 'string'
      || typeof phone !== 'string' || phone.length > 40 || !PHONE.test(phone)
      || phone.trim() !== '' && !PHONE_DIGIT.test(phone)
      || typeof role !== 'string' || role !== '' && !Object.hasOwn(ROLES, role)
      || typeof companySize !== 'string' || companySize !== '' && !COMPANY_SIZES.has(companySize)
      || typeof contactTopic !== 'string' || contactTopic !== '' && !Object.hasOwn(CONTACT_TOPICS, contactTopic)
      || !['en', 'ar'].includes(language)) return null;
  const cleanMessage = message.replace(/\r\n/g, '\n').trim();
  if (cleanMessage.length < 10 || cleanMessage.length > 3000
      || /[\u0000-\u0008\u000b-\u001f\u007f]/.test(cleanMessage)) return null;
  const market = type === 'partner' ? marketName(value.market) : '';
  if (type === 'partner' && !market) return null;
  const qualified = market ? 'Referral market: ' + market + '\n' + cleanMessage : cleanMessage;
  if (qualified.length > 3000) return null;
  const note = entryNote(value.entry);
  return {
    ...(note && qualified.length + note.length <= 3000 ? { visit: note } : {}),
    name: name.trim(), email: email.trim(), company: company.trim(), message: qualified, type,
    phone: phone.trim(), role, companySize, contactTopic, language,
    ...(typeof value.elapsedMs === 'number' && Number.isFinite(value.elapsedMs) ? { elapsedMs: value.elapsedMs } : {}),
  };
}

// Likely-spam check (owner fix list, 15 December 2026). A flagged enquiry is still
// accepted with the usual reply, so a bot learns nothing, but it is filed in the
// CRM's Spam list without a new-enquiry email. Staff can move it back to New.
const MIN_FILL_MS = 3000;
const SPAM_THRESHOLD = 2;
const LINK = /\bhttps?:\/\/|\bwww\.[a-z0-9-]/gi;
const SPAM_WORDS = /\b(?:backlinks?|guest posts?|casino|betting|viagra|cialis|forex|bitcoin|crypto(?:currency)?|seo (?:services?|agency|experts?|packages?)|first page of google|rank(?:ing)? (?:your|on) (?:website|google)|website traffic|email lists?|lead lists?|buy followers)\b/i;
const UNEXPECTED_SCRIPT = /[\u0400-\u04ff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]/g;
export const SPAM_REASONS = { 'too-fast': 2, 'link-in-name': 2, 'many-links': 1, 'spam-words': 1, 'promotion-link': 1, 'unexpected-script': 1 };

/** Returns the reasons an enquiry looks like spam, or [] when it does not score high enough. */
export function spamReasons(enquiry, elapsedMs) {
  const reasons = [];
  // Older pages in a visitor's cache send no timing (undefined or -1): never flag those for speed.
  if (typeof elapsedMs === 'number' && Number.isFinite(elapsedMs) && elapsedMs >= 0 && elapsedMs < MIN_FILL_MS) reasons.push('too-fast');
  if (/https?:\/\/|www\./i.test(`${enquiry.name} ${enquiry.company}`)) reasons.push('link-in-name');
  if ((enquiry.message.match(LINK) || []).length >= 3) reasons.push('many-links');
  const pitch = SPAM_WORDS.test(`${enquiry.company} ${enquiry.message}`) ||
    /خدمات السيو|شراء متابعين|بيع روابط|تصدّر نتائج البحث/.test(enquiry.message);
  if (pitch) {
    reasons.push('spam-words');
    if (!reasons.includes('many-links') && (enquiry.message.match(LINK) || []).length)
      reasons.push('promotion-link');
  }
  const letters = (enquiry.message.match(/\p{L}/gu) || []).length;
  if (letters && (enquiry.message.match(UNEXPECTED_SCRIPT) || []).length / letters > 0.3) reasons.push('unexpected-script');
  const score = reasons.reduce((sum, reason) => sum + SPAM_REASONS[reason], 0);
  return score >= SPAM_THRESHOLD ? reasons : [];
}

function enquiryMailText(enquiry) {
  const lines = [
    `Enquiry: ${enquiry.type}`, `Name: ${enquiry.name}`,
    `Company: ${enquiry.company || 'Not provided'}`, `Reply email: ${enquiry.email}`,
  ];
  if (enquiry.phone) lines.push(`Phone: ${enquiry.phone}`);
  if (enquiry.role) lines.push(`Role: ${ROLES[enquiry.role]}`);
  if (enquiry.companySize) lines.push(`Company size: ${enquiry.companySize}`);
  if (enquiry.contactTopic) lines.push(`Contact topic: ${CONTACT_TOPICS[enquiry.contactTopic]}`);
  return lines.join('\n') + `\n\n${enquiry.message}`;
}

function sendJson(res, status, message, extraHeaders = {}) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    'X-Robots-Tag': 'noindex, nofollow',
    ...extraHeaders,
  });
  res.end(JSON.stringify({ ok: status === 200, message }));
}

export function permittedOrigin(req, configuredOrigins) {
  const origin = req.headers.origin;
  if (!origin || origin === 'null' || req.headers['sec-fetch-site'] === 'cross-site') return false;
  try {
    const parsed = new URL(origin);
    if (!['https:', 'http:'].includes(parsed.protocol) || parsed.origin !== origin) return false;
    if (configuredOrigins.length) return configuredOrigins.includes(origin);
    // Local development only. Production must set PUBLIC_ORIGIN explicitly.
    const host = req.headers.host;
    return Boolean(host && origin === `http://${host}`);
  } catch {
    return false;
  }
}

function loopback(address) {
  return address === '127.0.0.1' || address === '::1' || address === '::ffff:127.0.0.1';
}

export function clientAddress(req, trustLoopbackProxy, trustedProxyIP) {
  const remote = req.socket.remoteAddress || 'unknown';
  const forwarded = req.headers['x-forwarded-for'];
  // A trusted local reverse proxy must overwrite X-Forwarded-For with ONE IP.
  const exactProxy = trustedProxyIP && (remote === trustedProxyIP || remote === `::ffff:${trustedProxyIP}`);
  if ((trustLoopbackProxy && loopback(remote) || exactProxy) && typeof forwarded === 'string' && isIP(forwarded)) return forwarded;
  return remote;
}

async function readJson(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    let rejected = false;
    const chunks = [];
    req.on('data', chunk => {
      if (rejected) return; // Drain excess input without retaining it or resetting the response socket.
      size += chunk.length;
      if (size > MAX_BODY_BYTES) {
        rejected = true;
        chunks.length = 0;
        const error = new Error('request-too-large');
        error.status = 413;
        reject(error);
        return;
      }
      chunks.push(chunk);
    });
    req.once('end', () => {
      if (rejected) return;
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));
      } catch {
        reject(new Error('invalid-json'));
      }
    });
    req.once('error', () => reject(new Error('unreadable-request')));
    req.once('aborted', () => reject(new Error('aborted-request')));
  });
}

function intakeSettings(env) {
  const url = env.ENQUIRY_INTAKE_URL;
  const key = env.ENQUIRY_INTAKE_KEY;
  if (!url || !key || key.length < 32 || SINGLE_LINE_CONTROL.test(key)) return null;
  try {
    const parsed = new URL(url);
    if (!['http:', 'https:'].includes(parsed.protocol) || parsed.username || parsed.password) return null;
    return { url: parsed, key, host: env.ENQUIRY_INTAKE_HOST || 'jakh.net' };
  } catch {
    return null;
  }
}

/** Save one enquiry in JAKH ERP over the gateway's internal listener. */
function erpIntake({ url, key, host }) {
  return payload => new Promise(resolve => {
    const body = JSON.stringify(payload);
    const send = url.protocol === 'https:' ? httpsRequest : httpRequest;
    const req = send(url, { method: 'POST', timeout: 8000, headers: {
      Host: host, Authorization: `Bearer ${key}`, 'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    } }, res => {
      const chunks = [];
      let size = 0;
      res.on('data', chunk => { size += chunk.length; if (size <= 4096) chunks.push(chunk); });
      res.on('end', () => {
        try {
          resolve(res.statusCode === 200 && JSON.parse(Buffer.concat(chunks).toString('utf8')).ok === true);
        } catch {
          resolve(false);
        }
      });
      res.on('error', () => resolve(false));
    });
    req.on('timeout', () => req.destroy(new Error('intake-timeout')));
    req.on('error', () => resolve(false));
    req.end(body);
  });
}

/** Brevo transactional email API (HTTPS); same sendMail shape as nodemailer. */
export function brevoTransport(apiKey, { fetchImpl = fetch, url = 'https://api.brevo.com/v3/smtp/email' } = {}) {
  return {
    async sendMail({ from, to, replyTo, subject, text }) {
      const response = await fetchImpl(url, {
        method: 'POST', signal: AbortSignal.timeout(15_000),
        headers: { 'api-key': apiKey, 'content-type': 'application/json', accept: 'application/json' },
        body: JSON.stringify({ sender: { email: from }, to: [{ email: to }], replyTo: { email: replyTo }, subject, textContent: text }),
      });
      if (!response.ok) {
        const error = new Error('brevo-refused');
        error.code = 'EMESSAGE';
        error.responseCode = response.status;
        throw error;
      }
      return { accepted: [to] };
    },
  };
}

function mailSettings(env, injectedTransport) {
  const from = env.SMTP_FROM;
  const recipient = env.ENQUIRY_RECIPIENT;
  if (!emailAddress(from) || !emailAddress(recipient)) return null;
  if (injectedTransport) return { from, recipient };
  if (env.BREVO_API_KEY) {
    return env.BREVO_API_KEY.length < 32 || SINGLE_LINE_CONTROL.test(env.BREVO_API_KEY)
      ? null : { from, recipient, brevoKey: env.BREVO_API_KEY };
  }
  const port = Number(env.SMTP_PORT || 587);
  if (!env.SMTP_HOST || SINGLE_LINE_CONTROL.test(env.SMTP_HOST)
      || !Number.isInteger(port) || port < 1 || port > 65535
      || !env.SMTP_USER || !env.SMTP_PASS
      || SINGLE_LINE_CONTROL.test(env.SMTP_USER)
      || !['true', 'false', undefined].includes(env.SMTP_SECURE)) return null;
  const secure = env.SMTP_SECURE === undefined ? port === 465 : env.SMTP_SECURE === 'true';
  return { from, recipient, options: {
    host: env.SMTP_HOST, port, secure, requireTLS: !secure,
    auth: { user: env.SMTP_USER, pass: env.SMTP_PASS },
    tls: { minVersion: 'TLSv1.2' },
    connectionTimeout: 10_000, greetingTimeout: 10_000, socketTimeout: 15_000,
    disableFileAccess: true, disableUrlAccess: true,
    logger: false, debug: false,
  } };
}

/** Connect-compatible middleware; transport injection never contacts a real SMTP server. */
export function createEnquiryMiddleware({ env = process.env, transport, intake, now = Date.now, allowedOrigins } = {}) {
  const origins = allowedOrigins ?? (env.PUBLIC_ORIGIN ? [env.PUBLIC_ORIGIN] : []);
  const trustLoopbackProxy = env.TRUST_PROXY_LOOPBACK === 'true';
  // Docker deployments may trust ONE fixed gateway address on a dedicated
  // network. Never accept arbitrary X-Forwarded-For or a proxy subnet/range.
  const trustedProxyIP = env.TRUST_PROXY_IP || '';
  if (trustedProxyIP && !isIP(trustedProxyIP)) throw new Error('Invalid TRUST_PROXY_IP');
  const buckets = new Map();
  let mailTransport = transport;
  const intakeConfig = intake ? null : intakeSettings(env);
  const saveToErp = intake || (intakeConfig ? erpIntake(intakeConfig) : null);
  let lastSweep = 0;

  return async function enquiryMiddleware(req, res, next = () => sendJson(res, 404, 'Page not found.')) {
    if ((req.url || '').split('?')[0] !== '/api/enquiries') return next();
    if (req.method !== 'POST') return sendJson(res, 405, 'Use the enquiry form to send a message.', { Allow: 'POST' });
    if (!permittedOrigin(req, origins)) return sendJson(res, 403, 'Please send your enquiry from this website.');
    if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(req.headers['content-type'] || '')
        || !['identity', undefined].includes(req.headers['content-encoding'])) {
      return sendJson(res, 415, 'Please send the form as JSON.');
    }
    const length = Number(req.headers['content-length']);
    if (Number.isFinite(length) && length > MAX_BODY_BYTES) return sendJson(res, 413, 'Your enquiry is too long. Please shorten it.');

    const time = now();
    if (time - lastSweep > 60_000) {
      for (const [key, bucket] of buckets) if (bucket.until <= time) buckets.delete(key);
      lastSweep = time;
    }
    const ip = clientAddress(req, trustLoopbackProxy, trustedProxyIP);
    let bucket = buckets.get(ip);
    if (!bucket || bucket.until <= time) {
      if (buckets.size >= MAX_BUCKETS && !bucket) return sendJson(res, 429, 'Please try again in a few minutes.', { 'Retry-After': '900' });
      bucket = { count: 0, until: time + WINDOW_MS };
      buckets.set(ip, bucket);
    }
    if (++bucket.count > MAX_ATTEMPTS) {
      return sendJson(res, 429, 'Too many enquiries. Please try again later.', { 'Retry-After': String(Math.ceil((bucket.until - time) / 1000)) });
    }

    let enquiry;
    try {
      enquiry = validateEnquiry(await readJson(req));
    } catch (error) {
      return sendJson(res, error.status === 413 ? 413 : 400, 'We could not read your enquiry. Please check the form and try again.');
    }
    if (!enquiry) return sendJson(res, 400, 'Please check the form fields and try again.');
    const { elapsedMs, visit, ...fields } = enquiry;
    enquiry = fields;
    const suspect = spamReasons(enquiry, elapsedMs);
    if (visit) enquiry.message += visit;
    if (suspect.length) console.warn(JSON.stringify({ event: 'enquiry_likely_spam', reasons: suspect }));
    if (saveToErp) {
      // JAKH ERP is the system of record and notifies administrators. The
      // same submission ID makes the retry idempotent. Email is the fallback.
      const submission = { ...enquiry, submissionId: randomUUID(), ...(suspect.length ? { spamReasons: suspect } : {}) };
      for (let attempt = 0; attempt < 2; attempt += 1) {
        let stored = false;
        try {
          stored = await saveToErp(submission);
        } catch {
          stored = false;
        }
        if (stored === true) return sendJson(res, 200, 'Your enquiry has been sent. We will be in touch soon.');
      }
      console.warn(JSON.stringify({ event: 'enquiry_erp_intake_failure' }));
    }
    const settings = mailSettings(env, transport);
    if (!settings) return sendJson(res, 503, 'Enquiry delivery is not available yet. Your message has not been sent. Please try again later.');

    try {
      if (!mailTransport && settings.brevoKey) {
        mailTransport = brevoTransport(settings.brevoKey);
      } else if (!mailTransport) {
        const { default: nodemailer } = await import('nodemailer');
        mailTransport = nodemailer.createTransport(settings.options);
      }
      const result = await mailTransport.sendMail({
        from: settings.from, to: settings.recipient, replyTo: enquiry.email,
        subject: `${suspect.length ? '[Likely spam] ' : ''}${SUBJECTS[enquiry.type]}`,
        text: enquiryMailText(enquiry),
        disableFileAccess: true, disableUrlAccess: true,
      });
      if (!Array.isArray(result.accepted) || !result.accepted.some(address => typeof address === 'string' && address.toLowerCase() === settings.recipient.toLowerCase())) {
        return sendJson(res, 503, 'Our mail service did not accept your enquiry. Please try again later.');
      }
      return sendJson(res, 200, 'Your enquiry has been sent. We will be in touch soon.');
    } catch (error) {
      logSmtpFailure(error);
      return sendJson(res, 503, 'We could not send your enquiry. Please try again later.');
    }
  };
}
