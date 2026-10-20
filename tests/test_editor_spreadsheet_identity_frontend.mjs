/** Native hook/crop presentation changes preserve callbacks and image guards. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const asset = name => fs.readFileSync(new URL(`../addons/jakh_branding/static/src/${name}`, import.meta.url), 'utf8');
const executable = text => text.replace(/^import[\s\S]*?;\r?\n/gm, '').replace(/^export /gm, '');
const nativeRoot = process.env.JAKH_NATIVE_SOURCE;
const nativeFile = relative => fs.readFileSync(path.join(nativeRoot, 'odoo/addons', relative), 'utf8');
const nativeSource = nativeRoot ? nativeFile('spreadsheet/static/src/hooks.js') : null;
const replacement = asset('spreadsheet_hooks.js');

for (const language of ['en', 'ar']) {
    const translate = (message, module) => language === 'ar' ? `${module}:عربي:${message}` : message;
    const body = Object.freeze({ originalBody: true });
    const confirm = () => {};
    const cancel = () => {};
    const close = () => {};
    function runHook(source, module) {
        const calls = [];
        let callbacks;
        let providerCalls = 0;
        const notificationStore = { updateNotificationCallbacks(value) { callbacks = value; } };
        const context = vm.createContext({
            _t: message => translate(message, module),
            ConfirmationDialog: 'native-confirmation-component',
            stores: {
                useStore: () => notificationStore,
                useStoreProvider: () => providerCalls++,
                NotificationStore: 'native-notification-store',
            },
            useService: service => ({
                add(...args) { calls.push({ service, args }); },
            }),
        });
        vm.runInContext(executable(source) + '\nuseSpreadsheetNotificationStore();', context);
        assert.equal(providerCalls, 1);
        callbacks.askConfirmation(body, confirm, cancel);
        callbacks.askConfirmation(body, confirm);
        callbacks.raiseError(body, close);
        callbacks.notifyUser({ text: body, type: 'warning', sticky: true });
        assert.equal(calls[0].args[1].body, body);
        assert.equal(calls[0].args[1].confirm, confirm);
        assert.equal(calls[0].args[1].cancel, cancel);
        assert.equal(calls[1].args[1].body, body);
        assert.equal(typeof calls[1].args[1].cancel, 'function');
        assert.equal(calls[1].args[1].cancel(), undefined);
        assert.equal(calls[2].args[1].body, body);
        assert.equal(calls[2].args[2].onClose, close);
        assert.equal(calls[3].args[0], body);
        assert.equal(calls[3].args[1].type, 'warning');
        assert.equal(calls[3].args[1].sticky, true);
        return calls;
    }
    const calls = runHook(replacement, 'jakh_branding');
    for (const call of calls.slice(0, 3)) assert.equal(call.args[1].title, translate('JAKH ERP Spreadsheet', 'jakh_branding'));
    if (nativeSource) {
        const original = runHook(nativeSource, 'spreadsheet');
        assert.equal(original.length, calls.length);
        for (let index = 0; index < original.length; index++) {
            assert.equal(original[index].service, calls[index].service);
            assert.equal(original[index].args.length, calls[index].args.length);
        }
    }
}

if (nativeRoot) {
    const source = nativeFile('html_editor/static/src/main/media/image_crop.js');
    const patchSource = asset('editor_identity.js');
    for (const language of ['en', 'ar']) {
        const translate = (message, module) => language === 'ar' ? `${module}:عربي:${message}` : message;
        const calls = [];
        class HtmlMarkup extends String {}
        const markup = value => new HtmlMarkup(value);
        const result = Object.freeze({ nativeNotification: true });
        const notification = Object.freeze({
            add(message, ...args) {
                assert.equal(this, notification);
                calls.push({ message, args });
                return result;
            },
        });
        const media = { dataset: {}, isConnected: true, getAttribute: () => '/external-image.png' };
        const props = { media, document: {} };
        const schema = new Proxy(() => schema, { get: () => schema });
        const noop = () => {};
        const context = vm.createContext({
            Component: class {}, markup, t: schema, signal: { ref: () => () => null },
            Node: { DOCUMENT_NODE: 9 }, useProps: () => props,
            useService: () => notification, useActiveElement: noop,
            useListener: noop, useHotkey: noop, onMounted: noop, onWillDestroy: noop,
            loadImageInfo: async () => ({}),
            nativeTranslate: message => translate(message, 'html_editor'),
            _t: message => translate(message, 'jakh_branding'),
            appTranslateFn: translate,
            patch(target, extension) {
                Object.setPrototypeOf(extension, Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target)));
                Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
            },
        });
        vm.runInContext(`(function(_t) { ${executable(source)}; globalThis.ImageCrop = ImageCrop; })(nativeTranslate);`, context);
        vm.runInContext(executable(patchSource), context);
        const crop = vm.runInContext('new ImageCrop()', context);
        crop.setup();
        let closeCalls = 0;
        crop.closeCropper = () => { closeCalls++; return 'native-close-result'; };
        assert.equal(await crop.show(), 'native-close-result');
        assert.equal(crop.uncroppable, true);
        assert.equal(crop.forceClose, true);
        assert.equal(closeCalls, 1);
        assert.equal(calls.length, 1);
        assert.ok(calls[0].message instanceof HtmlMarkup);
        assert.equal(String(calls[0].message), translate('This type of image is not supported for cropping.<br/>If you want to crop it, please first download it from the original source and upload it in JAKH ERP.', 'jakh_branding'));
        assert.equal(calls[0].args[0].title, translate('This image is an external image', 'html_editor'));
        assert.equal(calls[0].args[0].type, 'warning');
        const unknown = markup('Customer Odoo text; keep unchanged');
        const options = Object.freeze({ custom: true });
        assert.equal(crop.notification.add(unknown, options), result);
        assert.equal(calls.at(-1).message, unknown);
        assert.equal(calls.at(-1).args[0], options);
        assert.notEqual(crop.notification, notification);
        notification.add('Other callers remain native', options);
        assert.equal(calls.at(-1).message, 'Other callers remain native');
    }
} else {
    console.log('SKIP native ImageCrop execution: set JAKH_NATIVE_SOURCE');
}
console.log('Spreadsheet/editor identity regressions passed.');
