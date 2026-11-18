import { Component, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';
import { parseBooleanInput } from '@jakh_designer/layout';

/** Operators a filter or condition offers for a column type (R44: typed, never free text). */
function operatorsFor(type, relative = false) {
    const base = {
        char: ['ilike', '=', '!=', 'set', 'not_set'], text: ['ilike', 'set', 'not_set'],
        selection: ['=', '!=', 'set', 'not_set'], boolean: ['='],
        integer: ['=', '!=', '>', '>=', '<', '<='], float: ['>', '>=', '<', '<=', '=', '!='],
        monetary: ['>', '>=', '<', '<=', '=', '!='],
        date: ['=', '>', '>=', '<', '<=', 'set', 'not_set'], datetime: ['>', '>=', '<', '<=', 'set', 'not_set'],
        link: ['=', '!=', 'ilike', 'set', 'not_set'],
    }[type] || ['='];
    return relative && (type === 'date' || type === 'datetime') ? [...base, 'within_days', 'days_ago'] : base;
}

/** The value a typed picker gives the server for a column type; throws on an invalid value. */
function typedValue(type, operator, raw) {
    if (operator === 'set' || operator === 'not_set') { return true; }
    if (operator === 'within_days' || operator === 'days_ago') {
        const days = Number(raw);
        if (raw === '' || !Number.isInteger(days) || days < 0 || days > 3650) { throw new Error(_t('Enter a number of days from 0 to 3650.')); }
        return days;
    }
    if (type === 'boolean') {
        try { return parseBooleanInput(raw); } catch { throw new Error(_t('Enter true or false for a checkbox field.')); }
    }
    if (type === 'integer' || type === 'float' || type === 'monetary') {
        const number = Number(raw);
        if (raw === '' || raw === null || !Number.isFinite(number) || (type === 'integer' && !Number.isInteger(number))) {
            throw new Error(_t('Enter a number.'));
        }
        return number;
    }
    if (type === 'link' && operator !== 'ilike') {
        if (!Number.isInteger(raw) || raw < 1) { throw new Error(_t('Choose the linked record.')); }
        return raw;
    }
    if (type === 'datetime' && typeof raw === 'string' && raw.includes('T')) {
        // A local date and time from the picker, stored in UTC like every date-time.
        const date = new Date(raw);
        if (Number.isNaN(date.getTime())) { throw new Error(_t('Enter a valid date.')); }
        return date.toISOString().slice(0, 19).replace('T', ' ');
    }
    if (typeof raw !== 'string' || !raw.trim()) { throw new Error(_t('Enter a value.')); }
    return raw.trim();
}

function operatorLabel(operator) {
    return {
        '=': _t('Is'), '!=': _t('Is not'), ilike: _t('Contains text'), '>': _t('Greater than'), '>=': _t('At least'),
        '<': _t('Less than'), '<=': _t('At most'), set: _t('Is filled in'), not_set: _t('Is empty'),
        within_days: _t('Within the next … days'), days_ago: _t('At least … days ago'),
    }[operator] || operator;
}

class BuilderBase extends Component {
    props = useProps(standardActionServiceProps);
    state = proxy({catalog: {models: [], companies: [], reports: [], rules: [], presets: []}, model: '', company: '', name: '',
        busy: false, error: '', message: '', selectedId: '', result: null, dirty: true,
        columns: [], groupBy: '', filters: [], order: 'id desc', reportId: false, version: false, sharedWith: [], columnQuery: '',
        viewer: null, picker: {key: '', query: '', options: []},
        trigger: {kind: 'create'}, match: 'all', conditions: [], actions: [], catchUp: false, ruleId: false,
        history: null, historyRule: false, dry: null, dryRule: false, dryQuery: '', dryOptions: []});
    setup() {
        this.orm = useService('orm'); this.action = useService('action');
        onWillStart(() => this.load());
    }
    async run(callback) {
        if (this.state.busy) return;
        this.state.busy = true; this.state.error = ''; this.state.message = '';
        try { return await callback(); }
        catch(error) { this.state.error = error.data?.message || error.message || _t('The operation could not be completed.'); }
        finally { this.state.busy = false; }
    }
    /** The model asked for from a list or form (Studio shortcuts), else the first one offered. */
    wantedModel() {
        const wanted = this.props.action?.context?.jakh_designer_model;
        return this.state.catalog.models.some(item => item.model === wanted) ? wanted : this.state.catalog.models[0]?.model || '';
    }
    /** The company in use when it is one of the person's companies, else their first. */
    wantedCompany() {
        const current = this.state.catalog.current_company;
        return String(this.state.catalog.companies.some(item => item.id === current) ? current : this.state.catalog.companies[0]?.id || '');
    }
    get modelInfo() { return this.state.catalog.models.find(item => item.model === this.state.model); }
    get businessModels() { return this.state.catalog.models.filter(item => !item.screen); }
    get screenModels() { return this.state.catalog.models.filter(item => item.screen); }
    get fields() { return Object.entries(this.modelInfo?.fields || {}).map(([key,item])=>({key,...item})).sort((a,b)=>a.string.localeCompare(b.string)); }
    /** Columns offered to choose: what the forms and lists show, plus any already chosen (saved before R44). */
    get offeredFields() { return this.fields.filter(item => item.offered || this.state.columns.includes(item.key)); }
    get customFields() { return Object.entries(this.modelInfo?.custom_fields || {}).map(([key,item])=>({key,...item})); }
    fieldLabel(key) { return this.modelInfo?.fields[key]?.string || key; }
    fieldType(key) { return this.modelInfo?.fields[key]?.type || 'char'; }
    fieldInfo(key) { return this.modelInfo?.fields[key] || {}; }
    operators(key, relative = false) { return operatorsFor(this.fieldType(key), relative); }
    operatorLabel(operator) { return operatorLabel(operator); }
    companyName(id) { return this.state.catalog.companies.find(item => item.id === id)?.name || _t('Company unavailable'); }
    download(filename, content, type) {
        const url = URL.createObjectURL(new Blob([content], {type}));
        const link = document.createElement('a'); link.href = url; link.download = filename; link.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
    }
    /** Typed value pickers shared by report filters and rule conditions. */
    setOperator(item, operator) {
        item.operator = operator;
        if (operator === 'set' || operator === 'not_set') { item.value = true; delete item.label; }
        else if (operator === 'within_days' || operator === 'days_ago') { item.value = 7; delete item.label; }
        else if (this.fieldType(item.field) === 'boolean') { item.value = true; }
        else if (this.fieldType(item.field) === 'link' && operator === 'ilike') { item.value = ''; delete item.label; }
        else if (typeof item.value !== 'string' && this.fieldType(item.field) !== 'link') { item.value = ''; }
        this.state.dirty = true;
    }
    setField(item, key) {
        item.field = key; delete item.label;
        const type = this.fieldType(key);
        item.operator = operatorsFor(type)[0];
        item.value = type === 'boolean' ? true : type === 'selection' ? (this.fieldInfo(key).selection?.[0]?.[0] || '') : type === 'link' ? false : '';
        this.state.dirty = true;
    }
    inputKind(item) {
        const type = this.fieldType(item.field);
        if (['set', 'not_set'].includes(item.operator)) return 'none';
        if (['within_days', 'days_ago'].includes(item.operator)) return 'number';
        if (type === 'link') return item.operator === 'ilike' ? 'text' : 'link';
        if (type === 'integer' || type === 'float' || type === 'monetary') return 'number';
        if (type === 'date') return 'date';
        if (type === 'datetime') return 'datetime-local';
        if (type === 'selection' || type === 'boolean') return type;
        return 'text';
    }
    async searchLinks(key, relation, query) {
        this.state.picker = {key, query, options: []};
        if (!relation || !query.trim()) return;
        const options = await this.orm.call(relation, 'name_search', [], {name: query, limit: 8});
        if (this.state.picker.key === key && this.state.picker.query === query) {
            this.state.picker.options = options.map(([id, name]) => ({id, name}));
        }
    }
    chooseLink(item, option) { item.value = option.id; item.label = option.name; this.state.picker = {key: '', query: '', options: []}; this.state.dirty = true; }
    /** Values as the server takes them; an invalid value stops before any call. */
    typedItems(items) {
        return items.map(item => {
            const value = typedValue(this.fieldType(item.field), item.operator, item.value);
            const result = {field: item.field, operator: item.operator, value};
            if (item.label && this.fieldType(item.field) === 'link' && typeof value === 'number') result.label = item.label;
            return result;
        });
    }
}

export class JakhReportBuilder extends BuilderBase {
    static template = 'jakh_designer.ReportBuilder';
    async load() {
        return this.run(async()=>{
            const shared = this.props.action?.context?.jakh_report_id;
            if (shared) {
                const opened = await this.orm.call('jakh.designer.report','open_shared_report',[shared]);
                if (opened.viewer) { this.state.viewer = opened; this.state.reportId = opened.id; return; }
            }
            this.state.catalog = await this.orm.call('jakh.designer.report','get_report_catalog',[]);
            this.state.model = this.wantedModel();
            this.state.company = this.wantedCompany(); this.newReport();
            if (shared) { this.state.selectedId = String(shared); this.chooseReport(); }
        });
    }
    newReport() {
        this.state.reportId = false; this.state.version = false; this.state.selectedId = '';
        // Start from the record's title: name on business forms, x_name on custom screens.
        const title = ['name', 'x_name'].find(key => this.fields.some(item => item.key === key));
        this.state.name = ''; this.state.filters = []; this.state.columns = title ? [title] : [];
        this.state.groupBy = ''; this.state.order = 'id desc'; this.state.sharedWith = [];
        this.state.result = null; this.state.dirty = true;
    }
    /** Another source: columns and filters start again; the name typed so far stays. */
    changeSource(model) { const name = this.state.name; this.state.model = model; this.newReport(); this.state.name = name; }
    chooseReport() {
        const report = this.state.catalog.reports.find(item => item.id === Number(this.state.selectedId));
        if (!report) return;
        this.state.model = report.model; this.state.company = String(report.company_id); this.state.name = report.name;
        this.state.reportId = report.id; this.state.version = report.version;
        this.state.columns = [...report.spec.columns]; this.state.filters = report.spec.filters.map(item=>({...item}));
        this.state.groupBy = report.spec.group_by; this.state.order = report.spec.order;
        this.state.sharedWith = [...(report.shared_with || [])];
        this.state.result = null; this.state.dirty = false;
    }
    reportLabel(report) { return `${report.name} · ${report.company || this.companyName(report.company_id)}`; }
    get paletteFields() {
        const words = this.state.columnQuery.trim().toLowerCase();
        return this.offeredFields.filter(item => !words || item.string.toLowerCase().includes(words));
    }
    get sortable() { return this.state.columns.filter(key => this.fieldInfo(key).sortable && key.split('.').length <= 2); }
    get orderKey() { return this.state.order.split(' ')[0]; }
    get orderDirection() { return this.state.order.split(' ')[1] || 'desc'; }
    setOrder(key, direction) { this.state.order = `${key} ${direction}`; this.state.dirty = true; }
    toggleColumn(key) {
        const index = this.state.columns.indexOf(key);
        if (index < 0) { if (this.state.columns.length >= 12) { this.state.error = _t('Choose at most 12 columns.'); return; } this.state.columns.push(key); }
        else this.state.columns.splice(index,1);
        if (!this.state.columns.includes(this.state.groupBy)) this.state.groupBy = '';
        this.state.dirty = true;
    }
    moveColumn(index, delta) {
        if(index+delta < 0 || index+delta >= this.state.columns.length) return;
        this.state.columns.splice(index+delta,0,this.state.columns.splice(index,1)[0]); this.state.dirty = true;
    }
    addFilter() {
        const item = {field: '', operator: '=', value: ''};
        this.setField(item, this.state.columns[0] || this.offeredFields[0]?.key || '');
        this.state.filters.push(item); this.state.dirty = true;
    }
    toggleShare(id) {
        const index = this.state.sharedWith.indexOf(id);
        if (index < 0) this.state.sharedWith.push(id); else this.state.sharedWith.splice(index, 1);
        this.state.dirty = true;
    }
    spec() {
        return {columns:[...this.state.columns], group_by:this.state.groupBy, filters:this.typedItems(this.state.filters), order:this.state.order};
    }
    async save() {
        return this.run(async()=>{
            const spec = this.spec();
            const result = await this.orm.call('jakh.designer.report','save_report',[this.state.name,this.state.model,Number(this.state.company),spec,this.state.reportId,this.state.version],{shared_with:[...this.state.sharedWith]});
            this.state.reportId=result.id; this.state.version=result.version; this.state.dirty=false;
            this.state.catalog = await this.orm.call('jakh.designer.report','get_report_catalog',[]);
            this.state.selectedId=String(result.id); this.state.message=_t('Report definition saved.');
        });
    }
    /** Live records of the definition as it is now, saved or not. */
    async preview() {
        return this.run(async()=>{
            if (this.state.viewer) { this.state.result = await this.orm.call('jakh.designer.report','get_report_data',[this.state.reportId,200]); return; }
            this.state.result = this.state.reportId && !this.state.dirty
                ? await this.orm.call('jakh.designer.report','get_report_data',[this.state.reportId,200])
                : await this.orm.call('jakh.designer.report','preview_report',[this.state.model,Number(this.state.company),this.spec(),200]);
        });
    }
    get canExport() { return Boolean(this.state.reportId && (this.state.viewer || !this.state.dirty) && !this.state.busy); }
    async exportCsv() {
        return this.run(async()=>{
            const data=await this.orm.call('jakh.designer.report','export_csv',[this.state.reportId]);
            this.download(data.filename,data.csv,'text/csv;charset=utf-8');
            if(data.truncated) this.state.message=_t('Export includes the first 1,000 records. Narrow the filters for a complete export.');
        });
    }
    async exportXlsx() {
        return this.run(async()=>{
            const data=await this.orm.call('jakh.designer.report','export_xlsx',[this.state.reportId]);
            const bytes=Uint8Array.from(atob(data.xlsx),char=>char.charCodeAt(0));
            this.download(data.filename,bytes,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
            if(data.truncated) this.state.message=_t('Export includes the first 1,000 records. Narrow the filters for a complete export.');
        });
    }
    async print(pdf=false) { return this.run(async()=>{const action=await this.orm.call('jakh.designer.report','print_report',[this.state.reportId,pdf]); await this.action.doAction(action);}); }
    get groups() { return this.state.result?.groups || []; }
    totalText(totals, key) { return (totals?.[key] || []).map(item => item.display).join(' · '); }
    get hasTotals() { return Boolean(this.state.result && Object.keys(this.state.result.totals || {}).length); }
}

const TRIGGER_KINDS = ['create', 'save', 'status', 'approval', 'date'];
const ACTION_KINDS = ['todo', 'note', 'email', 'set', 'warning', 'block', 'create', 'submit'];

export class JakhAutomationBuilder extends BuilderBase {
    static template = 'jakh_designer.AutomationBuilder';
    async load() {
        return this.run(async()=>{
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
            this.state.model=this.wantedModel();
            this.state.company=this.wantedCompany();
            this.newRule();
        });
    }
    get info() { return this.modelInfo?.automation || {}; }
    get readOnlyScreen() { return Boolean(this.modelInfo?.screen && !this.modelInfo.can_act); }
    get triggerKinds() {
        return TRIGGER_KINDS.filter(kind => (kind !== 'status' || this.info.status_field) && (kind !== 'approval' || this.info.approval)
            && (kind !== 'date' || Object.keys(this.info.dates || {}).length));
    }
    get actionKinds() {
        const info = this.info, event = this.state.trigger.kind !== 'date';
        return ACTION_KINDS.filter(kind => ({
            todo: info.activities, note: info.notes && !info.read_only, email: (info.templates || []).length && !info.read_only,
            set: Object.keys(info.settable || {}).length, warning: event && this.state.trigger.kind !== 'approval',
            block: event && this.state.trigger.kind !== 'approval' && !info.read_only, create: info.tasks && !info.read_only,
            submit: info.submit && this.state.trigger.kind !== 'approval',
        }[kind]));
    }
    get conditionFields() { return Object.entries(this.info.conditions || {}).map(([key,item])=>({key,...item})).sort((a,b)=>a.string.localeCompare(b.string)); }
    get settableFields() { return Object.entries(this.info.settable || {}).map(([key,item])=>({key,...item})); }
    get peoplePaths() { return Object.entries(this.info.people || {}).map(([key,label])=>({key,label})); }
    get dateFields() { return Object.entries(this.info.dates || {}).map(([key,label])=>({key,label})); }
    get watchFields() { return Object.entries(this.info.watchable || {}).map(([key,label])=>({key,label})).sort((x,y)=>x.label.localeCompare(y.label)); }
    sameValue(left, right) { return String(left) === String(right); }
    setPreset(action, value) { action.to.preset = Number(value); }
    setTemplate(action, value) { action.template = Number(value); }
    triggerLabel(kind) {
        return {create:_t('A record is created'), save:_t('A record is saved'), status:_t('Its status changes'),
            approval:_t('It is approved or rejected'), date:_t('A date on it is due')}[kind] || kind;
    }
    actionLabel(kind) {
        return {todo:_t('Assign a to-do'), note:_t('Post a note or notify followers'), email:_t('Send an email from a template'),
            set:_t('Set a field'), warning:_t('Show a warning'), block:_t('Refuse the save with a message'),
            create:_t('Create a task in its project'), submit:_t('Submit it for approval')}[kind] || kind;
    }
    stageClass(stage) { return {draft:'text-bg-secondary', testing:'text-bg-info', live:'text-bg-success', paused:'text-bg-warning'}[stage] || 'text-bg-light'; }
    newRule() {
        this.state.ruleId = false; this.state.name = ''; this.state.trigger = {kind: 'create'}; this.state.match = 'all';
        this.state.conditions = []; this.state.catchUp = false;
        this.state.actions = this.info.activities ? [{kind:'todo', to:{type:'owner'}, summary:'', note:'', days:0}] : [];
    }
    /** Another record type: the trigger, conditions and actions start again; the name typed so far stays. */
    changeModel(model) { const name = this.state.name; this.state.model = model; this.newRule(); this.state.name = name; }
    setTrigger(kind) {
        this.state.trigger = {kind};
        if (kind === 'save') this.state.trigger.fields = [];
        if (kind === 'status') this.state.trigger.to = '';
        if (kind === 'approval') this.state.trigger.decision = 'approved';
        if (kind === 'date') { this.state.trigger.field = Object.keys(this.info.dates || {})[0] || ''; this.state.trigger.offset = 0; }
        this.state.actions = this.state.actions.filter(action => this.actionKinds.includes(action.kind));
    }
    toggleWatched(key) {
        const watched = this.state.trigger.fields; const index = watched.indexOf(key);
        if (index < 0) { if (watched.length < 8) watched.push(key); } else watched.splice(index, 1);
    }
    addCondition() {
        const item = {field: '', operator: '=', value: ''};
        this.setField(item, this.conditionFields[0]?.key || '');
        this.state.conditions.push(item);
    }
    addAction(kind) {
        if (!kind || this.state.actions.length >= 5) return;
        const fresh = {todo:{kind, to:{type:'owner'}, summary:'', note:'', days:0}, note:{kind, body:'', notify:false},
            email:{kind, template:this.info.templates?.[0]?.id || false}, set:{kind, field:'', value:''},
            warning:{kind, message:''}, block:{kind, message:''}, create:{kind, to:{type:'owner'}, name:'', days:0}, submit:{kind}}[kind];
        this.state.actions.push(fresh);
    }
    setAssignee(action, type) {
        action.to = type === 'field' ? {type, field: this.peoplePaths[0]?.key || ''} : type === 'designation'
            ? {type, preset: this.state.catalog.presets[0]?.id || false} : {type: 'owner'};
    }
    settableType(action) { return this.info.settable?.[action.field]?.type || 'char'; }
    setSetField(action, key) {
        action.field = key; const type = this.settableType(action);
        action.value = type === 'boolean' ? true : type === 'selection' ? (this.info.settable[key].selection?.[0]?.[0] || '') : type === 'many2one' ? false : '';
    }
    /** The rule as the server takes it; invalid input stops here without any call. */
    buildSpec() {
        const actions = this.state.actions.map(action => {
            const copy = JSON.parse(JSON.stringify(action));
            if (copy.kind === 'set') {
                const type = this.settableType(copy);
                if (type === 'boolean') copy.value = typedValue('boolean', '=', copy.value);
                else if (type === 'integer' || type === 'float') copy.value = typedValue(type, '=', copy.value);
                else if (type === 'many2one' && !Number.isInteger(copy.value)) throw new Error(_t('Choose a person.'));
                delete copy.label;
            }
            if (copy.kind === 'todo' || copy.kind === 'create') copy.days = Number(copy.days) || 0;
            if (copy.kind === 'email') copy.template = Number(copy.template);
            if (copy.to?.type === 'designation') copy.to.preset = Number(copy.to.preset);
            return copy;
        });
        const trigger = {...this.state.trigger};
        if (trigger.kind === 'date') trigger.offset = Number(trigger.offset) || 0;
        if (trigger.kind === 'status' && this.info.status_field === 'stage_id' && trigger.to !== '') trigger.to = Number(trigger.to);
        if (trigger.kind === 'save') trigger.fields = [...trigger.fields];
        return {schema: 2, trigger, match: this.state.match, conditions: this.typedItems(this.state.conditions), actions,
            catch_up: trigger.kind === 'date' && Boolean(this.state.catchUp)};
    }
    async save() {
        return this.run(async()=>{
            const spec = this.buildSpec();
            const result = await this.orm.call('jakh.designer.automation','save_rule',[this.state.name,this.state.model,Number(this.state.company),spec,this.state.ruleId]);
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
            this.state.ruleId = result.id;
            this.state.message=_t('Rule saved as a draft. Test it on one record, then put it live.');
        });
    }
    editRule(rule) {
        if (rule.stage === 'live') return;
        const spec = rule.spec;
        this.state.model = rule.model; this.state.company = String(rule.company_id); this.state.name = rule.name; this.state.ruleId = rule.id;
        this.state.trigger = JSON.parse(JSON.stringify(spec.trigger)); this.state.match = spec.match;
        this.state.conditions = spec.conditions.map(item => ({...item})); this.state.actions = JSON.parse(JSON.stringify(spec.actions));
        this.state.catchUp = Boolean(spec.catch_up);
    }
    ruleModel(rule) { return this.state.catalog.models.find(item => item.model === rule.model)?.label || rule.model; }
    ruleCompany(rule) { return this.companyName(rule.company_id); }
    ruleTrigger(rule) { return this.triggerLabel(rule.spec?.trigger?.kind); }
    ruleActions(rule) { return (rule.spec?.actions || []).map(action => this.actionLabel(action.kind)).join(' · '); }
    async setStage(rule, stage) {
        return this.run(async()=>{
            await this.orm.call('jakh.designer.automation','set_stage',[rule.id, stage]);
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
        });
    }
    async execute(rule) {
        return this.run(async()=>{
            const result=await this.orm.call('jakh.designer.automation','run_rule_now',[rule.id]);
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
            this.state.message=result.last_error || _t('Rule checked. Open history to review deliveries.');
        });
    }
    async history(rule) {
        return this.run(async()=>{ this.state.history=await this.orm.call('jakh.designer.automation','get_rule_history',[rule.id]); this.state.historyRule = rule.id; });
    }
    openDry(rule) { this.state.dryRule = rule.id; this.state.dry = null; this.state.dryQuery = ''; this.state.dryOptions = []; }
    async searchDry(rule, query) {
        this.state.dryQuery = query;
        if (!query.trim()) { this.state.dryOptions = []; return; }
        const options = await this.orm.call(rule.model, 'name_search', [], {name: query, limit: 8});
        if (this.state.dryQuery === query) this.state.dryOptions = options.map(([id, name]) => ({id, name}));
    }
    async dryRun(rule, recordId) {
        return this.run(async()=>{ this.state.dry = await this.orm.call('jakh.designer.automation','dry_run',[rule.id, recordId]); this.state.dryOptions = []; });
    }
}

registry.category('actions').add('jakh_report_builder',JakhReportBuilder);
registry.category('actions').add('jakh_automation_builder',JakhAutomationBuilder);
