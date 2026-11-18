/** R44: only the ERP administrator deletes — the chatter hides what the server refuses (18 November 2026).
 *
 * Loads jakh_core/static/src/delete_guard.js with stand-ins for the engine's Message record, AttachmentList and user,
 * and an engine-like patch() (super reaches the original getter or method).
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (path) => fs.readFileSync(new URL(path, import.meta.url), 'utf8');
const source = read('../addons/jakh_core/static/src/delete_guard.js');
assert.match(source, /patch\(Message\.prototype/, 'patches the mail Message record');
assert.match(source, /patch\(AttachmentList\.prototype/, 'patches the attachment list');
assert.match(source, /user\.isSystem === true/, 'the administrator is Settings (user.isSystem)');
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

// The engine's rules, simplified: the author (or an access-rights admin) may edit and delete comments.
class Message {
    constructor(values) { Object.assign(this, values); }
    get allowsEdition() { return this.isSelfAuthored; }
    get editable() { return this.allowsEdition && this.message_type === 'comment'; }
    get deletable() { return this.allowsEdition && this.message_type === 'comment'; }
}
class AttachmentList {
    constructor(env) { this.env = env; }
    showDelete(attachment) { return this.env.inComposer ? true : attachment.isDeletable; }
}
const user = { isSystem: false };
const factory = new Function('patch', 'AttachmentList', 'Message', 'user', `${body}; return { PENDING_MODELS, isErpAdministrator };`);
const { PENDING_MODELS, isErpAdministrator } = factory(patch, AttachmentList, Message, user);

const mine = new Message({ isSelfAuthored: true, message_type: 'comment' });
const theirs = new Message({ isSelfAuthored: false, message_type: 'comment' });
const posted = { res_model: 'project.task', isDeletable: true };
const pending = { res_model: 'mail.compose.message', isDeletable: true };
const scheduled = { res_model: 'mail.scheduled.message', isDeletable: true };

// A person who is not the administrator (any designation, the Construction Director, a portal contact).
assert.equal(isErpAdministrator(), false);
assert.equal(mine.allowsEdition, false, 'R44 delete rule: no edit or delete on their own posted note');
assert.equal(mine.editable, false, 'R44 delete rule: no Edit action');
assert.equal(mine.deletable, false, 'R44 delete rule: no Delete action');
assert.equal(new AttachmentList({ inComposer: false }).showDelete(posted), false, 'R44 delete rule: no "x" on a posted file');
assert.equal(new AttachmentList({ inComposer: true }).showDelete(posted), true, 'R44 delete rule: the composer still removes its uploads');
assert.equal(new AttachmentList({ inComposer: false }).showDelete(pending), true, 'R44 delete rule: a pending upload stays removable');
assert.equal(new AttachmentList({ inComposer: false }).showDelete(scheduled), true, 'R44 delete rule: an unsent scheduled message keeps its files');
assert.deepEqual(PENDING_MODELS, ['mail.compose.message', 'mail.scheduled.message']);

// The administrator keeps the engine's behaviour.
user.isSystem = true;
assert.equal(isErpAdministrator(), true);
assert.equal(mine.editable && mine.deletable, true, 'R44 delete rule: the administrator edits and deletes');
assert.equal(theirs.editable, false, "R44 delete rule: the engine's own author rule still applies to the administrator's patch");
assert.equal(new AttachmentList({ inComposer: false }).showDelete(posted), true, 'R44 delete rule: the administrator removes files');
assert.equal(new AttachmentList({ inComposer: false }).showDelete({ ...posted, isDeletable: false }), false);

// Loaded in the backend and in the portal chatter.
const manifest = read('../addons/jakh_core/__manifest__.py');
const asset = "'jakh_core/static/src/delete_guard.js'";
assert.ok(manifest.split('web.assets_backend')[1].split(']')[0].includes(asset), 'R44 delete rule: backend bundle');
assert.match(manifest, /'portal\.assets_chatter_helpers': \['jakh_core\/static\/src\/delete_guard\.js'\]/, 'R44 delete rule: portal chatter bundle');

// Lists, forms, kanban and calendar get delete="False" from the server, and delete buttons are hidden there.
const server = read('../addons/jakh_core/models/delete_guard.py');
assert.match(server, /node\.set\('delete', 'False'\)/);
assert.match(server, /node\.set\('group_delete', 'False'\)/);
assert.match(server, /button\.set\('invisible', 'True'\)/);
console.log('R44 delete rule frontend checks passed');
