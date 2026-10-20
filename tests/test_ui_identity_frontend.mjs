/** Narrow identity adapters preserve native permission and import behavior. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../addons/jakh_branding/static/src/ui_identity.js', import.meta.url), 'utf8');
const publicSource = fs.readFileSync(new URL('../addons/jakh_branding/static/src/public_identity.js', import.meta.url), 'utf8');
function executable(text) {
    return text.replace(/^import[\s\S]*?;\r?\n/gm, '').replace(/^export /gm, '');
}
function nativePatch(target, extension) {
    Object.setPrototypeOf(extension, Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target)));
    Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
}
const blocked = 'Odoo will not send notifications on this device.';
const allowed = 'Odoo will send notifications on this device!';
const brandingBlocked = 'JAKH ERP will not send notifications on this device.';
const brandingAllowed = 'JAKH ERP will send notifications on this device.';

for (const language of ['en', 'ar']) {
    const translate = (message, module) => language === 'ar' ? `${module}:عربي:${message}` : message;
    const calls = [];
    const addResult = Object.freeze({ id: 'native-notification' });
    const notification = Object.freeze({
        add(message, ...args) {
            assert.equal(this, notification, 'Native notification receiver is preserved');
            calls.push({ message, args });
            return addResult;
        },
    });
    const untouchedService = Object.freeze({ original: true });
    const services = Object.freeze({ notification, other: untouchedService });
    const environment = Object.freeze({ original: true });
    let nativeServices;
    const nativeResult = Object.freeze({ native: true });
    const service = {
        dependencies: Object.freeze(['notification']),
        start(env, dependencies) {
            assert.equal(env, environment);
            assert.equal(this, service);
            nativeServices = dependencies;
            return nativeResult;
        },
    };
    class ListRenderer {
        setup() {
            this.nativeSetupCount = (this.nativeSetupCount || 0) + 1;
            this.dropZoneTitle = 'Native title';
            this.uploadAction = Object.freeze({ native: true });
            this.dropZoneDescription = 'Native description';
        }
    }
    class KanbanRenderer extends ListRenderer {}
    const context = vm.createContext({
        BarcodeDialog: class { onError() {} },
        registry: { category() { return { contains: () => false }; } },
        notificationPermissionService: service,
        SaleFileUploadListRenderer: ListRenderer,
        SaleFileUploadKanbanRenderer: KanbanRenderer,
        patch: nativePatch,
        _t: message => translate(message, 'jakh_branding'),
        appTranslateFn(message, module) {
            assert.equal(module, 'mail', 'Native permission copy is compared in its own translation context');
            return translate(message, module);
        },
    });
    vm.runInContext(executable(source) + '\nglobalThis.adapt = jakhPermissionNotification;', context);
    assert.equal(service.start(environment, services), nativeResult, 'Native service return value survives');
    assert.equal(services.notification, notification, 'Dependency object is never mutated');
    assert.notEqual(nativeServices.notification, notification);
    assert.equal(nativeServices.other, untouchedService);
    const options = Object.freeze({ type: 'warning', title: 'Native notification title', sticky: true });
    const extraArgument = Object.freeze({ custom: true });
    for (const [original, replacement] of [[blocked, brandingBlocked], [allowed, brandingAllowed]]) {
        const result = nativeServices.notification.add(translate(original, 'mail'), options, extraArgument);
        assert.equal(result, addResult);
        assert.equal(calls.at(-1).message, translate(replacement, 'jakh_branding'));
        assert.equal(calls.at(-1).args[0], options);
        assert.equal(calls.at(-1).args[1], extraArgument);
    }
    for (const message of [
        'Customer Odoo Consulting LLC',
        `Project note: ${blocked}`,
        new String('A custom translated diagnostic'),
        null,
        undefined,
    ]) {
        assert.equal(context.adapt(message), message, 'Unknown/custom content keeps its value and identity');
        nativeServices.notification.add(message, options);
        assert.equal(calls.at(-1).message, message);
    }
    notification.add(translate(blocked, 'mail'), options);
    assert.equal(calls.at(-1).message, translate(blocked, 'mail'), 'Other notification callers are unaffected');
    for (const Renderer of [ListRenderer, KanbanRenderer]) {
        const renderer = new Renderer();
        renderer.setup();
        assert.equal(renderer.nativeSetupCount, 1);
        assert.equal(renderer.dropZoneTitle, 'Native title');
        assert.equal(renderer.uploadAction.native, true);
        assert.match(renderer.dropZoneDescription, /UBL Request for Quotation/);
        assert.match(renderer.dropZoneDescription, /Review the customer details and order lines/);
        assert.doesNotMatch(renderer.dropZoneDescription, /Odoo|automatically created/);
    }
}

// With the pinned source available, execute the actual native permission flow,
// including prompt/granted/denied state, native callbacks and change listener.
if (process.env.JAKH_NATIVE_SOURCE) {
    const nativeSource = fs.readFileSync(path.join(process.env.JAKH_NATIVE_SOURCE,
        'odoo/addons/mail/static/src/core/common/notification_permission_service.js'), 'utf8');
    for (const language of ['en', 'ar']) {
        for (const decision of ['granted', 'denied']) {
            const translate = (message, module) => language === 'ar' ? `${module}:عربي:${message}` : message;
            const notifications = [];
            let query;
            let requested = 0;
            let listener;
            const permission = { state: 'prompt', addEventListener(type, callback) {
                assert.equal(type, 'change'); listener = callback;
            } };
            const browser = {
                navigator: { permissions: { async query(value) { query = value; return permission; } } },
                Notification: { permission: 'default', async requestPermission() { requested++; return decision; } },
            };
            class Renderer { setup() {} }
            const context = vm.createContext({
                BarcodeDialog: class { onError() {} },
                proxy: value => value,
                location: { protocol: 'https:' }, browser,
                isAndroidApp: () => false, isDisplayStandalone: () => false,
                isIOS: () => false, isIosApp: () => false,
                registry: { category(name) {
                    if (name === 'web_tour.tours') return { contains: () => false };
                    assert.equal(name, 'services');
                    return { add(name) { assert.equal(name, 'mail.notification.permission'); } };
                } },
                nativeT: message => translate(message, 'mail'),
                _t: message => translate(message, 'jakh_branding'),
                appTranslateFn: (message, module) => translate(message, module),
                patch: nativePatch,
                SaleFileUploadListRenderer: class extends Renderer {},
                SaleFileUploadKanbanRenderer: class extends Renderer {},
            });
            vm.runInContext(executable(nativeSource).replace(/\b_t\b/g, 'nativeT') +
                '\nglobalThis.notificationPermissionService = notificationPermissionService;', context);
            vm.runInContext(executable(source), context);
            const state = await context.notificationPermissionService.start({}, {
                notification: { add(message, options) { notifications.push({ message, options }); } },
            });
            assert.equal(query.name, 'notifications');
            assert.equal(state.permission, 'prompt');
            await state.requestPermission();
            assert.equal(state.permission, decision);
            assert.equal(requested, 1);
            assert.equal(notifications.length, 1);
            assert.equal(notifications[0].message, translate(decision === 'granted' ? brandingAllowed : brandingBlocked, 'jakh_branding'));
            assert.equal(notifications[0].options.type, decision === 'granted' ? 'success' : 'warning');
            assert.equal(notifications[0].options.title, translate(decision === 'granted' ? 'Notifications allowed' : 'Notifications blocked', 'mail'));
            await state.requestPermission();
            assert.equal(requested, 1, 'Native permission state still prevents duplicate browser requests');
            permission.state = 'denied';
            listener();
            assert.equal(state.permission, 'denied', 'Native permission change handler remains installed');
        }
    }
    console.log('UI identity: actual native permission flow passed in English and Arabic for granted/denied decisions.');
} else {
    console.log('UI identity: native permission integration skipped; set JAKH_NATIVE_SOURCE to exercise pinned source.');
}
for (const language of ['en', 'ar']) {
    const translate = (message, module) => language === 'ar' ? `${module}:عربي:${message}` : message;
    const entries = new Map();
    const overrides = [];
    let reloadArgument;
    let reloadCount = 0;
    const category = {
        get(key) { assert.ok(entries.has(key)); return entries.get(key); },
        add(key, value, options) {
            if (entries.has(key)) assert.equal(options?.force, true);
            if (options?.force) overrides.push(key);
            entries.set(key, value);
            return this;
        },
    };
    const context = vm.createContext({
        registry: { category(name) { assert.equal(name, 'error_notifications'); return category; } },
        odooExceptionTitleMap: new Map([['odoo.exceptions.AccessDenied', 'Access Denied'], ['odoo.exceptions.ValidationError', 'Validation Error']]),
        nativeT: message => translate(message, 'web'),
        _t: message => translate(message, 'jakh_branding'),
        window: { location: { reload(value) { reloadArgument = value; reloadCount++; } } },
    });
    if (process.env.JAKH_NATIVE_SOURCE) {
        const native = fs.readFileSync(path.join(process.env.JAKH_NATIVE_SOURCE,
            'odoo/addons/web/static/src/public/error_notifications.js'), 'utf8');
        vm.runInContext(executable(native).replace(/\b_t\b/g, 'nativeT'), context);
    } else {
        // Fixture exercises the registry adapter's dependency boundary. The
        // optional native run above verifies actual callback implementations.
        const original = Object.freeze({ title: 'Original title', message: 'Original message',
            buttons: Object.freeze([{ close: true, click: () => context.window.location.reload(true) }]),
            sticky: true, type: 'warning' });
        entries.set('odoo.http.session.SessionExpiredException', original);
        entries.set('werkzeug.exceptions.Forbidden', original);
        entries.set('odoo.exceptions.ValidationError', Object.freeze({ title: 'Validation Error' }));
        entries.set('504', Object.freeze({ title: 'Request timeout' }));
    }
    const before = new Map(entries);
    vm.runInContext(executable(publicSource), context);
    const keys = ['odoo.http.session.SessionExpiredException', 'werkzeug.exceptions.Forbidden'];
    assert.deepEqual(overrides, keys, 'Only the two session notification keys are replaced');
    for (const key of keys) {
        const original = before.get(key);
        const replacement = entries.get(key);
        assert.notEqual(replacement, original);
        assert.equal(replacement.title, translate('JAKH ERP Session Expired', 'jakh_branding'));
        assert.equal(replacement.message, translate('Your JAKH ERP session expired. The current page is about to be refreshed.', 'jakh_branding'));
        for (const field of Object.keys(original).filter(field => !['title', 'message'].includes(field))) {
            assert.equal(replacement[field], original[field], `Native session field ${field} is preserved`);
        }
        assert.equal(replacement.buttons, original.buttons);
        replacement.buttons[0].click();
        assert.equal(reloadArgument, true);
        assert.equal(replacement.buttons[0].close, true);
    }
    assert.equal(reloadCount, keys.length);
    for (const [key, value] of before) {
        if (!keys.includes(key)) assert.equal(entries.get(key), value, `Exception mapping ${key} is unchanged`);
    }
}
console.log('UI identity: scoped notification copy, public refresh callbacks, custom content preservation and native import setup passed.');

function translated(message, module, language, substitutions) {
    let value = language === 'ar' ? `${module}:عربي:${message}` : message;
    if (substitutions) value = value.replace(/%\((\w+)\)s/g, (_, key) => substitutions[key]);
    return value;
}

if (process.env.JAKH_NATIVE_SOURCE) {
    const nativeFile = relative => fs.readFileSync(path.join(process.env.JAKH_NATIVE_SOURCE, 'odoo/addons', relative), 'utf8');
    for (const language of ['en', 'ar']) {
        for (const failure of ['NotAllowedError', 'NotFoundError', 'CustomCameraError']) {
            const callbacks = {};
            let cameraRequests = 0;
            let receivedError;
            let closed = 0;
            let detected;
            const props = {
                facingMode: 'environment',
                close: () => closed++,
                onResult: value => { detected = value; },
            };
            const schema = new Proxy(() => schema, { get: () => schema });
            const context = vm.createContext({
                Component: class {}, Dialog: class {}, CropOverlay: class {},
                t: schema, useProps: () => props, proxy: value => value,
                signal: { ref: () => () => null },
                onWillStart: callback => { callbacks.start = callback; },
                onMounted: callback => { callbacks.mounted = callback; }, onWillUnmount: () => {},
                browser: { navigator: { mediaDevices: { async getUserMedia(constraints) {
                    cameraRequests++;
                    assert.equal(constraints.video.facingMode, 'environment');
                    assert.equal(constraints.audio, false);
                    const error = new Error('Original camera diagnostic mentioning Odoo');
                    error.name = failure;
                    throw error;
                } } } },
                nativeT: (message, substitutions) => translated(message, 'web', language, substitutions),
                _t: (message, substitutions) => translated(message, 'jakh_branding', language, substitutions),
                appTranslateFn: (message, module, substitutions) => translated(message, module, language, substitutions),
                notificationPermissionService: { start() {} },
                SaleFileUploadListRenderer: class { setup() {} },
                SaleFileUploadKanbanRenderer: class { setup() {} },
                registry: { category() { return { contains: () => false }; } },
                patch: nativePatch,
            });
            const scanner = nativeFile('web/static/src/core/barcode/barcode_video_scanner.js');
            vm.runInContext(`(function(_t) { ${executable(scanner)}; globalThis.BarcodeVideoScanner = BarcodeVideoScanner; globalThis.isBarcodeScannerSupported = isBarcodeScannerSupported; })(nativeT);`, context);
            const dialogSource = nativeFile('web/static/src/core/barcode/barcode_dialog.js');
            vm.runInContext(`(function(_t) { ${executable(dialogSource)}; globalThis.BarcodeDialog = BarcodeDialog; })(nativeT);`, context);
            vm.runInContext(executable(source), context);
            assert.equal(cameraRequests, 0, 'Loading the branding module never requests camera access');
            const dialog = vm.runInContext('new BarcodeDialog()', context);
            dialog.setup();
            props.onError = error => { receivedError = error; dialog.onError(error); };
            const scannerInstance = vm.runInContext('new BarcodeVideoScanner()', context);
            scannerInstance.setup();
            assert.equal(cameraRequests, 0, 'Native setup waits for mounting before requesting access');
            await callbacks.mounted();
            assert.equal(cameraRequests, 1);
            assert.equal(dialog.state.barcodeScannerSupported, false);
            const originalMessage = receivedError.message;
            if (failure === 'NotAllowedError') {
                assert.equal(dialog.state.errorMessage, translated('Allow camera access in your browser to scan barcodes.', 'jakh_branding', language));
                assert.match(receivedError.message, /Odoo needs your authorization first/,
                    'The original scanner Error remains available for diagnostics');
            } else {
                assert.equal(dialog.state.errorMessage, originalMessage,
                    'Non-permission failures preserve their native display message');
            }
            const custom = new Error('Customer record mentions Odoo; keep this exact error');
            const beforeCustom = custom.message;
            dialog.onError(custom);
            assert.equal(dialog.state.errorMessage, beforeCustom);
            assert.equal(custom.message, beforeCustom);
            dialog.onResult('123456789');
            assert.equal(closed, 1, 'Native result callback closes the dialog once');
            assert.equal(detected, '123456789', 'Native result callback keeps its barcode payload');
        }
    }
    console.log('UI identity: native camera denial rendering, permission requests and callbacks passed in English and Arabic.');
}

for (const language of ['en', 'ar']) {
    const tours = new Map();
    const category = {
        add(key, value) { tours.set(key, value); },
        contains: key => tours.has(key),
        get: key => tours.get(key),
    };
    class HtmlMarkup extends String {}
    const context = vm.createContext({
        registry: { category(name) { assert.equal(name, 'web_tour.tours'); return category; } },
        notificationPermissionService: { start() {} },
        SaleFileUploadListRenderer: class { setup() {} }, SaleFileUploadKanbanRenderer: class { setup() {} },
        BarcodeDialog: class { onError() {} }, patch: nativePatch,
        stepUtils: { showAppsMenuItem: () => ({ nativeAppStep: true }) },
        markup: value => new HtmlMarkup(value),
        nativeT: message => translated(message, 'project', language),
        _t: message => translated(message, 'jakh_branding', language),
        appTranslateFn: (message, module, substitutions) => translated(message, module, language, substitutions),
    });
    if (process.env.JAKH_NATIVE_SOURCE) {
        const original = fs.readFileSync(path.join(process.env.JAKH_NATIVE_SOURCE, 'odoo/addons/project/static/src/js/tours/project.js'), 'utf8');
        vm.runInContext(`(function(_t) { ${executable(original)} })(nativeT);`, context);
    } else {
        tours.set('project_tour', { steps: () => [{ trigger: '.o_form_button_save', run: 'click', isActive: ['auto'],
            content: translated("You have unsaved changes - no worries! Odoo will automatically save it as you navigate.<br/> You can discard these changes from here or manually save your task.<br/>Let's save it manually.", 'project', language) }] });
    }
    const before = tours.get('project_tour').steps();
    vm.runInContext(executable(source), context);
    const after = tours.get('project_tour').steps();
    assert.equal(after.length, before.length);
    let changed = 0;
    for (let index = 0; index < before.length; index++) {
        if (String(before[index].content) !== String(after[index].content)) {
            changed++;
            assert.equal(before[index].trigger, '.o_form_button_save');
            assert.equal(before[index].run, 'click');
            assert.equal(String(after[index].content), translated('You have unsaved changes. Save the task to keep your changes, or discard them before leaving.', 'jakh_branding', language));
            assert.ok(after[index].content instanceof HtmlMarkup);
            assert.deepEqual({ ...after[index], content: null }, { ...before[index], content: null });
        } else {
            assert.deepEqual(after[index], before[index]);
        }
    }
    assert.equal(changed, 1, 'Exactly the known native save instruction changes');
    assert.equal(tours.size, 1, 'Branding never registers or imports a tour');
}
console.log('UI identity: already loaded project tour keeps every step and action, with one localized copy change.');
