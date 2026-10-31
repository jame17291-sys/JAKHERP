/** Meeting recording consent in the browser: the upload gate, guards, pre-join check and start flow.
 *
 * Static node checks of jakh_meeting's Rtc patch against stubs; no browser runs.
 * A two-browser check against a real SFU is still required (docs/MEETING-RECORDING.md).
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = name => fs.readFileSync(new URL(`../addons/jakh_meeting/${name}`, import.meta.url), 'utf8');
const executable = text => text.replace(/^import[\s\S]*?;\r?\n/gm, '').replace(/^export /gm, '');
function patch(target, extension) {
    Object.setPrototypeOf(extension, Object.create(Object.getPrototypeOf(target), Object.getOwnPropertyDescriptors(target)));
    Object.defineProperties(target, Object.getOwnPropertyDescriptors(extension));
}
const track = kind => ({ kind });
// Objects made inside the vm context come from another realm: compare their JSON.
const plain = value => JSON.parse(JSON.stringify(value));

function load(rpcAnswers = {}) {
    const calls = [];
    const log = (...entry) => calls.push(entry);
    class Rtc {
        setup() { this.notification = { add: (text, options) => log('notify', String(text), options?.type) }; }
        start() { log('native start'); }
        onChange(deps, fn) { this.effects = [...(this.effects || []), { deps, fn }]; }
        isRecording() { const s = this.recordingState || {}; return Boolean(s.audio || s.video || s.transcription); }
        async _loadSfu() { this.sfuClient = makeClient(); }
        async _handleSfuClientStateChange({ detail: { state } }) {
            log('native state', state, this.jakhBlocked);
            if (state === this.SFU_CLIENT_STATE.CONNECTED) {
                await this.sfuClient.updateUpload('audio', this.audioTrack);
                await this.sfuClient.updateUpload('camera', this.cameraTrack);
                this.recordingState = this.sfuClient.recordingState;
            }
        }
        async _handleNetworkUpdates() { log('native network'); }
        async joinCall(channel, options) { log('native join', channel.id, { ...options }); }
        clear() {
            // As native clear(): the recording state is reset, and immediate effects run,
            // before the session and channel are.
            log('native clear');
            this.recordingState = { audio: false, video: false, transcription: false };
            for (const effect of this.effects || []) effect.fn.call(this, false);
            this.localSession = undefined;
            this.localChannel = undefined;
        }
        async unmute() { log('native unmute'); }
        async setMute(muted) { log('native setMute', muted); if (this.localSession) this.localSession.is_muted = muted; }
        async toggleVideo(type, options) { log('native toggleVideo', type, options); }
        onPushToTalk() { log('native ptt'); }
        updateUpload() { log('native updateUpload'); }
        async setRecording(options) { log('native setRecording', { ...options }); }
        async leaveCall(channel) { log('native leave', channel.id); }
    }
    const uploads = [];
    function makeClient() {
        const replaced = [];
        return {
            recordingState: { audio: false, video: false, transcription: false },
            _producers: { audio: { replaceTrack: async arg => replaced.push(arg) } },
            replaced,
            async updateUpload(type, value) { uploads.push([type, value]); },
        };
    }
    const dialogs = [];
    const rpcLog = [];
    const context = vm.createContext({
        patch, console,
        _t: (text, values = {}) => text.replace(/%\((\w+)\)s/g, (_m, key) => values[key]),
        browser: { setTimeout: fn => { fn(); return 1; }, clearTimeout: () => {} },
        rpc: async (route, params) => {
            rpcLog.push([route, params]);
            const answer = rpcAnswers[route];
            if (answer instanceof Error) throw answer;
            return typeof answer === 'function' ? answer(params) : answer;
        },
        Rtc, RecordingDialog: class { onClickStartRecording() { log('native start recording'); } },
        JakhRecordingConsentDialog: class {}, JakhRecordingStartDialog: class {},
    });
    vm.runInContext(executable(read('static/src/recording_service.js')), context);
    const rtc = new Rtc();
    rtc.setup();
    rtc.dialog = { add: (component, props, options) => dialogs.push({ component, props, options }) };
    rtc.store = { env: { services: { bus_service: { subscribe: (name, fn) => log('subscribe', name, fn) } } } };
    rtc.SFU_CLIENT_STATE = { CONNECTED: 'connected', CLOSED: 'closed' };
    rtc.localChannel = { id: 7 };
    rtc.channel = rtc.localChannel;
    rtc.localSession = { is_muted: false };
    rtc.audioTrack = track('audio');
    rtc.cameraTrack = track('video');
    return { rtc, calls, uploads, dialogs, rpcLog, context, makeClient };
}

const notice = { version_id: 3, version: 2, text: 'Notice', text_en: 'Notice', text_ar: 'إشعار' };
const state = (extra = {}) => ({ call_history_id: 11, enabled: true, decision: false, may_consent: true, notice,
                                 retention_days: 90, announced_by: 'Organiser', recording_hint: false, ...extra });

// 1. The gate: allowed when nothing is recorded or announced, otherwise only after agreeing.
{
    const { context } = load();
    const may = vm.runInContext('jakhMayUpload', context);
    assert.equal(may({ recording: false, announced: false, decision: undefined }), true);
    for (const decision of [undefined, false, 'declined']) {
        assert.equal(may({ recording: true, announced: false, decision }), false, `deny by default: ${decision}`);
        assert.equal(may({ recording: false, announced: true, decision }), false, 'announced counts as recording');
    }
    assert.equal(may({ recording: true, announced: false, decision: 'agreed' }), true);
}

// 2. Every SFU upload passes the gate, whoever calls it, and an existing producer stops sending.
{
    const { rtc, uploads, makeClient } = load();
    const client = makeClient();
    rtc.sfuClient = client;
    rtc._jakhGuardSfuClient(client);
    rtc._jakhGuardSfuClient(client); // guarded once
    await client.updateUpload('audio', rtc.audioTrack);
    assert.deepEqual(uploads.pop(), ['audio', rtc.audioTrack], 'No recording: sent as usual');
    client.recordingState = { audio: true, video: true, transcription: false };
    await client.updateUpload('audio', rtc.audioTrack);
    assert.deepEqual(uploads.pop(), ['audio', null], 'Recording and no answer: nothing sent');
    assert.deepEqual(plain(client.replaced), [{ track: null }]);
    rtc.jakhDecision = 'declined';
    await client.updateUpload('camera', rtc.cameraTrack);
    assert.deepEqual(uploads.pop(), ['camera', null]);
    rtc.jakhDecision = 'agreed';
    await client.updateUpload('camera', rtc.cameraTrack);
    assert.deepEqual(uploads.pop(), ['camera', rtc.cameraTrack]);
    await client.updateUpload('screen', null);
    assert.deepEqual(uploads.pop(), ['screen', null], 'Removing a track always passes');
}

// 3. CONNECTED: decided before the native handler uploads, from the state the SFU sent at authentication.
{
    const { rtc, calls, uploads, makeClient } = load();
    rtc.sfuClient = makeClient();
    rtc.sfuClient.recordingState = { audio: true, video: true, transcription: false };
    await rtc._handleSfuClientStateChange({ detail: { state: 'connected' } });
    const native = calls.find(([name]) => name === 'native state');
    assert.equal(native[1], 'connected');
    assert.equal(native[2], true, 'Blocked before the native handler ran');
    assert.deepEqual(uploads, [['audio', null], ['camera', null]], 'Late joiner sends nothing to a recording');
    assert.ok(calls.some(([name, muted]) => name === 'native setMute' && muted === true), 'Microphone muted');
}

// 4. The pre-join check in joinCall, which every entry point reaches.
{
    const { rtc, calls, rpcLog } = load({ '/jakh/meeting/recording/state': state({ recording_hint: true }) });
    await rtc.joinCall({ id: 7 }, { audio: true, camera: true });
    assert.equal(rpcLog[0][0], '/jakh/meeting/recording/state');
    assert.deepEqual(plain(calls.find(([name]) => name === 'native join')[2]), { audio: false, camera: false });
    const agreed = load({ '/jakh/meeting/recording/state': state({ recording_hint: true, decision: 'agreed' }) });
    await agreed.rtc.joinCall({ id: 7 }, { audio: true, camera: true });
    assert.deepEqual(plain(agreed.calls.find(([name]) => name === 'native join')[2]), { audio: true, camera: true });
    const offline = load({ '/jakh/meeting/recording/state': new Error('offline') });
    await offline.rtc.joinCall({ id: 7 }, { audio: true });
    assert.ok(offline.calls.some(([name]) => name === 'native join'), 'Joining still works; the gate stays closed');
    assert.equal(offline.rtc.jakhDecision, undefined);
}

// 5. While blocked: unmute, camera, screen and push-to-talk re-open the dialog instead.
{
    const { rtc, calls, dialogs } = load();
    rtc.jakhNotice = notice;
    rtc.jakhBlocked = true;
    await rtc.unmute();
    assert.ok(!calls.some(([name]) => name === 'native unmute'));
    assert.equal(dialogs.length, 1, 'Consent dialog opened');
    await rtc.unmute();
    assert.equal(dialogs.length, 1, 'Opened once at a time');
    await rtc.setMute(false);
    assert.deepEqual(calls.filter(([name]) => name === 'native setMute').pop(), ['native setMute', true]);
    await rtc.toggleVideo('camera', true);
    await rtc.toggleVideo('screen', { force: true });
    assert.ok(!calls.some(([name]) => name === 'native toggleVideo'));
    await rtc.toggleVideo('camera', false);
    assert.ok(calls.some(([name, type, value]) => name === 'native toggleVideo' && type === 'camera' && value === false));
    rtc.onPushToTalk();
    assert.ok(!calls.some(([name]) => name === 'native ptt'));
    rtc.isRemote = true;
    await rtc.unmute();
    assert.ok(calls.some(([name]) => name === 'native unmute'), 'Another tab forwards to the hosting tab, which decides');
}

// 6. Answers: agreeing records consent and gives the person their microphone back; leaving declines first.
{
    const answers = { '/jakh/meeting/recording/consent': params => ({ decision: params.decision }) };
    const { rtc, calls, dialogs, rpcLog } = load(answers);
    rtc.jakhNotice = notice;
    rtc.recordingState = { audio: true, video: true, transcription: false };
    rtc._jakhBlock();
    assert.equal(rtc.jakhBlocked, true);
    rtc.jakhOpenConsent();
    await dialogs[0].props.agree();
    assert.deepEqual(plain(rpcLog.pop()), ['/jakh/meeting/recording/consent', { channel_id: 7, decision: 'agreed', notice_version_id: 3 }]);
    assert.equal(rtc.jakhDecision, 'agreed');
    assert.equal(rtc.jakhBlocked, false);
    assert.deepEqual(calls.filter(([name]) => name === 'native setMute').pop(), ['native setMute', false]);
    const second = load(answers);
    second.rtc.jakhNotice = notice;
    second.rtc._jakhBlock();
    second.rtc.jakhOpenConsent();
    await second.dialogs[0].props.leave();
    assert.equal(second.rpcLog.pop()[1].decision, 'declined');
    assert.ok(second.calls.some(([name]) => name === 'native leave'));
    const failing = load({ '/jakh/meeting/recording/consent': new Error('offline') });
    failing.rtc.jakhNotice = notice;
    failing.rtc._jakhBlock();
    failing.rtc.jakhOpenConsent();
    await failing.dialogs[0].props.agree();
    assert.equal(failing.rtc.jakhBlocked, true, 'An unsaved answer keeps the block');
}

// 7. An announcement stops this browser before the SFU records; not for the starter or other calls.
{
    const { rtc, dialogs } = load();
    rtc.jakhNotice = notice;
    rtc._jakhOnAnnounced({ channel_id: 8 });
    assert.equal(rtc.jakhBlocked, false, 'Another call');
    rtc.jakhStarting = true;
    rtc._jakhOnAnnounced({ channel_id: 7 });
    assert.equal(rtc.jakhBlocked, false, 'The starter');
    rtc.jakhStarting = false;
    rtc.jakhDecision = 'agreed';
    rtc._jakhOnAnnounced({ channel_id: 7, by: 'Organiser' });
    assert.equal(rtc.jakhBlocked, false, 'Already agreed in this call');
    rtc.jakhDecision = undefined;
    const pending = load();
    pending.rtc.jakhNotice = notice;
    pending.rtc.recordingState = { audio: true, video: true, transcription: false };
    pending.context.browser.setTimeout = () => 2;
    pending.rtc._jakhOnAnnounced({ channel_id: 7, by: 'Organiser' });
    assert.equal(pending.rtc.jakhBlocked, true);
    assert.equal(pending.rtc.jakhAnnounced, true);
    assert.equal(pending.dialogs.length, 1);
    assert.equal(pending.rtc.jakhRecordingLabel(), 'Recording in progress, started by Organiser');
    assert.equal(dialogs.length, 0);
}

// 8. Starting: the native button shows the notice, announces, then records video without transcription.
{
    const answers = {
        '/jakh/meeting/recording/state': state(),
        '/jakh/meeting/recording/announce': params => (params.action === 'start' ? { ok: true, decision: 'agreed' } : { ok: true }),
    };
    const { rtc, calls, dialogs, rpcLog, context } = load(answers);
    const RecordingDialog = vm.runInContext('RecordingDialog', context);
    const button = new RecordingDialog();
    let requested;
    button.state = () => ({ video: true, transcription: true });
    button.close = () => calls.push(['closed']);
    button.store = { rtc: { jakhRequestRecording: options => { requested = options; } } };
    button.onClickStartRecording();
    assert.deepEqual(plain(requested), { audio: true, transcription: false, video: true });
    assert.ok(!calls.some(([name]) => name === 'native start recording'));
    await rtc.jakhRequestRecording(requested);
    assert.equal(dialogs.length, 1, 'Start dialog with the notice');
    await dialogs[0].props.confirm();
    assert.deepEqual(plain(rpcLog.find(([route]) => route === '/jakh/meeting/recording/announce')[1]), { channel_id: 7, action: 'start' });
    assert.deepEqual(plain(calls.find(([name]) => name === 'native setRecording')[1]), { audio: true, transcription: false, video: true });
    assert.equal(rtc.jakhDecision, 'agreed');
    assert.equal(rpcLog.filter(([route, params]) => route.endsWith('/announce') && params.action === 'start_failed').length, 1,
                 'A start that never shows up is logged');
    const refused = load({ ...answers, '/jakh/meeting/recording/announce': { ok: false, reason: 'no_group' } });
    await refused.rtc._jakhStartRecording({ id: 7 }, requested);
    assert.ok(!refused.calls.some(([name]) => name === 'native setRecording'), 'Refused by the server: no recording');
    const disabled = load({ '/jakh/meeting/recording/state': state({ enabled: false }) });
    await disabled.rtc.jakhRequestRecording(requested);
    assert.equal(disabled.dialogs.length, 0);
}

// 9. Templates, assets and the recording effect.
{
    const templates = read('static/src/recording.xml');
    for (const label of ['I agree to be recorded', 'Stay without microphone and camera', 'Leave the meeting']) {
        assert.ok(templates.includes(label), label);
    }
    assert.match(templates, /t-inherit="discuss\.CallRecordingIndicator" t-inherit-mode="extension"/);
    assert.match(templates, /header="false"/, 'No close button on the consent dialog');
    const manifest = read('__manifest__.py');
    for (const bundle of ['web.assets_backend', 'mail.assets_public']) {
        assert.ok(manifest.includes(`'${bundle}': [\n            'jakh_meeting/static/src/**/*',`), bundle);
    }
    const { rtc, calls, rpcLog } = load({ '/jakh/meeting/recording/state': state(), '/jakh/meeting/recording/observed': { logged: true } });
    rtc.start();
    assert.ok(calls.some(([name, event]) => name === 'subscribe' && event === 'jakh_meeting/recording_announced'));
    rtc.recordingState = { audio: true, video: true, transcription: false };
    await rtc.effects[0].fn.call(rtc, true);
    assert.deepEqual(plain(rpcLog[0]), ['/jakh/meeting/recording/observed', { channel_id: 7, state: true, stop_code: null }]);
    assert.equal(rtc.jakhBlocked, true);
    rtc.recordingState = { audio: false, video: false, transcription: false };
    await rtc.effects[0].fn.call(rtc, false);
    assert.equal(rtc.jakhBlocked, false, 'Unblocked when recording stops');
}

// 10. A second Join while the pre-join check waits is ignored, as natively (hasPendingRequest).
{
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    const { rtc, calls } = load({ '/jakh/meeting/recording/state': async () => { await gate; return state(); } });
    const first = rtc.joinCall({ id: 7 }, { audio: true });
    assert.equal(rtc.hasPendingRequest, true, 'The native double-join guard holds during the pre-join check');
    await rtc.joinCall({ id: 7 }, { audio: true });
    release();
    await first;
    assert.equal(calls.filter(([name]) => name === 'native join').length, 1, 'One join for a double click');
    assert.equal(rtc.hasPendingRequest, false);
    const offline = load({ '/jakh/meeting/recording/state': new Error('offline') });
    await offline.rtc.joinCall({ id: 7 }, { audio: true });
    assert.equal(offline.rtc.hasPendingRequest, false, 'Released when the check fails too');
}

// 11. Leaving during a recording is not reported as a stop and changes nothing else.
{
    const { rtc, rpcLog } = load({ '/jakh/meeting/recording/observed': { logged: true } });
    rtc.start();
    rtc.recordingState = { audio: true, video: true, transcription: false };
    rtc.jakhDecision = 'agreed';
    rtc.clear();
    assert.ok(!rpcLog.some(([route]) => route.endsWith('/observed')), 'No observed stop when leaving');
    assert.equal(rtc.jakhClearing, false);
}

// 12. The answer names the notice its dialog showed; a newer notice replaces an open dialog.
{
    const newer = { ...notice, version_id: 4, version: 3, text_en: 'Notice, revised' };
    const answers = {
        '/jakh/meeting/recording/state': state({ notice: newer }),
        '/jakh/meeting/recording/consent': params => ({ decision: params.decision }),
    };
    const stale = load(answers);
    stale.rtc.jakhNotice = notice;
    stale.rtc._jakhBlock();
    stale.rtc.jakhOpenConsent();
    stale.rtc.jakhNotice = newer;
    await stale.dialogs[0].props.agree();
    assert.equal(stale.rpcLog.at(-1)[1].notice_version_id, 3, 'The version shown, not the one cached later');
    const { rtc, dialogs, rpcLog } = load(answers);
    rtc.dialog = {
        add: (component, props, options) => {
            const entry = { props, closed: false };
            dialogs.push(entry);
            return () => { entry.closed = true; options?.onClose?.(); };
        },
    };
    rtc.jakhNotice = notice;
    rtc._jakhBlock();
    rtc.jakhOpenConsent();
    await rtc._jakhRefreshState(7);
    assert.equal(dialogs[0].closed, true, 'The outdated notice is closed');
    assert.equal(dialogs.length, 2);
    assert.equal(dialogs[1].props.notice.version_id, 4, 'and the current one shown');
    assert.equal(rtc.jakhConsentOpen, true);
    await dialogs[1].props.agree();
    assert.equal(rpcLog.at(-1)[1].notice_version_id, 4);
}

// 13. A /state answer computed before the person agreed does not undo the agreement.
{
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    const { rtc, dialogs } = load({
        '/jakh/meeting/recording/state': async () => { await gate; return state({ decision: false }); },
        '/jakh/meeting/recording/consent': params => ({ decision: params.decision }),
    });
    rtc.jakhNotice = notice;
    rtc._jakhBlock();
    rtc.jakhOpenConsent();
    const pending = rtc._jakhRefreshState(7);
    await dialogs[0].props.agree();
    release();
    await pending;
    assert.equal(rtc.jakhDecision, 'agreed');
    assert.equal(rtc.jakhBlocked, false);
}

// 14. A tab that shows a call hosted in another tab points the person to that tab.
{
    const { rtc, calls } = load();
    rtc.localSession = undefined;
    rtc.localChannel = undefined;
    rtc.isRemote = true;
    rtc._remotelyHostedChannelId = 7;
    const told = () => calls.filter(([name, text]) => name === 'notify' && text.includes('browser tab that hosts the call')).length;
    rtc._jakhOnAnnounced({ channel_id: 8, by: 'Organiser' });
    assert.equal(told(), 0, 'Another call');
    rtc._jakhOnAnnounced({ channel_id: 7, by: 'Organiser' });
    assert.equal(told(), 1);
    await rtc.unmute();
    assert.equal(told(), 2, 'Unmuting here says where to answer');
    assert.ok(calls.some(([name]) => name === 'native unmute'), 'and still forwards to the hosting tab');
}

console.log('meeting recording frontend checks passed');
