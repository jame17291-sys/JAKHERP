// Files attached to support tickets, and JAKH's own documents (library.mjs): a
// few types only, checked by their first bytes, at most 3 per message and 5 MB
// each, kept in the database (so the daily SQLite backup has them) and only
// ever served as downloads.
import { createHash } from 'node:crypto';
import { all, get, insert } from './db.mjs';
import { HttpError } from './validate.mjs';

export const MAX_FILES = 3;
export const MAX_FILE_BYTES = 5 * 1024 * 1024;
const ZIP = [0x50, 0x4b, 0x03, 0x04];
const HEIF = /^ftyp(hei[cmsx]|hev[cmsx]|mif1|msf1)$/;
const TYPES = {
  'image/png': bytes => bytes.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])),
  'image/jpeg': bytes => bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff,
  // Photos as iPhones keep them: an ISO container whose brand is one of the HEIF family.
  'image/heic': bytes => HEIF.test(bytes.subarray(4, 12).toString('latin1')),
  'image/heif': bytes => HEIF.test(bytes.subarray(4, 12).toString('latin1')),
  'application/pdf': bytes => bytes.subarray(0, 5).toString('latin1') === '%PDF-',
  'text/plain': bytes => !bytes.includes(0),
  'text/csv': bytes => !bytes.includes(0),
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': bytes => ZIP.every((value, index) => bytes[index] === value),
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': bytes => ZIP.every((value, index) => bytes[index] === value),
};
export const ACCEPT = '.png,.jpg,.jpeg,.heic,.heif,.pdf,.txt,.csv,.xlsx,.docx';
// Some phones and computers send no type, or call a CSV an Excel file: the file's ending says it then.
const ENDINGS = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', heic: 'image/heic', heif: 'image/heif', pdf: 'application/pdf', txt: 'text/plain', csv: 'text/csv',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' };

/** A file's name, made safe, and its type, if it is one we take. */
export function checkFile(item) {
  const name = String(item?.name || 'file').replace(/[\u0000-\u001f\\/"<>]/g, '_').slice(-120);
  const sent = String(item?.type || '');
  const generic = ['', 'application/octet-stream', 'application/vnd.ms-excel', 'application/zip', 'application/x-zip-compressed'].includes(sent);
  const ending = name.split('.').at(-1).toLowerCase();
  const type = generic && Object.hasOwn(ENDINGS, ending) ? ENDINGS[ending] : sent;
  if (!Object.hasOwn(TYPES, type)) throw new HttpError(400, `${name}: attach images (PNG, JPEG, HEIC), PDF, text, CSV, Excel or Word files.`);
  return { name, type };
}

/** [{ name, type, data (base64) }] from a form or the API, checked; [] when none. */
export function acceptFiles(list) {
  if (list === undefined || list === null || list === '') return [];
  const items = typeof list === 'string' ? JSON.parse(list) : list;
  if (!Array.isArray(items)) throw new HttpError(400, 'The attachments could not be read.');
  if (items.length > MAX_FILES) throw new HttpError(400, `Attach at most ${MAX_FILES} files.`);
  return items.map(item => {
    const { name, type } = checkFile(item);
    const content = Buffer.from(String(item?.data || ''), 'base64');
    if (!content.length || content.length > MAX_FILE_BYTES) throw new HttpError(400, `${name}: files must be under 5 MB.`);
    if (!TYPES[type](content)) throw new HttpError(400, `${name}: the file does not match its type.`);
    return { name, type, size: content.length, sha256: createHash('sha256').update(content).digest('hex'), content };
  });
}

export function attach(db, ticketId, messageId, files, at) {
  for (const file of files) {
    const fileId = insert(db, 'files', { ...file, created_at: at });
    insert(db, 'ticket_files', { ticket_id: ticketId, message_id: messageId, file_id: fileId });
  }
}

export function ticketFiles(db, ticketId) {
  return all(db, `SELECT ticket_files.message_id, files.id, files.name, files.type, files.size FROM ticket_files JOIN files ON files.id = ticket_files.file_id
    WHERE ticket_files.ticket_id = ? ORDER BY files.id`, ticketId);
}

/** The file with what it belongs to, for the caller to check access. */
export function fileWithTicket(db, id) {
  return get(db, `SELECT files.*, tickets.company_id, ticket_messages.internal FROM files JOIN ticket_files ON ticket_files.file_id = files.id
    JOIN tickets ON tickets.id = ticket_files.ticket_id LEFT JOIN ticket_messages ON ticket_messages.id = ticket_files.message_id WHERE files.id = ?`, id);
}

export function download(send, res, file) {
  if (!file?.content) return send(res, 404, 'This file is not available.', { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
  return send(res, 200, file.content, { 'Content-Type': file.type, 'Content-Disposition': `attachment; filename="${file.name.replace(/[^\w.\- ]/g, '_')}"`,
    'Cache-Control': 'no-store', 'Content-Security-Policy': "default-src 'none'; sandbox", 'X-Content-Type-Options': 'nosniff' });
}
