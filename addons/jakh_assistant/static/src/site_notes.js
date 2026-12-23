/** @odoo-module **/

import { Component, onWillStart, onWillUnmount, proxy, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

/** Site notes (JA-48, JA-93, JA-51): the foreman's screen, made for a phone.
 *
 * Hold the button to record a voice note, or type one, and add photos. Each note is kept on the phone
 * (IndexedDB) until JAKH has all of it: without signal it waits, and when signal returns it uploads in
 * pieces from where JAKH stopped, so a cut-off upload resumes and nothing is saved twice. The drafted
 * diary entry comes back for the foreman to answer its questions, edit and confirm. */

export const CHUNK_BYTES = 256 * 1024;
const DB_NAME = "jakh-site-notes";
const STORE = "queue";

function openDb() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open(DB_NAME, 1);
        request.onupgradeneeded = () => request.result.createObjectStore(STORE, { keyPath: "uid" });
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
}

async function queueAll() {
    const db = await openDb();
    return new Promise((resolve, reject) => {
        const request = db.transaction(STORE).objectStore(STORE).getAll();
        request.onsuccess = () => resolve(request.result || []);
        request.onerror = () => reject(request.error);
    });
}

async function queuePut(item) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readwrite");
        tx.objectStore(STORE).put(item);
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
    });
}

async function queueDelete(uid) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readwrite");
        tx.objectStore(STORE).delete(uid);
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
    });
}

export function toBase64(buffer) {
    let binary = "";
    const bytes = new Uint8Array(buffer);
    for (let i = 0; i < bytes.length; i += 0x8000) {
        binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    return btoa(binary);
}

function newUid() {
    return (crypto.randomUUID && crypto.randomUUID()) || `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export class JakhSiteNotes extends Component {
    static template = "jakh_assistant.SiteNotes";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.isRtl = (user.context.lang || "").startsWith("ar");
        this.state = proxy({
            projects: [], projectId: "", notes: [], waiting: 0, recording: false, text: "", photos: [],
            open: null, answers: {}, workText: "", delays: "", typed: "", error: "", busy: false,
        });
        this.recorder = null;
        this.chunks = [];
        this.timer = null;
        this.onOnline = () => this.flush();
        onWillStart(async () => {
            this.state.projects = await this.orm.call("jakh.assistant.voice.note", "site_projects", []);
            await this.refresh();
            this.flush();
        });
        browser.addEventListener("online", this.onOnline);
        this.timer = browser.setInterval(() => this.flush(), 30000);
        onWillUnmount(() => {
            browser.removeEventListener("online", this.onOnline);
            browser.clearInterval(this.timer);
        });
    }

    get dir() {
        return this.isRtl ? "rtl" : "ltr";
    }

    get language() {
        return this.isRtl ? "ar" : "en";
    }

    async refresh() {
        try {
            this.state.notes = await this.orm.silent.call("jakh.assistant.voice.note", "my_notes", []);
        } catch {
            // Offline: the queue below still shows what waits on the phone.
        }
        this.state.waiting = (await queueAll()).length;
    }

    async startRecording() {
        if (!this.state.projectId) {
            this.state.error = _t("Choose the project first.");
            return;
        }
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            this.chunks = [];
            this.recorder = new MediaRecorder(stream);
            this.recorder.ondataavailable = (ev) => ev.data.size && this.chunks.push(ev.data);
            this.recorder.onstop = () => {
                stream.getTracks().forEach((track) => track.stop());
                this.saveVoice(new Blob(this.chunks, { type: this.recorder.mimeType || "audio/webm" }));
            };
            this.recorder.start();
            this.state.recording = true;
            this.state.error = "";
        } catch {
            this.state.error = _t("The microphone could not be opened. Type the note instead.");
        }
    }

    stopRecording() {
        if (this.recorder && this.state.recording) {
            this.state.recording = false;
            this.recorder.stop();
        }
    }

    async onPhotos(ev) {
        for (const file of ev.target.files || []) {
            this.state.photos.push({ uid: newUid(), name: file.name, type: file.type, data: await file.arrayBuffer() });
        }
        ev.target.value = "";
    }

    async saveVoice(blob) {
        await queuePut({ uid: newUid(), kind: "voice", projectId: Number(this.state.projectId), language: this.language,
                         mimetype: blob.type, audio: await blob.arrayBuffer(), photos: this.state.photos.slice() });
        this.state.photos = [];
        await this.refresh();
        this.flush();
    }

    async saveText() {
        const text = this.state.text.trim();
        if (!text || !this.state.projectId) {
            this.state.error = !text ? _t("The note is empty.") : _t("Choose the project first.");
            return;
        }
        await queuePut({ uid: newUid(), kind: "text", projectId: Number(this.state.projectId), language: this.language,
                         text, photos: this.state.photos.slice() });
        this.state.text = "";
        this.state.photos = [];
        await this.refresh();
        this.flush();
    }

    /** Upload what waits on the phone; resumes from what JAKH already has. */
    async flush() {
        if (this.flushing || !navigator.onLine) {
            return;
        }
        this.flushing = true;
        try {
            for (const item of await queueAll()) {
                const size = item.audio ? item.audio.byteLength : 0;
                let note = await this.orm.silent.call("jakh.assistant.voice.note", "start_note", [item.projectId, item.uid], {
                    kind: item.kind, size, mimetype: item.mimetype || "audio/webm", language: item.language,
                    text: item.text || "",
                });
                while (item.kind === "voice" && note.state === "uploading" && note.received < size) {
                    const piece = item.audio.slice(note.received, note.received + CHUNK_BYTES);
                    note = await this.orm.silent.call("jakh.assistant.voice.note", "upload_chunk",
                        [[note.id], note.received, toBase64(piece)]);
                }
                for (const photo of item.photos || []) {
                    await this.orm.silent.call("jakh.assistant.voice.note", "add_photo",
                        [[note.id], photo.uid, photo.name, toBase64(photo.data), photo.type]);
                }
                await queueDelete(item.uid);
            }
        } catch {
            // No signal or a cut-off upload: the note stays on the phone and resumes later.
        } finally {
            this.flushing = false;
            await this.refresh();
        }
    }

    async openNote(note) {
        this.state.open = await this.orm.call("jakh.assistant.voice.note", "screen", [[note.id]]);
        this.state.answers = {};
        this.state.workText = this.state.open.draft?.work_text || this.state.open.work_text || "";
        this.state.delays = this.state.open.draft?.delays || "";
        this.state.typed = "";
    }

    async call(method, args) {
        this.state.busy = true;
        this.state.error = "";
        try {
            this.state.open = await this.orm.call("jakh.assistant.voice.note", method, [[this.state.open.id], ...args]);
            await this.refresh();
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || _t("That could not be done.");
        } finally {
            this.state.busy = false;
        }
    }

    closeNote() {
        this.state.open = null;
    }

    setAnswer(index, ev) {
        this.state.answers[index] = ev.target.value;
    }

    typeInstead() {
        return this.call("type_instead", [this.state.typed]);
    }

    async confirm() {
        await this.call("answer", [this.state.answers, { work_text: this.state.workText, delays: this.state.delays }]);
        if (!this.state.error) {
            await this.call("confirm", []);
        }
    }
}

registry.category("actions").add("jakh_assistant.site_notes", JakhSiteNotes);
