import { Component, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';
import { freshId, moveWithin, moveField } from '@jakh_designer/layout';

// Show and require conditions are chosen from these lists, never typed (schema.py OPERATORS).
const CONDITION_OPERATORS = {selection: ['=', '!=', 'set', 'not_set'], char: ['=', '!=', 'set', 'not_set'],
    date: ['=', '!=', 'set', 'not_set'], many2one: ['set', 'not_set'], boolean: ['='],
    integer: ['=', '!='], float: ['=', '!='], monetary: ['=', '!='], state: ['=', '!=']};
const NUMBERS = ['integer', 'float', 'monetary'];

export class JakhFormDesigner extends Component {
    static template = 'jakh_designer.FormDesigner';
    props = useProps(standardActionServiceProps);
    state = proxy({ catalog: {models: [], designs: []}, selectedModel: '', design: null,
        tab: 0, dirty: false, busy: false, error: '', message: '', preview: false, scope: false,
        workspace: 'forms' });

    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        // Screen Builder's "Design its form" opens a custom screen's form directly.
        onWillStart(async () => {
            await this.load();
            if (this.state.selectedModel && this.state.selectedModel === this.props.action?.context?.jakh_designer_model) {
                await this.openDesign();
            }
        });
    }
    get businessForms() { return this.state.catalog.models.filter(item => !item.screen); }
    get screenForms() { return this.state.catalog.models.filter(item => item.screen); }

    get fieldTypes() {
        return [{type: 'char', label: _t('Text')}, {type: 'text', label: _t('Long text')},
            {type: 'boolean', label: _t('Checkbox')}, {type: 'integer', label: _t('Whole number')},
            {type: 'float', label: _t('Decimal number')}, {type: 'date', label: _t('Date')},
            {type: 'datetime', label: _t('Date and time')}, {type: 'selection', label: _t('Dropdown')},
            {type: 'many2one', label: _t('Link')}, {type: 'monetary', label: _t('Amount')}];
    }
    // Links need a supported record type installed here; amounts need the form's own currency.
    get availableTypes() {
        const model = this.state.catalog.models.find(item => item.model === this.state.design?.model);
        return this.fieldTypes.filter(item => (item.type !== 'many2one' || this.linkTargets.length)
            && (item.type !== 'monetary' || model?.amounts));
    }
    get linkTargets() { return this.state.catalog.link_targets || []; }
    get currentModel() { return this.state.catalog.models.find(item => item.model === this.state.design?.model); }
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
        this.state.tab = Math.min(this.state.tab, design.layout.tabs.length - 1);
    }
    async openDesign() {
        return this.run(async () => {
            this.accept(await this.orm.call('jakh.designer.design', 'create_design', [this.state.selectedModel]));
        });
    }
    async save() {
        return this.run(async () => {
            const design = this.state.design;
            this.accept(await this.orm.call('jakh.designer.design', 'save_draft', [design.id, design.version, JSON.parse(JSON.stringify(design.layout))]));
            this.state.message = _t('Draft saved. Live forms have not changed.');
        });
    }
    async publish() {
        if (this.state.dirty || !this.state.scope) { return; }
        return this.run(async () => {
            const design = this.state.design;
            this.accept(await this.orm.call('jakh.designer.design', 'publish_design', [design.id, design.version, true]));
            this.state.message = _t('Published. Reopen the target form to load its additional tabs.');
        });
    }
    async revert(revision = false) {
        if (!this.state.scope) { return; }
        return this.run(async () => {
            const design = this.state.design;
            this.accept(await this.orm.call('jakh.designer.design', 'revert_design', [design.id, design.version, revision, true]));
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
    openRecords() {
        return this.action.doAction({type: 'ir.actions.act_window', name: this.state.design.name,
            res_model: this.state.design.model, view_mode: 'list,form', views: [[false, 'list'], [false, 'form']]});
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
