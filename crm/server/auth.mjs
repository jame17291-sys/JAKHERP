// Accounts and sessions. Passwords are scrypt hashes; a session cookie holds a
// random token whose SHA-256 is stored, never the token itself.
import { createHash, randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import { all, get, insert, run } from './db.mjs';
import { HttpError } from './validate.mjs';

const SCRYPT = { N: 2 ** 15, r: 8, p: 1, maxmem: 64 * 1024 * 1024 };
const KEY_LENGTH = 64;
export const SESSION_IDLE_MS = 7 * 24 * 60 * 60 * 1000;
export const SESSION_MAX_MS = 30 * 24 * 60 * 60 * 1000;
export const MIN_PASSWORD = 12;
const FAILURE_WINDOW_MS = 15 * 60 * 1000;
const MAX_FAILURES_PER_IP = 10;
const MAX_FAILURES_PER_ACCOUNT = 5;

export function sha256(value) {
  return createHash('sha256').update(value).digest('hex');
}

export function hashPassword(password) {
  const salt = randomBytes(16);
  const hash = scryptSync(password, salt, KEY_LENGTH, SCRYPT);
  return `scrypt$${SCRYPT.N}$${SCRYPT.r}$${SCRYPT.p}$${salt.toString('base64')}$${hash.toString('base64')}`;
}

export function verifyPassword(password, stored) {
  const parts = typeof stored === 'string' ? stored.split('$') : [];
  if (parts.length !== 6 || parts[0] !== 'scrypt') return false;
  const [N, r, p] = parts.slice(1, 4).map(Number);
  const salt = Buffer.from(parts[4], 'base64');
  const expected = Buffer.from(parts[5], 'base64');
  const actual = scryptSync(password, salt, expected.length, { N, r, p, maxmem: SCRYPT.maxmem });
  return timingSafeEqual(actual, expected);
}

// Used when the email is unknown, so a wrong address costs the same time.
const DUMMY_HASH = hashPassword(randomBytes(18).toString('base64'));

export function passwordProblem(password) {
  if (typeof password !== 'string' || password.length < MIN_PASSWORD) return `Use at least ${MIN_PASSWORD} characters.`;
  if (password.length > 200) return 'Use at most 200 characters.';
  if (/^(.)\1+$/.test(password)) return 'Choose a password that is not one repeated character.';
  return null;
}

export function createUser(db, { email, name, password }, now) {
  const problem = passwordProblem(password);
  if (problem) throw new HttpError(400, problem);
  const iso = new Date(now).toISOString();
  return insert(db, 'users', { email: email.trim(), name: name.trim(), password_hash: hashPassword(password), active: 1, created_at: iso, password_changed_at: iso });
}

export function setPassword(db, userId, password, now) {
  const problem = passwordProblem(password);
  if (problem) throw new HttpError(400, problem);
  run(db, 'UPDATE users SET password_hash = ?, password_changed_at = ? WHERE id = ?', hashPassword(password), new Date(now).toISOString(), userId);
  run(db, 'DELETE FROM sessions WHERE user_id = ?', userId);
}

/** Login failures are counted per address and per account, in memory. */
export function createLimiter() {
  const failures = new Map();
  function recent(key, now) {
    const list = (failures.get(key) || []).filter(time => now - time < FAILURE_WINDOW_MS);
    if (list.length) failures.set(key, list); else failures.delete(key);
    return list;
  }
  return {
    blocked(ip, email, now) {
      if (failures.size > 20_000) failures.clear();
      return recent(`ip:${ip}`, now).length >= MAX_FAILURES_PER_IP
        || recent(`account:${email.toLowerCase()}`, now).length >= MAX_FAILURES_PER_ACCOUNT;
    },
    fail(ip, email, now) {
      for (const key of [`ip:${ip}`, `account:${email.toLowerCase()}`]) failures.set(key, [...recent(key, now), now]);
    },
    succeed(email) {
      failures.delete(`account:${email.toLowerCase()}`);
    },
  };
}

export function login(db, limiter, { email, password, ip }, now) {
  if (typeof email !== 'string' || typeof password !== 'string' || email.length > 254 || password.length > 200) {
    throw new HttpError(400, 'Enter your email and password.');
  }
  if (limiter.blocked(ip, email, now)) throw new HttpError(429, 'Too many attempts. Wait 15 minutes and try again.');
  const user = get(db, 'SELECT * FROM users WHERE email = ? AND active = 1', email.trim());
  const ok = verifyPassword(password, user ? user.password_hash : DUMMY_HASH) && Boolean(user);
  if (!ok) {
    limiter.fail(ip, email, now);
    throw new HttpError(401, 'The email or password is not right.');
  }
  limiter.succeed(email);
  run(db, 'DELETE FROM sessions WHERE expires_at <= ? OR seen_at <= ?', now, now - SESSION_IDLE_MS);
  const token = randomBytes(32).toString('base64url');
  const csrf = randomBytes(24).toString('base64url');
  run(db, 'INSERT INTO sessions (token_hash, user_id, csrf, created_at, seen_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)',
    sha256(token), user.id, csrf, now, now, now + SESSION_MAX_MS);
  return { token, csrf, user: publicUser(user) };
}

export function session(db, token, now) {
  if (typeof token !== 'string' || token.length < 20 || token.length > 100) return null;
  const row = get(db, `SELECT sessions.token_hash, sessions.csrf, sessions.seen_at, sessions.expires_at, users.id, users.email, users.name
    FROM sessions JOIN users ON users.id = sessions.user_id WHERE sessions.token_hash = ? AND users.active = 1`, sha256(token));
  if (!row || row.expires_at <= now || row.seen_at <= now - SESSION_IDLE_MS) return null;
  if (now - row.seen_at > 60_000) run(db, 'UPDATE sessions SET seen_at = ? WHERE token_hash = ?', now, row.token_hash);
  return { tokenHash: row.token_hash, csrf: row.csrf, user: publicUser(row) };
}

export function logout(db, tokenHash) {
  run(db, 'DELETE FROM sessions WHERE token_hash = ?', tokenHash);
}

export function logoutEverywhere(db, userId) {
  run(db, 'DELETE FROM sessions WHERE user_id = ?', userId);
}

export function sessionCount(db, userId, now) {
  return all(db, 'SELECT token_hash FROM sessions WHERE user_id = ? AND expires_at > ? AND seen_at > ?', userId, now, now - SESSION_IDLE_MS).length;
}

function publicUser(row) {
  return { id: row.id, email: row.email, name: row.name };
}

/** The website's intake key: only its SHA-256 is kept, compared in constant time. */
export function intakeKeyMatches(expectedHex, presented) {
  if (typeof expectedHex !== 'string' || !/^[0-9a-f]{64}$/.test(expectedHex)) return false;
  if (typeof presented !== 'string' || presented.length < 32 || presented.length > 512) return false;
  return timingSafeEqual(Buffer.from(sha256(presented), 'hex'), Buffer.from(expectedHex, 'hex'));
}
