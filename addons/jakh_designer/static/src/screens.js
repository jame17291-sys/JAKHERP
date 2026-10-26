import { Component, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';

// A custom screen is a new record type with its own list, form and menu (models/screens.py). Its
// form fields are added in Form Designer; here: its name, menu, who can use it and its list columns.
export class JakhScreenBuilder extends Component {
    static template = 'jakh_designer.ScreenBuilder';
    props = useProps(standardActionServiceProps);
    state = proxy({ catalog: {screens: [], menus: [], groups: [], max_columns: 8}, selectedId: '', screen: null,
        newLabel: '', dirty: false, busy: false, error: '', message: '', scope: false });

    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        onWillStart(() => this.load());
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
    choose(id) {
        const screen = this.state.catalog.screens.find(item => item.id === Number(id));
        if (screen) { this.accept(screen); } else { this.state.screen = null; this.state.selectedId = ''; }
    }
    isSelected(screen) { return this.state.selectedId === String(screen.id); }
    get definition() { return this.state.screen?.definition; }
    markDirty() { this.state.dirty = true; this.state.message = ''; }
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
    operationLabel(operation) {
        return {publish: _t('Published'), hide: _t('Menu hidden'), show: _t('Menu shown')}[operation] || operation;
    }

    async createScreen() {
        const label = this.state.newLabel.trim();
        if (!label) { return; }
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
    openRecords() {
        return this.action.doAction({type: 'ir.actions.act_window', name: this.state.screen.name,
            res_model: this.state.screen.model, views: [[false, 'list'], [false, 'form']]});
    }
}

registry.category('actions').add('jakh_screen_builder', JakhScreenBuilder);
