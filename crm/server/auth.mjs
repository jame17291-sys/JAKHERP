// Accounts and sessions. Passwords are scrypt hashes; a session cookie holds a
// random token whose SHA-256 is stored, never the token itself.
import { createHash, randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import { all, get, insert, run } from './db.mjs';
import { newRecoveryCodes, newSecret, otpauthUri, useRecoveryCode, verifyCode } from './totp.mjs';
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

export function login(db, limiter, { email, password, ip, code = '' }, now) {
  if (typeof email !== 'string' || typeof password !== 'string' || email.length > 254 || password.length > 200) {
    throw new HttpError(400, 'Enter your email and password.');
  }
  email = email.trim();   // the same address for the lookup and the per-account limit (" owner@…" is not a fresh count)
  if (limiter.blocked(ip, email, now)) throw new HttpError(429, 'Too many attempts. Wait 15 minutes and try again.');
  const user = get(db, 'SELECT * FROM users WHERE email = ? AND active = 1', email);
  const ok = verifyPassword(password, user ? user.password_hash : DUMMY_HASH) && Boolean(user);
  if (!ok) {
    limiter.fail(ip, email, now);
    throw new HttpError(401, 'The email or password is not right.');
  }
  if (user.totp_enabled) {
    // The second step: a code from the authenticator app, or one recovery code (used up).
    const given = typeof code === 'string' ? code.trim() : '';
    if (!given) throw new HttpError(401, 'Enter the 6-digit code from your authenticator app, or a recovery code.', { two_factor: true });
    const step = verifyCode(user.totp_secret, given, now, user.totp_last_step);
    if (step !== null) {
      run(db, 'UPDATE users SET totp_last_step = ? WHERE id = ?', step, user.id);
    } else {
      const remaining = useRecoveryCode(JSON.parse(user.recovery_hashes || '[]'), given);
      if (!remaining) {
        limiter.fail(ip, email, now);
        throw new HttpError(401, 'That code is not right. Codes change every 30 seconds.', { two_factor: true });
      }
      run(db, 'UPDATE users SET recovery_hashes = ? WHERE id = ?', JSON.stringify(remaining), user.id);
    }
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
  const row = get(db, `SELECT sessions.token_hash, sessions.csrf, sessions.seen_at, sessions.expires_at, users.id, users.email, users.name, users.role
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
  return { id: row.id, email: row.email, name: row.name, role: row.role || 'admin' };
}

// ---- Two-step sign-in -------------------------------------------------------------------

export function twoFactorStatus(db, userId) {
  const user = get(db, 'SELECT totp_enabled, recovery_hashes FROM users WHERE id = ?', userId);
  return { enabled: Boolean(user.totp_enabled), recovery_left: user.totp_enabled ? JSON.parse(user.recovery_hashes || '[]').length : 0 };
}

export function startTwoFactor(db, user) {
  if (get(db, 'SELECT totp_enabled FROM users WHERE id = ?', user.id).totp_enabled) throw new HttpError(400, 'Two-step sign-in is already on.');
  const secret = newSecret();
  run(db, 'UPDATE users SET totp_secret = ?, totp_last_step = NULL WHERE id = ?', secret, user.id);
  return { secret: secret.replace(/(.{4})/g, '$1 ').trim(), uri: otpauthUri(secret, user.email) };
}

export function enableTwoFactor(db, userId, code, now) {
  const user = get(db, 'SELECT * FROM users WHERE id = ?', userId);
  if (user.totp_enabled) throw new HttpError(400, 'Two-step sign-in is already on.');
  if (!user.totp_secret) throw new HttpError(400, 'Start the set-up first.');
  const step = verifyCode(user.totp_secret, String(code || ''), now);
  if (step === null) throw new HttpError(400, 'That code is not right. Check the time on your phone and try the newest code.', { field: 'code' });
  const { codes, hashes } = newRecoveryCodes();
  run(db, 'UPDATE users SET totp_enabled = 1, totp_last_step = ?, recovery_hashes = ? WHERE id = ?', step, JSON.stringify(hashes), userId);
  return { recovery_codes: codes };
}

export function disableTwoFactor(db, userId, password, code, now) {
  const user = get(db, 'SELECT * FROM users WHERE id = ?', userId);
  if (typeof password !== 'string' || !verifyPassword(password, user.password_hash)) throw new HttpError(400, 'Your password is not right.', { field: 'password' });
  if (user.totp_enabled && verifyCode(user.totp_secret, String(code || ''), now) === null) throw new HttpError(400, 'That code is not right.', { field: 'code' });
  run(db, 'UPDATE users SET totp_enabled = 0, totp_secret = NULL, totp_last_step = NULL, recovery_hashes = NULL WHERE id = ?', userId);
  return { enabled: false };
}

export function newRecovery(db, userId, password) {
  const user = get(db, 'SELECT * FROM users WHERE id = ?', userId);
  if (!user.totp_enabled) throw new HttpError(400, 'Two-step sign-in is off.');
  if (typeof password !== 'string' || !verifyPassword(password, user.password_hash)) throw new HttpError(400, 'Your password is not right.', { field: 'password' });
  const { codes, hashes } = newRecoveryCodes();
  run(db, 'UPDATE users SET recovery_hashes = ? WHERE id = ?', JSON.stringify(hashes), userId);
  return { recovery_codes: codes };
}

/** The website's intake key: only its SHA-256 is kept, compared in constant time. */
export function intakeKeyMatches(expectedHex, presented) {
  if (typeof expectedHex !== 'string' || !/^[0-9a-f]{64}$/.test(expectedHex)) return false;
  if (typeof presented !== 'string' || presented.length < 32 || presented.length > 512) return false;
  return timingSafeEqual(Buffer.from(sha256(presented), 'hex'), Buffer.from(expectedHex, 'hex'));
}
