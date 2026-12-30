// JAKH's own documents (price notes, proposal templates, signed licences): staff
// only, never shown in the customer portal. A document keeps every version of its
// file. "Admins only" documents do not exist for the other roles. The files use
// the same table, type check and 5 MB limit as ticket attachments.
//
// A file arrives in parts of at most 512 KB, because the gateway takes requests up
// to 1 MB on ops.jakh.net. Parts wait in memory until the document is saved; a
// restart in between only means uploading again.
import { randomBytes } from 'node:crypto';
import { all, get, insert, run, touch, transaction, update } from './db.mjs';
import { iso, need } from './common.mjs';
import { MAX_FILE_BYTES, acceptFiles, checkFile } from './files.mjs';
import { FieldError, HttpError, requireVersion, rules as r, validate } from './validate.mjs';

export const LIBRARY_ACCESS = { admin: 'Admins only', team: 'Everyone on the team' };
export const PART_BYTES = 512 * 1024;
const UPLOAD_MINUTES = 15;
const MAX_WAITING = 5;
const FIELDS = {
  title: ['Title', r.line(160, { required: true })],
  access: ['Who can open it', r.choice(LIBRARY_ACCESS, { required: true })],
  note: ['Note', r.text(1000)],
};

/** Files on their way in: start, then the parts in order, then take() when the document is saved. */
export function createUploads() {
  const waiting = new Map();
  const mine = (ctx, token) => {
    const upload = typeof token === 'string' ? waiting.get(token) : null;
    if (!upload || upload.userId !== ctx.user.id || upload.expires < ctx.now) throw new FieldError('file', 'The upload was interrupted. Choose the file again.');
    return upload;
  };
  return {
    start(ctx, input) {
      const { name, type } = checkFile(input);
      const size = input.size;
      if (!Number.isInteger(size) || size < 1 || size > MAX_FILE_BYTES) throw new FieldError('file', `${name}: files must be under 5 MB.`);
      for (const [token, upload] of waiting) if (upload.expires < ctx.now) waiting.delete(token);
      const own = [...waiting].filter(([, upload]) => upload.userId === ctx.user.id);
      if (own.length >= MAX_WAITING) waiting.delete(own[0][0]);   // an abandoned one: the oldest gives way
      const token = randomBytes(24).toString('base64url');
      waiting.set(token, { userId: ctx.user.id, name, type, size, parts: [], received: 0, expires: ctx.now + UPLOAD_MINUTES * 60000 });
      return { upload: token, part_bytes: PART_BYTES };
    },
    part(ctx, input) {
      const upload = mine(ctx, input.upload);
      if (input.index !== upload.parts.length) throw new FieldError('file', 'The upload was interrupted. Choose the file again.');
      const bytes = Buffer.from(String(input.data || ''), 'base64');
      if (!bytes.length || bytes.length > PART_BYTES || upload.received + bytes.length > upload.size) throw new FieldError('file', 'The file could not be read. Choose it again.');
      upload.parts.push(bytes);
      upload.received += bytes.length;
      return { received: upload.received, size: upload.size };
    },
    /** The complete file, checked like a ticket attachment. The upload is used up by drop() once the save succeeded. */
    take(ctx, token) {
      if (!token) throw new FieldError('file', 'Choose a file.');
      const upload = mine(ctx, token);
      if (upload.received !== upload.size) throw new FieldError('file', 'The upload was interrupted. Choose the file again.');
      return acceptFiles([{ name: upload.name, type: upload.type, data: Buffer.concat(upload.parts).toString('base64') }])[0];
    },
    drop(token) { waiting.delete(token); },
  };
}

const sees = (ctx, document) => ctx.user.role === 'admin' || document.access === 'team';

export function listLibrary(ctx) {
  const versions = all(ctx.db, `SELECT library_files.document_id, files.id, files.name, files.type, files.size, files.created_at, users.name AS added_by
    FROM library_files JOIN files ON files.id = library_files.file_id LEFT JOIN users ON users.id = library_files.user_id ORDER BY library_files.id DESC`);
  return all(ctx.db, 'SELECT id, title, access, note, created_at, updated_at, version FROM library_documents ORDER BY title COLLATE NOCASE, id')
    .filter(document => sees(ctx, document))
    .map(document => ({ ...document, files: versions.filter(file => file.document_id === document.id).map(({ document_id: _, ...file }) => file) }));
}

function addFile(ctx, documentId, file) {
  const fileId = insert(ctx.db, 'files', { ...file, created_at: iso(ctx) });
  insert(ctx.db, 'library_files', { document_id: documentId, file_id: fileId, user_id: ctx.user.id });
}

export function createLibraryDocument(ctx, uploads, input) {
  const values = validate(FIELDS, input);
  const file = uploads.take(ctx, input.upload);
  const id = transaction(ctx.db, () => {
    const created = insert(ctx.db, 'library_documents', { ...values, created_at: iso(ctx), updated_at: iso(ctx), version: 1 });
    addFile(ctx, created, file);
    return created;
  });
  uploads.drop(input.upload);
  return { id };
}

export function updateLibraryDocument(ctx, id, input) {
  const version = requireVersion(input);
  const values = validate(FIELDS, input, { partial: true });
  return transaction(ctx.db, () => {
    need(get(ctx.db, 'SELECT id FROM library_documents WHERE id = ?', id), 'document');
    update(ctx.db, 'library_documents', id, version, values, iso(ctx));
    return { id };
  });
}

/** A newer file for the document; the earlier ones stay. */
export function addLibraryVersion(ctx, uploads, id, input) {
  const file = uploads.take(ctx, input.upload);
  transaction(ctx.db, () => {
    need(get(ctx.db, 'SELECT id FROM library_documents WHERE id = ?', id), 'document');
    const newest = get(ctx.db, 'SELECT files.sha256 FROM library_files JOIN files ON files.id = library_files.file_id WHERE library_files.document_id = ? ORDER BY library_files.id DESC LIMIT 1', id);
    if (newest?.sha256 === file.sha256) throw new FieldError('file', 'This is the same file as the newest version.');
    addFile(ctx, id, file);
    touch(ctx.db, 'library_documents', id, {}, iso(ctx));
  });
  uploads.drop(input.upload);
  return { id };
}

/** The document and every version of its file. */
export function deleteLibraryDocument(ctx, id) {
  return transaction(ctx.db, () => {
    need(get(ctx.db, 'SELECT id FROM library_documents WHERE id = ?', id), 'document');
    const files = all(ctx.db, 'SELECT file_id FROM library_files WHERE document_id = ?', id);
    run(ctx.db, 'DELETE FROM library_documents WHERE id = ?', id);
    for (const { file_id: fileId } of files) run(ctx.db, 'DELETE FROM files WHERE id = ?', fileId);
    return { ok: true };
  });
}

/** One version's file, or nothing: also for a role that may not open its document. */
export function libraryFile(ctx, fileId) {
  const file = get(ctx.db, `SELECT files.*, library_documents.access FROM files JOIN library_files ON library_files.file_id = files.id
    JOIN library_documents ON library_documents.id = library_files.document_id WHERE files.id = ?`, fileId);
  if (!file || !sees(ctx, file)) throw new HttpError(404, 'This file is not available.');
  return file;
}
