import { Component, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { ConfirmationDialog } from '@web/core/confirmation_dialog/confirmation_dialog';
import { useSetupAction } from '@web/search/action_hook';
import { View } from '@web/views/view';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';
import { freshId, moveWithin, moveField, placementKey, placementFromKey, setOriginal, defaultFor, cleanLayout } from '@jakh_designer/layout';

// Show and require conditions are chosen from these lists, never typed (schema.py OPERATORS).
const CONDITION_OPERATORS = {selection: ['=', '!=', 'set', 'not_set'], char: ['=', '!=', 'set', 'not_set'],
    date: ['=', '!=', 'set', 'not_set'], many2one: ['set', 'not_set'], boolean: ['='],
    integer: ['=', '!='], float: ['=', '!='], monetary: ['=', '!='], state: ['=', '!=']};
const NUMBERS = ['integer', 'float', 'monetary'];
// What a field type allows (schema.py DEFAULT_TYPES, LIST_TYPES, SEARCH_TYPES).
const DEFAULT_TYPES = ['char', 'text', 'boolean', 'integer', 'float', 'monetary', 'selection'];
const LIST_TYPES = ['char', 'boolean', 'integer', 'float', 'date', 'datetime', 'selection', 'many2one', 'monetary'];

export class JakhFormDesigner extends Component {
    static template = 'jakh_designer.FormDesigner';
    static components = { View };
    props = useProps(standardActionServiceProps);
    state = proxy({ catalog: {models: [], designs: []}, selectedModel: '', design: null,
        tab: 0, dirty: false, busy: false, error: '', message: '', preview: false, scope: false,
        confirmExisting: false, confirmReplace: false, record: null, workspace: 'forms' });

    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        this.dialog = useService('dialog');
        // Leaving with unsaved changes asks first (R44); closing the tab asks the browser's question.
        useSetupAction({
            beforeLeave: () => this.confirmLeave(),
            beforeUnload: (event) => { if (this.state.dirty) { event.preventDefault(); event.returnValue = ''; } },
        });
        // Screen Builder's "Design its form" opens a custom screen's form directly.
        onWillStart(async () => {
            await this.load();
            if (this.state.selectedModel && this.state.selectedModel === this.props.action?.context?.jakh_designer_model) {
                await this.openDesign();
            }
        });
    }
    confirmLeave() {
        if (!this.state.dirty) { return true; }
        return new Promise(resolve => {
            this.dialog.add(ConfirmationDialog, {
                title: _t('Unsaved changes'),
                body: _t('This design has changes that are not saved. Leave without saving them?'),
                confirmLabel: _t('Leave without saving'), cancelLabel: _t('Stay'),
                confirm: () => resolve(true), cancel: () => resolve(false),
            }, {onClose: () => resolve(false)});
        });
    }
    get businessForms() { return this.state.catalog.models.filter(item => !item.screen); }
    get screenForms() { return this.state.catalog.models.filter(item => item.screen); }
    get arabic() { return Boolean(this.state.catalog.arabic); }

    get fieldTypes() {
        return [{type: 'char', label: _t('Text')}, {type: 'text', label: _t('Long text')},
            {type: 'boolean', label: _t('Checkbox')}, {type: 'integer', label: _t('Whole number')},
            {type: 'float', label: _t('Decimal number')}, {type: 'date', label: _t('Date')},
            {type: 'datetime', label: _t('Date and time')}, {type: 'selection', label: _t('Dropdown')},
            {type: 'many2one', label: _t('Link')}, {type: 'monetary', label: _t('Amount')},
            {type: 'binary', label: _t('File')}];
    }
    // Links need a supported record type installed here; amounts need the form's own currency.
    get availableTypes() {
        const model = this.currentModel;
        return this.fieldTypes.filter(item => (item.type !== 'many2one' || this.linkTargets.length)
            && (item.type !== 'monetary' || model?.amounts));
    }
    get linkTargets() { return this.state.catalog.link_targets || []; }
    get roles() { return (this.state.catalog.roles || []).filter(role => role.key !== 'everyone'); }
    get currentModel() { return this.state.catalog.models.find(item => item.model === this.state.design?.model); }
    get original() { return this.state.design?.original || {pages: [], fields: []}; }
    // A condition refers to another suitable field of this layout or to the form's status; a field
    // everyone sees never depends on a financial-only one.
    conditionFields(field) {
        const result = this.state.design.layout.tabs.flatMap(tab => tab.sections.flatMap(section => section.fields))
            .filter(item => item.id !== field.id && CONDITION_OPERATORS[item.type]
                && (item.visibility === 'internal' || field.visibility === 'financial'))
            .map(item => ({key: item.id, label: item.label, type: item.type, options: item.options || []}));
        const states = this.currentModel?.states || [];
        if (states.length) { result.push({key: 'state', label: _t('Status'), type: 'state', options: states}); }
        return result;
    }
    conditionTarget(field, condition) { return this.conditionFields(field).find(item => item.key === condition?.field); }
    operatorsFor(type) { return CONDITION_OPERATORS[type] || []; }
    operatorLabel(operator) {
        return {'=': _t('is'), '!=': _t('is not'), set: _t('is filled in'), not_set: _t('is empty')}[operator] || operator;
    }
    defaultValue(target) {
        if (['selection', 'state'].includes(target.type)) { return target.options[0]?.value; }
        if (target.type === 'boolean') { return true; }
        if (NUMBERS.includes(target.type)) { return 0; }
        if (target.type === 'date') { return new Date().toISOString().slice(0, 10); }
        return '';
    }
    conditionFor(target) {
        const operator = this.operatorsFor(target.type)[0];
        const condition = {field: target.key, operator};
        if (['=', '!='].includes(operator)) { condition.value = this.defaultValue(target); }
        return condition;
    }
    setShowMode(field, mode) {
        if (mode === 'always') { delete field.show_if; }
        else if (this.conditionFields(field).length) { field.show_if = this.conditionFor(this.conditionFields(field)[0]); }
        this.markDirty();
    }
    setRequireMode(field, mode) {
        if (mode === 'never') { delete field.require_if; }
        else if (mode === 'always') { field.require_if = 'always'; }
        else if (this.conditionFields(field).length) { field.require_if = this.conditionFor(this.conditionFields(field)[0]); }
        this.markDirty();
    }
    setConditionField(field, key, name) {
        const target = this.conditionFields(field).find(item => item.key === name);
        if (target) { field[key] = this.conditionFor(target); this.markDirty(); }
    }
    setConditionOperator(field, key, operator) {
        const condition = field[key];
        const target = this.conditionTarget(field, condition);
        if (!target || !this.operatorsFor(target.type).includes(operator)) { return; }
        condition.operator = operator;
        if (['set', 'not_set'].includes(operator)) { delete condition.value; }
        else if (!('value' in condition)) { condition.value = this.defaultValue(target); }
        this.markDirty();
    }
    setConditionValue(field, key, raw) {
        const condition = field[key];
        const target = this.conditionTarget(field, condition);
        if (!target) { return; }
        condition.value = target.type === 'boolean' ? raw === 'true' : NUMBERS.includes(target.type) ? Number(raw) : raw;
        this.markDirty();
    }
    // Help, default value, lists and filters (R44).
    canDefault(field) { return DEFAULT_TYPES.includes(field.type); }
    canList(field) { return Boolean(this.currentModel?.lists) && LIST_TYPES.includes(field.type); }
    canSearch(field) { return Boolean(this.currentModel?.lists) && field.type !== 'binary'; }
    setText(node, key, value) {
        if (value.trim()) { node[key] = value; } else { delete node[key]; }
        this.markDirty();
    }
    setDefault(field, raw) {
        const value = defaultFor(field, raw);
        if (value === undefined) { delete field.default; } else { field.default = value; }
        this.markDirty();
    }
    setFlag(field, key, checked) {
        if (checked) { field[key] = true; } else { delete field[key]; }
        this.markDirty();
    }
    // Sections go to the Studio tabs, inside an original tab or after an original field.
    placement(section) { return placementKey(section.place); }
    setPlacement(section, key) {
        const place = placementFromKey(key);
        if (place) { section.place = place; } else { delete section.place; }
        this.markDirty();
    }
    // Original fields: rename (English and Arabic), hide, or show only to some roles.
    originalEntry(name) { return (this.state.design.layout.existing || []).find(entry => entry.name === name) || {}; }
    setOriginalValue(name, key, value) {
        if (setOriginal(this.state.design.layout, name, key, value)) { this.markDirty(); }
    }
    toggleOriginalRole(name, role) {
        const roles = [...(this.originalEntry(name).roles || [])];
        const index = roles.indexOf(role);
        if (index >= 0) { roles.splice(index, 1); } else { roles.push(role); }
        this.setOriginalValue(name, 'roles', roles);
    }
    protectedReason(field) {
        return {required: _t('Required by this form: it can be renamed, never hidden.'),
            control: _t('A business control of this form: it can be renamed, never hidden.'),
            rule: _t('Other parts of this form depend on it: it can be renamed, never hidden.')}[field.protected] || '';
    }
    typeLabel(type) { return this.fieldTypes.find(item => item.type === type)?.label || type; }
    linkLabel(model) { return this.linkTargets.find(item => item.model === model)?.label || model; }
    get activeTab() { return this.state.design?.layout.tabs[this.state.tab]; }
    get sections() { return this.state.design?.layout.tabs.flatMap(tab => tab.sections.map(section => ({...section, title: `${tab.label} / ${section.label}`}))) || []; }
    isPublished(item) { return Boolean(this.state.design.registered_fields[item.id]); }
    markDirty() { this.state.dirty = true; this.state.message = ''; }

    async run(callback) {
        if (this.state.busy) { return; }
        this.state.busy = true; this.state.error = ''; this.state.message = '';
        try { return await callback(); }
        catch (error) { this.state.error = error.data?.message || error.message || _t('The operation could not be completed.'); }
        finally { this.state.busy = false; }
    }

    async load() {
        return this.run(async () => {
            this.state.catalog = await this.orm.call('jakh.designer.design', 'get_catalog', []);
            const wanted = this.props.action?.context?.jakh_designer_model;
            this.state.selectedModel = this.state.catalog.models.some(item => item.model === wanted)
                ? wanted : this.state.catalog.models[0]?.model || '';
        });
    }
    accept(design) {
        this.state.design = design; this.state.dirty = false; this.state.scope = false;
        this.state.confirmExisting = false; this.state.confirmReplace = false; this.state.record = null;
        // The record shown belonged to the previous version: back to the layout, or the page said there was no record.
        if (this.state.preview === 'record') { this.state.preview = false; }
        this.state.tab = Math.min(this.state.tab, design.layout.tabs.length - 1);
    }
    async openDesign() {
        if (!(await this.confirmLeave())) { return; }
        return this.run(async () => {
            this.accept(await this.orm.call('jakh.designer.design', 'create_design', [this.state.selectedModel]));
        });
    }
    async save() {
        return this.run(async () => {
            const design = this.state.design;
            this.accept(await this.orm.call('jakh.designer.design', 'save_draft', [design.id, design.version, cleanLayout(design.layout)]));
            this.state.message = _t('Draft saved. Live forms have not changed.');
        });
    }
    get warnings() { return this.state.design?.warnings || []; }
    get canPublish() {
        return !this.state.busy && !this.state.dirty && this.state.scope && (!this.warnings.length || this.state.confirmExisting);
    }
    async publish() {
        if (!this.canPublish) { return; }
        return this.run(async () => {
            const design = this.state.design;
            this.accept(await this.orm.call('jakh.designer.design', 'publish_design', [design.id, design.version, true, this.warnings.length > 0]));
            this.state.message = _t('Published. Reopen the target form to load its additional tabs.');
        });
    }
    // Restoring never happens over unsaved edits, and asks before replacing a saved, unpublished draft (bug 3).
    get canRestore() {
        return !this.state.busy && this.state.scope && !this.state.dirty
            && (!this.state.design.draft_pending || this.state.confirmReplace);
    }
    async revert(revision = false) {
        if (!this.state.scope || this.state.dirty || (revision && !this.canRestore)) { return; }
        return this.run(async () => {
            const design = this.state.design;
            this.accept(await this.orm.call('jakh.designer.design', 'revert_design',
                [design.id, design.version, revision, true, Boolean(revision && this.state.confirmReplace)]));
            this.state.message = _t('Form layout reverted. Stored custom field values were retained.');
        });
    }
    async exportDesign() {
        return this.run(async () => {
            const result = await this.orm.call('jakh.designer.design', 'export_design', [this.state.design.id]);
            this.download(result.filename, result.xml, 'application/xml;charset=utf-8');
        });
    }
    download(filename, data, type) {
        const url = URL.createObjectURL(new Blob([data], {type}));
        const link = document.createElement('a'); link.href = url; link.download = filename;
        link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
    // A custom screen opens through its own action, whose context sets the record's company (bug 4).
    async openRecords() {
        return this.run(async () => {
            const action = await this.orm.call('jakh.designer.design', 'records_action', [this.state.design.id]);
            await this.action.doAction(action);
        });
    }
    // Preview: the blank layout, or the saved draft on a real record (read-only, this administrator only).
    previewChoice(event) { return this.previewRecord(Number(event.target.value)); }
    async previewRecord(resId = false) {
        return this.run(async () => {
            const result = await this.orm.call('jakh.designer.design', 'preview_design', [this.state.design.id, resId]);
            // The form view's description stays outside reactive state: the same props on every render.
            const model = this.state.design.model;
            this.recordViewProps = result.arch ? {type: 'form', resModel: model, resId: result.res_id, arch: result.arch,
                fields: result.models[model].fields, relatedModels: result.models,
                display: {controlPanel: false}, preventCreate: true, preventEdit: true} : null;
            this.state.record = {records: result.records, res_id: result.res_id, key: `${result.res_id}-${Date.now()}`};
            this.state.preview = 'record';
        });
    }
    setPreview(mode) {
        if (mode === 'record') { return this.previewRecord(); }
        this.state.preview = mode; this.state.record = null;
    }
    addTab() {
        const id = freshId('tab');
        this.state.design.layout.tabs.push({id, label: _t('New tab'), sections: [{id: freshId('section'), label: _t('New section'), fields: []}]});
        this.state.tab = this.state.design.layout.tabs.length - 1; this.markDirty();
    }
    addSection() { this.activeTab.sections.push({id: freshId('section'), label: _t('New section'), fields: []}); this.markDirty(); }
    addField(type, section = this.activeTab.sections[0]) {
        if (!this.availableTypes.some(item => item.type === type)) { return; }
        const field = {id: freshId('field'), label: _t('New field'), type, visibility: 'internal'};
        if (type === 'selection') { field.options = [{value: 'choice_1', label: _t('Choice 1')}]; }
        if (type === 'many2one') { field.target = this.linkTargets[0].model; }
        if (type === 'monetary' && this.currentModel?.amounts_financial_only) { field.visibility = 'financial'; }
        section.fields.push(field); this.markDirty();
    }
    addChoice(field) {
        if (this.isPublished(field) || field.options.length >= 30) { return; }
        let number = field.options.length + 1;
        while (field.options.some(option => option.value === `choice_${number}`)) { number += 1; }
        field.options.push({value: `choice_${number}`, label: _t('New choice')}); this.markDirty();
    }
    removeChoice(field, index) {
        if (this.isPublished(field) || field.options.length <= 1) { return; }
        field.options.splice(index, 1); this.markDirty();
    }
    move(items, id, delta) { if (moveWithin(items, id, delta)) { this.markDirty(); } }
    remove(items, id) {
        const index = items.findIndex(item => item.id === id);
        if (index >= 0) { items.splice(index, 1); this.markDirty(); }
        this.state.tab = Math.min(this.state.tab, this.state.design.layout.tabs.length - 1);
    }
    transfer(fieldId, targetId) { if (moveField(this.state.design.layout, fieldId, targetId)) { this.markDirty(); } }
    drag(event, kind, id) {
        event.dataTransfer.setData('application/x-jakh-designer', JSON.stringify({kind, id}));
        event.dataTransfer.effectAllowed = kind === 'palette' ? 'copy' : 'move';
    }
    drop(event, kind, target, beforeId = null) {
        event.preventDefault(); event.stopPropagation();
        let payload;
        try { payload = JSON.parse(event.dataTransfer.getData('application/x-jakh-designer')); } catch { return; }
        if (kind === 'section' && payload.kind === 'palette') { this.addField(payload.id, target); }
        else if (kind === 'section' && payload.kind === 'field') {
            if (moveField(this.state.design.layout, payload.id, target.id, beforeId)) { this.markDirty(); }
        } else if (kind === payload.kind) {
            const items = kind === 'tab' ? this.state.design.layout.tabs : this.activeTab.sections;
            const from = items.findIndex(item => item.id === payload.id);
            const to = items.findIndex(item => item.id === target.id);
            if (from >= 0 && to >= 0 && from !== to) {
                items.splice(to, 0, items.splice(from, 1)[0]); this.markDirty();
                if (kind === 'tab') { this.state.tab = to; }
            }
        }
    }
}

registry.category('actions').add('jakh_form_designer', JakhFormDesigner);
