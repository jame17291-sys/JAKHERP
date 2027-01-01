// The JAKH team: accounts with a role, invited by email to set their own
// password. Everyone signed in can read; what each role may change is below.
// Admins can do everything, including settings, the team and exports.
import { randomBytes } from 'node:crypto';
import { all, get, insert, run, transaction } from './db.mjs';
import { hashPassword, passwordProblem, sha256 } from './auth.mjs';
import { isEmail } from './mailer.mjs';
import { FieldError, HttpError, rules as r, validate } from './validate.mjs';

export const ROLES = {
  admin: 'Admin: everything, including settings, the team and exports',
  sales: 'Sales: enquiries, deals, quotations, companies and onboarding',
  finance: 'Finance: invoices, payments, customers and companies',
  support: 'Support: tickets, announcements and portal access',
};
export const ROLE_NAMES = { admin: 'Admin', sales: 'Sales', finance: 'Finance', support: 'Support' };
const INVITE_DAYS = 3;

const WRITES = {
  sales: [/^\/api\/(enquiries|companies|contacts|deals|quotes|customers|activities|import|demo)(\/|$)/],
  finance: [/^\/api\/(invoices|payments|customers|companies|activities)(\/|$)/, /^\/api\/quotes\/\d+\/invoice$/],
  support: [/^\/api\/(tickets|announcements|activities)(\/|$)/, /^\/api\/contacts\/\d+\/portal$/, /^\/api\/customers\/(\d+\/)?(milestones|hours|notes)(\/|$)/],
};
const OWN_ACCOUNT = /^\/api\/(logout|logout-all|password|2fa\/[a-z]+)$/;
const ADMIN_READS = [/^\/api\/export\//, /^\/api\/users(\/|$)/, /^\/api\/automation(\/|$)/, /^\/api\/privacy(\/|$)/];
const FINANCE_ONLY = [/^\/api\/(quotes|customers)\/\d+\/invoice$/];
const SALES_DOCUMENTS = ['quote', 'agreement'];

export function canWrite(role, method, path, body = {}) {
  if (role === 'admin' || OWN_ACCOUNT.test(path)) return true;
  if (FINANCE_ONLY.some(pattern => pattern.test(path))) return role === 'finance';
  if (path === '/api/emails') return SALES_DOCUMENTS.includes(body?.type) ? role === 'sales' : role === 'finance';
  if (method === 'DELETE' && /^\/api\/(payments|invoices)\//.test(path)) return role === 'finance';
  return (WRITES[role] || []).some(pattern => pattern.test(path));
}

export function canRead(role, path) {
  return role === 'admin' || !ADMIN_READS.some(pattern => pattern.test(path)) || (role === 'support' && path === '/api/inbound');
}

export function listUsers(db, now) {
  return all(db, `SELECT users.id, users.email, users.name, users.role, users.active, users.created_at, users.totp_enabled,
      users.invite_hash IS NOT NULL AS invited, users.invite_expires_at,
      (SELECT max(seen_at) FROM sessions WHERE sessions.user_id = users.id) AS seen_at
    FROM users ORDER BY users.active DESC, users.name COLLATE NOCASE`)
    .map(row => ({ ...row, active: Boolean(row.active), invited: Boolean(row.invited), invite_expired: Boolean(row.invited && row.invite_expires_at < now), two_factor: Boolean(row.totp_enabled) }));
}

/** Active people, for owner and assignee lists. */
export function userOptions(db) {
  return all(db, "SELECT id, name, role FROM users WHERE active = 1 AND invite_hash IS NULL ORDER BY name COLLATE NOCASE");
}

function newInvite(db, userId, now) {
  const value = randomBytes(32).toString('base64url');
  run(db, 'UPDATE users SET invite_hash = ?, invite_expires_at = ? WHERE id = ?', sha256(value), now + INVITE_DAYS * 86400000, userId);
  return value;
}

async function sendInvite(ctx, user, value, { mailer, origin }) {
  const link = `${origin || ''}/#/welcome/${value}`;
  const text = `Hello ${user.name.split(' ')[0]},\n\n${ctx.user?.name || 'JAKH'} added you to JAKH CRM as ${ROLE_NAMES[user.role]}.\n\nChoose your password here (the link works once, within ${INVITE_DAYS} days):\n${link}\n\nThen sign in at ${origin || 'the JAKH CRM address'} with this email address.`;
  if (!mailer) return { emailed: false, link };
  try {
    await mailer({ to: user.email, subject: 'Your JAKH CRM account', text, fromName: 'JAKH CRM' });
    return { emailed: true };
  } catch {
    return { emailed: false, link };
  }
}

export async function inviteUser(ctx, input, services) {
  const values = validate({ name: ['Name', r.line(100, { required: true })], email: ['Email', r.email({ required: true })],
    role: ['Role', r.choice(ROLES, { required: true })] }, input);
  const user = transaction(ctx.db, () => {
    if (get(ctx.db, 'SELECT id FROM users WHERE email = ?', values.email)) throw new FieldError('email', 'There is already an account with this email.');
    const id = insert(ctx.db, 'users', { email: values.email, name: values.name, role: values.role, password_hash: '!', active: 1,
      created_at: new Date(ctx.now).toISOString(), password_changed_at: new Date(ctx.now).toISOString() });
    return get(ctx.db, 'SELECT * FROM users WHERE id = ?', id);
  });
  return { id: user.id, ...(await sendInvite(ctx, user, newInvite(ctx.db, user.id, ctx.now), services)) };
}

export async function resendInvite(ctx, id, services) {
  const user = get(ctx.db, 'SELECT * FROM users WHERE id = ?', id);
  if (!user) throw new HttpError(404, 'This account no longer exists.');
  if (!user.invite_hash) throw new HttpError(400, 'This person has already chosen a password.');
  return { id, ...(await sendInvite(ctx, user, newInvite(ctx.db, id, ctx.now), services)) };
}

export function updateUser(ctx, id, input) {
  const values = validate({ role: ['Role', r.choice(ROLES)], active: ['Active', r.bool()], name: ['Name', r.line(100)] }, input, { partial: true });
  return transaction(ctx.db, () => {
    const user = get(ctx.db, 'SELECT * FROM users WHERE id = ?', id);
    if (!user) throw new HttpError(404, 'This account no longer exists.');
    const role = values.role ?? user.role;
    const active = values.active === undefined || values.active === null ? Boolean(user.active) : values.active;
    if (id === ctx.user.id && (role !== 'admin' || !active)) throw new HttpError(400, 'You cannot remove your own admin access. Ask another admin.');
    const admins = get(ctx.db, "SELECT count(*) AS n FROM users WHERE role = 'admin' AND active = 1 AND id != ?", id).n;
    if (!admins && (role !== 'admin' || !active)) throw new HttpError(400, 'JAKH CRM needs at least one active admin.');
    run(ctx.db, 'UPDATE users SET role = ?, active = ?, name = coalesce(?, name) WHERE id = ?', role, active ? 1 : 0, values.name ?? null, id);
    if (!active || role !== user.role) run(ctx.db, 'DELETE FROM sessions WHERE user_id = ?', id);   // the change applies at once
    if (!active) run(ctx.db, 'UPDATE users SET invite_hash = NULL, invite_expires_at = NULL WHERE id = ?', id);
    return { id };
  });
}

export function acceptInvite(db, { token, password }, now) {
  if (typeof token !== 'string' || token.length < 20 || token.length > 100) throw new HttpError(400, 'This link is not valid. Ask an admin for a new one.');
  const user = get(db, 'SELECT * FROM users WHERE invite_hash = ? AND active = 1', sha256(token));
  if (!user || user.invite_expires_at < now) throw new HttpError(400, 'This link has expired or was already used. Ask an admin for a new one.');
  const problem = passwordProblem(password);
  if (problem) throw new FieldError('password', problem);
  run(db, 'UPDATE users SET password_hash = ?, password_changed_at = ?, invite_hash = NULL, invite_expires_at = NULL WHERE id = ?',
    hashPassword(password), new Date(now).toISOString(), user.id);
  return { email: user.email };
}

export function notifyAssignment(ctx, { mailer, origin }, userId, subject, path) {
  if (!mailer || !userId || userId === ctx.user?.id) return;
  const user = get(ctx.db, 'SELECT email, name FROM users WHERE id = ? AND active = 1', userId);
  if (!user || !isEmail(user.email)) return;
  Promise.resolve(mailer({ to: user.email, subject, fromName: 'JAKH CRM',
    text: `${ctx.user?.name || 'Someone'} assigned this to you in JAKH CRM.${origin ? `\n\n${origin}/#${path}` : ''}` })).catch(() => {});
}
