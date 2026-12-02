/** Hiding the browser tab while a form is still opening must not crash it (demo walkthrough, 17 November 2026).
 *
 * Loads jakh_branding/static/src/form_visibility_guard.js with a stand-in FormController whose save-on-hide reads
 * the record the way the engine does (Object.keys(root.activeFields)).
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';

const source = fs.readFileSync(new URL('../addons/jakh_branding/static/src/form_visibility_guard.js', import.meta.url), 'utf8');
assert.match(source, /patch\(FormController\.prototype/, 'patches the engine form controller');
const body = source.replace(/^import .*$/gm, '').replace(/^export /gm, '');

const calls = [];
class FormController {
    async beforeVisibilityChange() {
        const root = this.model.root;
        calls.push(Object.keys(root.activeFields));   // the engine's read that crashed while loading
        return 'saved';
    }
}
// The patch's "super" is the original method on the extension's prototype.
const factory = new Function('patch', 'FormController', `${body}; return { hasLoadedRecord };`);
const { hasLoadedRecord } = factory((target, extension) => {
    const original = target.beforeVisibilityChange;
    Object.setPrototypeOf(extension, { beforeVisibilityChange: original });
    target.beforeVisibilityChange = extension.beforeVisibilityChange;
}, FormController);

const loading = Object.assign(new FormController(), { model: { root: undefined } });
assert.equal(await loading.beforeVisibilityChange(), undefined, 'nothing to save while the record is loading');
const noModel = Object.assign(new FormController(), {});
assert.equal(await noModel.beforeVisibilityChange(), undefined, 'nor before the model exists');
assert.deepEqual(calls, [], 'the engine read is not reached while loading');
const loaded = Object.assign(new FormController(), { model: { root: { activeFields: { name: {} } } } });
assert.equal(await loaded.beforeVisibilityChange(), 'saved', 'a loaded form still saves when the tab is hidden');
assert.deepEqual(calls, [['name']]);
assert.equal(hasLoadedRecord(null), false);
assert.equal(hasLoadedRecord({ model: { root: { activeFields: {} } } }), true);

// The error box body is JAKH's own text, which has Arabic (the engine's has none).
const dialog = fs.readFileSync(new URL('../addons/jakh_branding/static/src/backend_branding.xml', import.meta.url), 'utf8');
assert.match(dialog, /t-inherit="web\.ErrorDialog"/);
const catalogue = fs.readFileSync(new URL('../addons/jakh_branding/i18n/ar.po', import.meta.url), 'utf8').replace(/"\n"/g, '');
const text = 'Something went wrong. Try again; if it happens again, send this report to your JAKH ERP support contact.';
assert.ok(dialog.includes(text));
assert.match(catalogue, new RegExp(`msgid "${text.replace(/[.;]/g, '\\$&')}"\nmsgstr "[^"]+"`),
    'the error box body has an Arabic translation');
console.log('Form visibility guard and translated error box passed');
