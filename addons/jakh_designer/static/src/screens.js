import { Component, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { ConfirmationDialog } from '@web/core/confirmation_dialog/confirmation_dialog';
import { useSetupAction } from '@web/search/action_hook';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';
import { nextStageValue } from '@jakh_designer/layout';

// A custom screen is a new record type with its own list, form and menu (models/screens.py). Its
// form fields are added in Form Designer; here: its name, menu, who can use it, its list columns,
// statuses, numbers and calendar.
export class JakhScreenBuilder extends Component {
    static template = 'jakh_designer.ScreenBuilder';
    props = useProps(standardActionServiceProps);
    state = proxy({ catalog: {screens: [], menus: [], groups: [], max_columns: 8}, selectedId: '', screen: null,
        newLabel: '', dirty: false, busy: false, error: '', message: '', scope: false });

    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        this.dialog = useService('dialog');
        useSetupAction({
            beforeLeave: () => this.confirmLeave(),
            beforeUnload: (event) => { if (this.state.dirty) { event.preventDefault(); event.returnValue = ''; } },
        });
        onWillStart(() => this.load());
    }
    confirmLeave() {
        if (!this.state.dirty) { return true; }
        return new Promise(resolve => {
            this.dialog.add(ConfirmationDialog, {
                title: _t('Unsaved changes'),
                body: _t('This screen has changes that are not saved. Leave without saving them?'),
                confirmLabel: _t('Leave without saving'), cancelLabel: _t('Stay'),
                confirm: () => resolve(true), cancel: () => resolve(false),
            }, {onClose: () => resolve(false)});
        });
    }

    async run(callback) {
        if (this.state.busy) { return; }
        this.state.busy = true; this.state.error = ''; this.state.message = '';
        try { return await callback(); }
        catch (error) { this.state.error = error.data?.message || error.message || _t('The operation could not be completed.'); }
        finally { this.state.busy = false; }
    }
    async load() {
        return this.run(async () => {
            this.state.catalog = await this.orm.call('jakh.designer.screen', 'get_screen_catalog', []);
        });
    }
    accept(screen) {
        const screens = this.state.catalog.screens;
        const index = screens.findIndex(item => item.id === screen.id);
        if (index >= 0) { screens.splice(index, 1, screen); } else { screens.push(screen); }
        this.state.screen = JSON.parse(JSON.stringify(screen));
        this.state.selectedId = String(screen.id); this.state.dirty = false; this.state.scope = false;
    }
    async choose(id) {
        if (!(await this.confirmLeave())) { return; }
        const screen = this.state.catalog.screens.find(item => item.id === Number(id));
        if (screen) { this.accept(screen); } else { this.state.screen = null; this.state.selectedId = ''; this.state.dirty = false; }
    }
    isSelected(screen) { return this.state.selectedId === String(screen.id); }
    get definition() { return this.state.screen?.definition; }
    get arabic() { return Boolean(this.state.catalog.arabic); }
    markDirty() { this.state.dirty = true; this.state.message = ''; }
    setText(key, value) {
        if (value.trim()) { this.definition[key] = value; } else { delete this.definition[key]; }
        this.markDirty();
    }
    group(key) { return this.state.catalog.groups.find(item => item.key === key); }
    canOpen(key) { return this.definition.readers.includes(key); }
    canEdit(key) { return this.definition.editors.includes(key); }
    // Editing implies opening; at least one role can open and one can add records; the auditor only reads.
    toggleReader(key) {
        const {readers, editors} = this.definition;
        if (readers.includes(key)) {
            if (readers.length === 1 || (editors.includes(key) && editors.length === 1)) { return; }
            readers.splice(readers.indexOf(key), 1);
            if (editors.includes(key)) { editors.splice(editors.indexOf(key), 1); }
        } else { readers.push(key); }
        this.markDirty();
    }
    toggleEditor(key) {
        const {readers, editors} = this.definition;
        if (this.group(key)?.read_only) { return; }
        if (editors.includes(key)) {
            if (editors.length === 1) { return; }
            editors.splice(editors.indexOf(key), 1);
        } else {
            editors.push(key);
            if (!readers.includes(key)) { readers.push(key); }
        }
        this.markDirty();
    }
    get fields() { return this.state.screen?.fields || []; }
    get dateFields() { return this.fields.filter(item => ['date', 'datetime'].includes(item.type)); }
    fieldLabel(id) { return this.fields.find(item => item.id === id)?.label || id; }
    toggleColumn(id) {
        const columns = this.definition.columns;
        if (columns.includes(id)) { columns.splice(columns.indexOf(id), 1); }
        else if (columns.length < this.state.catalog.max_columns) { columns.push(id); }
        else { return; }
        this.markDirty();
    }
    moveColumn(index, delta) {
        const columns = this.definition.columns;
        const target = index + delta;
        if (target < 0 || target >= columns.length) { return; }
        columns.splice(target, 0, columns.splice(index, 1)[0]); this.markDirty();
    }
    // Statuses (R44): a status bar on the form, a badge in the list and kanban columns.
    get stages() { return this.definition.stages || []; }
    isPublishedStage(stage) { return (this.state.screen.published_stages || []).includes(stage.value); }
    addStage() {
        if (this.stages.length >= 12) { return; }
        this.definition.stages = [...this.stages, {value: nextStageValue(this.stages), label: _t('New status')}];
        this.markDirty();
    }
    removeStage(stage) {
        if (this.isPublishedStage(stage)) { return; }
        this.definition.stages = this.stages.filter(item => item.value !== stage.value);
        if (!this.definition.stages.length) { delete this.definition.stages; }
        this.markDirty();
    }
    moveStage(stage, delta) {
        const items = this.definition.stages;
        const index = items.findIndex(item => item.value === stage.value);
        const target = index + delta;
        if (index < 0 || target < 0 || target >= items.length) { return; }
        items.splice(target, 0, items.splice(index, 1)[0]); this.markDirty();
    }
    setStageText(stage, key, value) {
        if (value.trim() || key === 'label') { stage[key] = value; } else { delete stage[key]; }
        this.markDirty();
    }
    setNumbering(enabled) {
        if (enabled) { this.definition.numbering = {prefix: this.definition.numbering?.prefix || 'REC-'}; }
        else { delete this.definition.numbering; }
        this.markDirty();
    }
    setPrefix(value) { this.definition.numbering = {prefix: value.toUpperCase()}; this.markDirty(); }
    setCalendar(value) {
        if (value) { this.definition.calendar = value; } else { delete this.definition.calendar; }
        this.markDirty();
    }
    operationLabel(operation) {
        return {publish: _t('Published'), hide: _t('Menu hidden'), show: _t('Menu shown')}[operation] || operation;
    }

    async createScreen() {
        const label = this.state.newLabel.trim();
        if (!label || !(await this.confirmLeave())) { return; }
        return this.run(async () => {
            this.accept(await this.orm.call('jakh.designer.screen', 'create_screen', [label]));
            this.state.newLabel = '';
        });
    }
    async save() {
        return this.run(async () => {
            const screen = this.state.screen;
            this.accept(await this.orm.call('jakh.designer.screen', 'save_screen', [screen.id, screen.version, JSON.parse(JSON.stringify(screen.definition))]));
            this.state.message = _t('Draft saved. Menus and access have not changed.');
        });
    }
    async publish() {
        if (this.state.dirty || !this.state.scope) { return; }
        return this.run(async () => {
            const screen = this.state.screen;
            this.accept(await this.orm.call('jakh.designer.screen', 'publish_screen', [screen.id, screen.version, true]));
            this.state.message = _t('Published. Reload the page to see its menu, then add its fields in Form Designer.');
        });
    }
    async setHidden(hidden) {
        if (this.state.dirty || !this.state.scope) { return; }
        return this.run(async () => {
            const screen = this.state.screen;
            this.accept(await this.orm.call('jakh.designer.screen', 'hide_screen', [screen.id, screen.version, hidden, true]));
            this.state.message = hidden ? _t('Menu hidden. Records and access are kept.') : _t('Menu shown again.');
        });
    }
    designForm() {
        return this.action.doAction('jakh_designer.action_designer', {additionalContext: {jakh_designer_model: this.state.screen.model}});
    }
    // The screen's own action: its context sets the new record's company, so it can be saved (bug 4).
    openRecords() {
        return this.action.doAction(this.state.screen.action_id);
    }
}

registry.category('actions').add('jakh_screen_builder', JakhScreenBuilder);
