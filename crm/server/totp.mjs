// Time-based one-time codes (RFC 6238: SHA-1, 30 seconds, 6 digits), as every
// authenticator app uses, and single-use recovery codes. Only hashes of the
// recovery codes are stored; a code's time step is never accepted twice.
import { createHash, createHmac, randomBytes, timingSafeEqual } from 'node:crypto';

const ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

export function base32(buffer) {
  let bits = 0;
  let value = 0;
  let out = '';
  for (const byte of buffer) {
    value = (value << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      out += ALPHABET[(value >>> (bits - 5)) & 31];
      bits -= 5;
    }
  }
  if (bits > 0) out += ALPHABET[(value << (5 - bits)) & 31];
  return out;
}

export function fromBase32(text) {
  let bits = 0;
  let value = 0;
  const bytes = [];
  for (const character of text.replace(/[\s=]/g, '').toUpperCase()) {
    const index = ALPHABET.indexOf(character);
    if (index < 0) throw new Error('invalid-base32');
    value = (value << 5) | index;
    bits += 5;
    if (bits >= 8) {
      bytes.push((value >>> (bits - 8)) & 255);
      bits -= 8;
    }
  }
  return Buffer.from(bytes);
}

export const newSecret = () => base32(randomBytes(20));

export function codeAt(secret, step) {
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const digest = createHmac('sha1', fromBase32(secret)).update(counter).digest();
  const offset = digest[digest.length - 1] & 15;
  const number = (digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return String(number).padStart(6, '0');
}

/** The time step the code belongs to (now, or one step either side), or null. */
export function verifyCode(secret, code, now, lastStep = null) {
  if (typeof code !== 'string' || !/^\d{6}$/.test(code.trim())) return null;
  const current = Math.floor(now / 30000);
  for (const step of [current, current - 1, current + 1]) {
    if (lastStep !== null && step <= lastStep) continue;
    if (timingSafeEqual(Buffer.from(codeAt(secret, step)), Buffer.from(code.trim()))) return step;
  }
  return null;
}

export function otpauthUri(secret, email, issuer = 'JAKH CRM') {
  return `otpauth://totp/${encodeURIComponent(`${issuer}:${email}`)}?secret=${secret}&issuer=${encodeURIComponent(issuer)}&algorithm=SHA1&digits=6&period=30`;
}

const hash = code => createHash('sha256').update(code.replace(/[\s-]/g, '').toLowerCase()).digest('hex');

export function newRecoveryCodes() {
  const codes = Array.from({ length: 10 }, () => randomBytes(5).toString('hex').replace(/(.{5})/, '$1-'));
  return { codes, hashes: codes.map(hash) };
}

/** Uses up a matching recovery code: returns the remaining hashes, or null if none matched. */
export function useRecoveryCode(hashes, code) {
  if (typeof code !== 'string' || code.length > 20) return null;
  const wanted = hash(code);
  const index = hashes.findIndex(item => timingSafeEqual(Buffer.from(item, 'hex'), Buffer.from(wanted, 'hex')));
  return index < 0 ? null : hashes.filter((_, position) => position !== index);
}
