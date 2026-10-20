/** Import and lazy-editor branding preserve native data and callbacks. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const asset = name => fs.readFileSync(new URL(`../addons/jakh_branding/static/src/${name}`, import.meta.url), 'utf8');
const executable = text => text.replace(/^import[\s\S]*?;\r?\n/gm, '').replace(/^export /gm, '');
const nativeRoot = process.env.JAKH_NATIVE_SOURCE;
const native = name => fs.readFileSync(path.join(nativeRoot, 'odoo/addons', name), 'utf8');
function patch(target, extension) {
    Object.setPrototypeOf(extension, Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target)));
    Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
}
const toPlain = value => JSON.parse(JSON.stringify(value));
const dateHelp = 'Use YYYY for the year, MM for the month and DD for the day. Include separators such as a dot, slash or dash. You can use a custom format or leave this empty so JAKH ERP detects the format.';
const timeHelp = "Use HH for hours in a 24-hour system, or II with 'p' for a 12-hour system. You can use a custom format or leave this empty so JAKH ERP detects the format.";

for (const language of ['en', 'ar']) {
    const translate = (message, module) => language === 'ar' ? `${module}:عربي:${message}` : message;
    const context = vm.createContext({
        _t: message => translate(message, 'jakh_branding'),
        nativeTranslate: message => translate(message, 'base_import'), patch,
        registry: { category: () => ({}) }, memoize: callback => callback,
    });
    if (nativeRoot) {
        vm.runInContext(`(function (_t) { ${executable(native('base_import/static/src/import_model.js'))}; globalThis.BaseImportModel = BaseImportModel; })(nativeTranslate);`, context);
    } else {
        vm.runInContext(`globalThis.BaseImportModel = class {
            _getCSVFormattingOptions() { return {
                date_format: {help: 'Original date help', value: '', options: ['DD/MM/YYYY'], type: 'input'},
                datetime_format: {help: 'Original time help', value: '', options: ['YYYY-MM-DD HH:mm:SS'], type: 'input'},
                encoding: {value: 'utf-8', help: 'Unrelated native help'},
            }; }
        };`, context);
    }
    const baseline = toPlain(vm.runInContext('BaseImportModel.prototype._getCSVFormattingOptions()', context));
    vm.runInContext(executable(asset('admin_identity.js')), context);
    const result = toPlain(vm.runInContext('BaseImportModel.prototype._getCSVFormattingOptions()', context));
    assert.equal(result.date_format.help, translate(dateHelp, 'jakh_branding'));
    assert.equal(result.datetime_format.help, translate(timeHelp, 'jakh_branding'));
    result.date_format.help = baseline.date_format.help;
    result.datetime_format.help = baseline.datetime_format.help;
    assert.deepEqual(result, baseline, 'Only the two known help descriptors change');
    const fresh = vm.runInContext('BaseImportModel.prototype._getCSVFormattingOptions()', context);
    fresh.date_format.value = 'Customer format with Odoo';
    assert.equal(fresh.date_format.value, 'Customer format with Odoo', 'User values are not rewritten');
}

for (const language of ['en', 'ar']) {
    const sentinel = Object.freeze({ nativeUploadAction: true });
    const schema = new Proxy(() => schema, { get: () => schema });
    class FileSelector {
        static components = {};
        constructor() { this.state = {}; this.props = {}; }
        setup(...args) { this.nativeSetupCalls = (this.nativeSetupCalls || 0) + 1; this.setupArguments = args; this.uploadAction = sentinel; }
    }
    const context = vm.createContext({
        _t: message => language === 'ar' ? `html_editor:عربي:${message}` : message,
        FileSelector, Attachment: class {}, IMAGE_EXTENSIONS: ['png'], IMAGE_MIMETYPES: ['image/png'],
        usePlugin: () => ({ isActive: () => false }), DebugModePlugin: {},
        useProps: () => ({}), t: schema, KeepLast: class {}, patch,
    });
    if (nativeRoot) {
        vm.runInContext(`${executable(native('html_editor/static/src/main/media/media_dialog/image_selector.js'))}; globalThis.ImageSelector = ImageSelector;`, context);
        vm.runInContext(`${executable(native('html_editor/static/src/main/media/media_dialog/document_selector.js'))}; globalThis.DocumentSelector = DocumentSelector;`, context);
    } else {
        vm.runInContext(`globalThis.ImageSelector = class extends FileSelector { setup(...args) { super.setup(...args); this.urlPlaceholder = 'https://www.odoo.com/logo.png'; } };
            globalThis.DocumentSelector = class extends FileSelector { setup(...args) { super.setup(...args); this.urlPlaceholder = 'https://www.odoo.com/mydocument'; } };`, context);
    }
    const baseline = vm.runInContext('[new ImageSelector(), new DocumentSelector()]', context);
    for (const selector of baseline) selector.setup(sentinel);
    vm.runInContext(executable(asset('admin_editor_identity.js')), context);
    const branded = vm.runInContext('[new ImageSelector(), new DocumentSelector()]', context);
    for (const [index, selector] of branded.entries()) {
        selector.setup(sentinel);
        assert.equal(selector.nativeSetupCalls, 1);
        assert.equal(selector.uploadAction, sentinel);
        assert.equal(selector.urlPlaceholder, index === 0 ? 'https://example.com/image.png' : 'https://example.com/document.pdf');
        const original = baseline[index];
        for (const key of Object.keys(original)) {
            if (key !== 'urlPlaceholder' && key !== 'keepLastLibraryMedia') {
                assert.deepEqual(toPlain(selector[key]), toPlain(original[key]), `Native ${key} survives`);
            }
        }
        const customerUrl = 'https://customer.example.com/Odoo-file.png';
        selector.attachmentUrl = customerUrl;
        assert.equal(selector.attachmentUrl, customerUrl);
    }
}
if (!nativeRoot) console.log('SKIP pinned native import/editor execution: set JAKH_NATIVE_SOURCE');
console.log('Admin import/editor identity regressions passed.');
