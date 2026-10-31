/** @odoo-module **/

import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";
import { RecordingDialog } from "@mail/discuss/call/common/recording_dialog";
import { Rtc } from "@mail/discuss/call/common/rtc_service";
import { JakhRecordingConsentDialog } from "@jakh_meeting/consent_dialog";
import { JakhRecordingStartDialog } from "@jakh_meeting/start_dialog";

/** A recording announced in the meeting that has not started is cleared after this delay. */
export const ANNOUNCEMENT_TIMEOUT = 20000;
/** Between the announcement and the start, so every browser stops sending first. */
export const START_DELAY = 1500;

/**
 * Whether this browser may send its microphone, camera and screen to the SFU.
 * While a recording runs or is announced, only after this person agreed: an
 * unknown answer is a refusal (critique B13).
 */
export function jakhMayUpload({ recording, announced, decision }) {
    if (!recording && !announced) {
        return true;
    }
    return decision === "agreed";
}

function isActive(recordingState) {
    return Boolean(
        recordingState &&
            (recordingState.audio || recordingState.video || recordingState.transcription)
    );
}

/**
 * Consent in the browser that hosts the call. The tab hosting the connection
 * sends media, so it decides; other tabs of the same browser forward their
 * actions to it and point the person to it. A modified browser exposes only its
 * own user: the server keeps the policy, the SFU-signed starter and the
 * announcement record.
 */
patch(Rtc.prototype, {
    setup() {
        super.setup(...arguments);
        this.jakhDecision = undefined;
        this.jakhCallHistoryId = undefined;
        this.jakhNotice = undefined;
        this.jakhRetentionDays = undefined;
        this.jakhStartedBy = undefined;
        this.jakhMayConsent = true;
        this.jakhAnnounced = false;
        this.jakhBlocked = false;
        this.jakhStarting = false;
        this.jakhConsentOpen = false;
        this.jakhLastStopCode = undefined;
        this.jakhRestore = undefined;
        this.jakhAnnouncementTimeout = undefined;
        /** Answers from /state older than the latest request or answer are ignored. */
        this.jakhStateSequence = 0;
        this.jakhClearing = false;
        this.jakhConsentDialog = undefined;
        this.jakhConsentClose = undefined;
        this.jakhConsentNoticeId = undefined;
        this.jakhRemoteAnnounced = false;
    },

    start() {
        super.start(...arguments);
        this.onChange(
            () => [this.isRecording()],
            function onChangeJakhRecording(isRecording) {
                this._jakhOnRecordingChange(isRecording);
            },
            { immediate: true, initialRun: false }
        );
        this.store.env.services.bus_service?.subscribe(
            "jakh_meeting/recording_announced",
            (payload) => this._jakhOnAnnounced(payload)
        );
    },

    jakhMayUpload() {
        const recording = isActive(this.sfuClient?.recordingState) || this.isRecording();
        return jakhMayUpload({
            recording,
            announced: this.jakhAnnounced,
            decision: this.jakhDecision,
        });
    },

    jakhRecordingLabel() {
        return this.jakhStartedBy
            ? _t("Recording in progress, started by %(name)s", { name: this.jakhStartedBy })
            : _t("Recording in progress");
    },

    // ------------------------------------------------------------------
    // Upload gate

    async _loadSfu() {
        await super._loadSfu(...arguments);
        this._jakhGuardSfuClient(this.sfuClient);
    },

    /** Every upload to the SFU goes through the consent gate, whoever calls it. */
    _jakhGuardSfuClient(client) {
        if (!client || client.jakhGuarded) {
            return;
        }
        const original = client.updateUpload.bind(client);
        client.updateUpload = async (type, track) => {
            if (track && !this.jakhMayUpload()) {
                try {
                    // Stop what an existing producer already sends.
                    await client._producers?.[type]?.replaceTrack?.({ track: null });
                } catch {
                    // the producer may be closing; the inactive state below still applies
                }
                return original(type, null);
            }
            return original(type, track);
        };
        client.jakhGuarded = true;
    },

    async _handleSfuClientStateChange(event) {
        const state = event?.detail?.state;
        if (this.sfuClient && this.SFU_CLIENT_STATE && state === this.SFU_CLIENT_STATE.CONNECTED) {
            this._jakhGuardSfuClient(this.sfuClient);
            // The SFU sent its recording state when it authenticated this browser.
            // Decide before the original handler uploads the tracks.
            if (!this.jakhMayUpload()) {
                this._jakhBlock();
            }
        }
        return super._handleSfuClientStateChange(...arguments);
    },

    async _handleNetworkUpdates(event) {
        if (event?.detail?.name === "channel_info_change") {
            this.jakhLastStopCode = event.detail.payload?.stopCode;
        }
        return super._handleNetworkUpdates(...arguments);
    },

    // ------------------------------------------------------------------
    // Joining: every entry point reaches joinCall

    async joinCall(channel, options = {}) {
        // Keep the native guard against a second join (toggleCall and the Join buttons
        // check hasPendingRequest) while the pre-join check waits for the server.
        if (this.hasPendingRequest) {
            return;
        }
        this.hasPendingRequest = true;
        this._jakhReset();
        const joinOptions = { ...options };
        let state;
        try {
            state = await this._jakhRefreshState(channel.id);
        } catch {
            state = undefined;
        } finally {
            this.hasPendingRequest = false;
        }
        if (state?.recording_hint && this.jakhDecision !== "agreed") {
            joinOptions.audio = false;
            joinOptions.camera = false;
        }
        return super.joinCall(channel, joinOptions);
    },

    clear() {
        // Leaving resets the native recording state before the session: that is not a
        // recording that stopped, so it is neither reported nor acted on.
        this.jakhClearing = true;
        try {
            super.clear(...arguments);
        } finally {
            this.jakhClearing = false;
        }
        // joinCall clears the previous session after its pre-join check: keep the
        // answer it fetched, drop only what belongs to the connection.
        browser.clearTimeout(this.jakhAnnouncementTimeout);
        this.jakhAnnounced = false;
        this.jakhBlocked = false;
        this.jakhRestore = undefined;
        this.jakhRemoteAnnounced = false;
    },

    _jakhReset() {
        browser.clearTimeout(this.jakhAnnouncementTimeout);
        this.jakhDecision = undefined;
        this.jakhCallHistoryId = undefined;
        this.jakhAnnounced = false;
        this.jakhBlocked = false;
        this.jakhRestore = undefined;
        this.jakhStartedBy = undefined;
        this.jakhRemoteAnnounced = false;
    },

    async _jakhRefreshState(channelId) {
        const sequence = ++this.jakhStateSequence;
        const state = await rpc(
            "/jakh/meeting/recording/state",
            { channel_id: channelId },
            { silent: true }
        );
        // A later request, an answer given meanwhile or another call supersedes this one.
        if (state && sequence === this.jakhStateSequence) {
            const shownNotice = this.jakhConsentOpen ? this.jakhConsentNoticeId : undefined;
            this.jakhCallHistoryId = state.call_history_id || undefined;
            this.jakhDecision = state.decision || undefined;
            this.jakhNotice = state.notice || undefined;
            this.jakhRetentionDays = state.retention_days;
            this.jakhStartedBy = state.announced_by || undefined;
            this.jakhMayConsent = state.may_consent !== false;
            if (shownNotice !== undefined && shownNotice !== this.jakhNotice?.version_id) {
                // The notice changed while its dialog was open: show the new text.
                this._jakhCloseConsent();
                if (this.jakhBlocked) {
                    this.jakhOpenConsent();
                }
            }
        }
        return state;
    },

    // ------------------------------------------------------------------
    // Recording state

    async _jakhOnRecordingChange(isRecording) {
        if (this.jakhClearing || !this.localSession || !this.localChannel) {
            return;
        }
        const channelId = this.localChannel.id;
        rpc(
            "/jakh/meeting/recording/observed",
            { channel_id: channelId, state: isRecording, stop_code: this.jakhLastStopCode || null },
            { silent: true }
        ).catch(() => {});
        if (!isRecording) {
            this.jakhAnnounced = false;
            this._jakhUnblock();
            return;
        }
        browser.clearTimeout(this.jakhAnnouncementTimeout);
        this.jakhAnnounced = false;
        if (!this.jakhMayUpload()) {
            this._jakhBlock();
        }
        try {
            await this._jakhRefreshState(channelId);
        } catch {
            // unknown answer: stays blocked
        }
        if (this.jakhMayUpload()) {
            // Blocked only while the answer was unknown: give back the person's own state.
            this._jakhUnblock({ restore: true });
        } else {
            this._jakhBlock();
            this.jakhOpenConsent();
        }
    },

    _jakhOnAnnounced(payload) {
        if (
            payload &&
            !this.localSession &&
            this.isRemote &&
            payload.channel_id === this._remotelyHostedChannelId
        ) {
            // This tab only shows a call hosted in another tab, which asks for consent.
            this.jakhRemoteAnnounced = true;
            this._jakhNotifyRemote();
            return;
        }
        if (
            !payload ||
            !this.localSession ||
            payload.channel_id !== this.localChannel?.id ||
            this.jakhStarting
        ) {
            return;
        }
        this.jakhStartedBy = payload.by || this.jakhStartedBy;
        if (this.jakhDecision === "agreed") {
            return;
        }
        this.jakhAnnounced = true;
        this._jakhBlock();
        this.jakhOpenConsent();
        browser.clearTimeout(this.jakhAnnouncementTimeout);
        this.jakhAnnouncementTimeout = browser.setTimeout(() => {
            this.jakhAnnounced = false;
            if (!this.isRecording()) {
                this._jakhUnblock();
            }
        }, ANNOUNCEMENT_TIMEOUT);
    },

    /** Microphone off, camera and screen share off, nothing sent to the SFU. */
    _jakhBlock() {
        if (this.jakhBlocked) {
            this.updateUpload();
            return;
        }
        this.jakhBlocked = true;
        this.jakhRestore = {
            unmute: Boolean(this.localSession && !this.localSession.is_muted),
            camera: Boolean(this.isSendingCamera),
        };
        if (this.localSession && !this.localSession.is_muted) {
            this.setMute(true);
        }
        if (this.isSendingCamera) {
            this.toggleVideo("camera", false);
        }
        if (this.isSendingScreen) {
            this.toggleVideo("screen", false);
        }
        this.updateUpload();
    },

    _jakhUnblock({ restore = false } = {}) {
        if (!this.jakhBlocked) {
            return;
        }
        const previous = this.jakhRestore;
        this.jakhBlocked = false;
        this.jakhRestore = undefined;
        this.updateUpload();
        if (restore && previous?.unmute && this.localSession) {
            this.setMute(false);
        }
        if (restore && previous?.camera && this.localSession) {
            this.toggleVideo("camera", true);
        }
    },

    // ------------------------------------------------------------------
    // Consent dialog

    _jakhNotifyRemote() {
        this.notification?.add(
            _t(
                "This meeting is being recorded. Answer the consent request in the browser tab that hosts the call."
            ),
            { type: "warning" }
        );
    },

    _jakhCloseConsent() {
        const close = this.jakhConsentClose;
        this.jakhConsentOpen = false;
        this.jakhConsentDialog = undefined;
        this.jakhConsentClose = undefined;
        this.jakhConsentNoticeId = undefined;
        close?.();
    },

    jakhOpenConsent() {
        if (this.jakhConsentOpen || !this.localChannel || !this.dialog) {
            return;
        }
        // The answer names the notice this dialog shows, even if a newer one arrives meanwhile.
        const notice = this.jakhNotice;
        if (!notice || !this.jakhMayConsent) {
            this.notification?.add(
                _t("This meeting is being recorded. Your microphone and camera stay off."),
                { type: "warning" }
            );
            return;
        }
        const channel = this.localChannel;
        const answer = async (decision) => {
            try {
                const result = await rpc("/jakh/meeting/recording/consent", {
                    channel_id: channel.id,
                    decision,
                    notice_version_id: notice.version_id,
                });
                // A /state answer still on its way was computed before this answer.
                this.jakhStateSequence++;
                this.jakhDecision = result?.decision;
            } catch {
                this.notification?.add(_t("Your answer could not be saved. Please try again."), {
                    type: "danger",
                });
                // The notice may have changed: the next dialog shows the current one.
                this._jakhRefreshState(channel.id).catch(() => {});
                return false;
            }
            return true;
        };
        const dialog = {};
        this.jakhConsentOpen = true;
        this.jakhConsentDialog = dialog;
        this.jakhConsentNoticeId = notice.version_id;
        this.jakhConsentClose = this.dialog.add(
            JakhRecordingConsentDialog,
            {
                notice,
                startedBy: this.jakhStartedBy || "",
                retentionDays: this.jakhRetentionDays || 0,
                agree: async () => {
                    if (await answer("agreed")) {
                        this._jakhUnblock({ restore: true });
                    }
                },
                stay: async () => {
                    await answer("declined");
                },
                leave: async () => {
                    await answer("declined");
                    await this.leaveCall(channel);
                },
            },
            {
                onClose: () => {
                    if (this.jakhConsentDialog === dialog) {
                        this.jakhConsentOpen = false;
                        this.jakhConsentDialog = undefined;
                        this.jakhConsentClose = undefined;
                        this.jakhConsentNoticeId = undefined;
                    }
                },
            }
        );
    },

    // ------------------------------------------------------------------
    // Guards while blocked: re-open the dialog instead

    async unmute() {
        if (this.isRemote && this.jakhRemoteAnnounced) {
            // Forwarded to the hosting tab, which may ask for consent there.
            this._jakhNotifyRemote();
        }
        if (this.jakhBlocked && !this.isRemote) {
            this.jakhOpenConsent();
            return;
        }
        return super.unmute(...arguments);
    },

    async setMute(isMuted) {
        if (!isMuted && this.jakhBlocked) {
            return super.setMute(true);
        }
        return super.setMute(...arguments);
    },

    async toggleVideo(type, options) {
        const force = typeof options === "boolean" ? options : options?.force;
        const sending = type === "camera" ? this.isSendingCamera : this.isSendingScreen;
        const turningOn = force ?? !sending;
        if (this.jakhBlocked && turningOn && !this.isRemote) {
            this.jakhOpenConsent();
            return;
        }
        return super.toggleVideo(...arguments);
    },

    onPushToTalk() {
        if (this.jakhBlocked) {
            return;
        }
        return super.onPushToTalk(...arguments);
    },

    // ------------------------------------------------------------------
    // Starting a recording

    async jakhRequestRecording(options) {
        const channel = this.channel;
        if (!channel) {
            return;
        }
        let state;
        try {
            state = await this._jakhRefreshState(channel.id);
        } catch {
            state = undefined;
        }
        if (!state?.enabled || !state?.notice) {
            this.notification.add(_t("Meeting recording is not available on this system."), {
                type: "warning",
            });
            return;
        }
        this.dialog.add(JakhRecordingStartDialog, {
            notice: state.notice,
            retentionDays: state.retention_days,
            confirm: () => this._jakhStartRecording(channel, options),
        });
    },

    async _jakhStartRecording(channel, options) {
        this.jakhStarting = true;
        let result;
        try {
            result = await rpc("/jakh/meeting/recording/announce", {
                channel_id: channel.id,
                action: "start",
            });
        } catch {
            result = undefined;
        } finally {
            this.jakhStarting = false;
        }
        if (!result?.ok) {
            this.notification.add(_t("You cannot record this meeting."), { type: "warning" });
            return;
        }
        this.jakhDecision = "agreed";
        await new Promise((resolve) => browser.setTimeout(resolve, START_DELAY));
        await this.setRecording({ ...options, transcription: false });
        browser.setTimeout(() => {
            if (!this.isRecording()) {
                rpc(
                    "/jakh/meeting/recording/announce",
                    { channel_id: channel.id, action: "start_failed" },
                    { silent: true }
                ).catch(() => {});
            }
        }, ANNOUNCEMENT_TIMEOUT);
    },
});

/** The native Start button first shows the notice and announces the recording. */
patch(RecordingDialog.prototype, {
    onClickStartRecording() {
        const video = Boolean(this.state().video);
        this.close();
        this.store.rtc.jakhRequestRecording({ audio: video, transcription: false, video });
    },
});
