/** R44 fix: opening a locked controlled record never tries to change its files (18 November 2026).
 *
 * Opening a submitted revision or an approved material return showed "Files on locked controlled records are
 * immutable": the chatter saved a PDF preview on a locked file. Loads jakh_assurance/static/src/locked_files.js with
 * a stand-in for the engine's Attachment record and an engine-like patch() (super reaches the original method).
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const source = read('../addons/jakh_assurance/static/src/locked_files.js');
assert.match(source, /import \{ Attachment \} from "@mail\/core\/common\/attachment_model";/, 'patches the mail Attachment record');
assert.match(source, /patch\(Attachment\.prototype/);
const body = source.replace(/^import .*$/gm, '').replace(/^export /gm, '');

function patch(target, extension) {
    const original = {};
    for (const key of Object.getOwnPropertyNames(extension)) {
        const descriptor = Object.getOwnPropertyDescriptor(target, key);
        if (descriptor) {
            Object.defineProperty(original, key, descriptor);
        }
    }
    Object.setPrototypeOf(extension, original);
    for (const key of Object.getOwnPropertyNames(extension)) {
        Object.defineProperty(target, key, Object.getOwnPropertyDescriptor(extension, key));
    }
}

// The engine's Attachment, reduced to the part that saves a preview (/mail/attachment/update_thumbnail).
const saved = [];
class Attachment {
    constructor(values) { Object.assign(this, values); }
    async setThumbnail() { saved.push(this.id); return 'saved'; }
}
new Function('patch', 'Attachment', body)(patch, Attachment);

// A file on a locked record: no preview is saved, nothing is sent to the server.
assert.equal(await new Attachment({ id: 7, jakh_locked: true }).setThumbnail(), undefined);
assert.deepEqual(saved, [], 'R44 fix: no preview is saved on a locked file');
// A file on a draft, or one the server says nothing about (a discussion upload): the engine's behaviour.
assert.equal(await new Attachment({ id: 8, jakh_locked: false }).setThumbnail(), 'saved');
assert.equal(await new Attachment({ id: 9 }).setThumbnail(), 'saved');
assert.deepEqual(saved, [8, 9]);

// Loaded in the backend, where the chatter runs.
const manifest = read('../addons/jakh_assurance/__manifest__.py');
assert.match(manifest, /'web\.assets_backend': \['jakh_assurance\/static\/src\/locked_files\.js'\]/);
// The server marks the files and still refuses every change to them.
const server = read('../addons/jakh_assurance/models/documents.py');
assert.match(server, /def _store_attachment_fields\(self, res, \*\*kwargs\):/);
assert.match(server, /res\.attr\('jakh_locked', lambda attachment: attachment\.id in locked\)/);
assert.match(server, /raise ValidationError\(self\.env\._\('Files on locked controlled records are immutable\.'\)\)/);
console.log('locked files frontend: ok');
