import { Component, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';
import { parseBooleanInput } from '@jakh_designer/layout';

class BuilderBase extends Component {
    props = useProps(standardActionServiceProps);
    state = proxy({catalog: {models: [], companies: [], reports: [], rules: []}, model: '', company: '', name: '',
        busy: false, error: '', message: '', selectedId: '', result: null, dirty: true,
        columns: [], groupBy: '', filters: [], order: 'id desc', reportId: false, version: false,
        trigger: 'created', watchField: '', actionKind: 'activity', updateField: '', value: '', summary: '', history: []});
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
    get modelInfo() { return this.state.catalog.models.find(item => item.model === this.state.model); }
    get businessModels() { return this.state.catalog.models.filter(item => !item.screen); }
    get screenModels() { return this.state.catalog.models.filter(item => item.screen); }
    get fields() { return Object.entries(this.modelInfo?.fields || {}).map(([key,item])=>({key,...item})).sort((a,b)=>a.string.localeCompare(b.string)); }
    get customFields() { return Object.entries(this.modelInfo?.custom_fields || {}).map(([key,item])=>({key,...item})); }
    fieldLabel(key) { return this.modelInfo?.fields[key]?.string || key; }
    download(filename, content, type) {
        const url = URL.createObjectURL(new Blob([content], {type}));
        const link = document.createElement('a'); link.href = url; link.download = filename; link.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
    }
}

export class JakhReportBuilder extends BuilderBase {
    static template = 'jakh_designer.ReportBuilder';
    async load() {
        return this.run(async()=>{
            this.state.catalog = await this.orm.call('jakh.designer.report','get_report_catalog',[]);
            this.state.model = this.wantedModel();
            this.state.company = String(this.state.catalog.companies[0]?.id || ''); this.newReport();
        });
    }
    newReport() {
        this.state.reportId = false; this.state.version = false; this.state.selectedId = '';
        // Start from the record's title: name on business forms, x_name on custom screens.
        const title = ['name', 'x_name'].find(key => this.fields.some(item => item.key === key));
        this.state.name = ''; this.state.filters = []; this.state.columns = title ? [title] : [];
        this.state.groupBy = ''; this.state.result = null; this.state.dirty = true;
    }
    chooseReport() {
        const report = this.state.catalog.reports.find(item => item.id === Number(this.state.selectedId));
        if (!report) return;
        this.state.model = report.model; this.state.company = String(report.company_id); this.state.name = report.name;
        this.state.reportId = report.id; this.state.version = report.version;
        this.state.columns = [...report.spec.columns]; this.state.filters = report.spec.filters.map(item=>({...item}));
        this.state.groupBy = report.spec.group_by; this.state.order = report.spec.order;
        this.state.result = null; this.state.dirty = false;
    }
    toggleColumn(key) {
        const index = this.state.columns.indexOf(key);
        if (index < 0) this.state.columns.push(key); else this.state.columns.splice(index,1);
        if (!this.state.columns.includes(this.state.groupBy)) this.state.groupBy = '';
        this.state.dirty = true;
    }
    moveColumn(index, delta) {
        if(index+delta < 0 || index+delta >= this.state.columns.length) return;
        this.state.columns.splice(index+delta,0,this.state.columns.splice(index,1)[0]); this.state.dirty = true;
    }
    addFilter() { this.state.filters.push({field:this.state.columns[0] || this.fields[0]?.key || '',operator:'=',value:''}); this.state.dirty=true; }
    async save() {
        return this.run(async()=>{
            const spec = {columns:[...this.state.columns],group_by:this.state.groupBy,filters:this.state.filters.map(item=>({...item})),order:this.state.order};
            const result = await this.orm.call('jakh.designer.report','save_report',[this.state.name,this.state.model,Number(this.state.company),spec,this.state.reportId,this.state.version]);
            this.state.reportId=result.id; this.state.version=result.version; this.state.dirty=false;
            this.state.catalog = await this.orm.call('jakh.designer.report','get_report_catalog',[]);
            this.state.selectedId=String(result.id); this.state.message=_t('Report definition saved.');
        });
    }
    async preview() { return this.run(async()=>{this.state.result=await this.orm.call('jakh.designer.report','get_report_data',[this.state.reportId,200]);}); }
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
    get groups() {
        const data=this.state.result; if(!data) return [];
        if(!data.group_by) return [{name:'',rows:data.rows}];
        const groups=new Map();
        for(const row of data.rows){const key=row._display[data.group_by] ?? '';if(!groups.has(key))groups.set(key,[]);groups.get(key).push(row);}
        return Array.from(groups,([name,rows])=>({name,rows}));
    }
}

export class JakhAutomationBuilder extends BuilderBase {
    static template = 'jakh_designer.AutomationBuilder';
    async load() {
        return this.run(async()=>{
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
            this.state.model=this.wantedModel();
            this.state.company=String(this.state.catalog.companies[0]?.id || '');
        });
    }
    async save() {
        return this.run(async()=>{
            let value=this.state.value;
            const kind=this.modelInfo?.custom_fields[this.state.updateField]?.type;
            if(this.state.actionKind === 'custom_field' && kind === 'boolean') {
                try { value = parseBooleanInput(value); }
                catch { throw new Error(_t('Enter true or false for a checkbox field.')); }
            }
            const spec={trigger:this.state.trigger,watch_field:this.state.watchField,action:this.state.actionKind,field:this.state.updateField,value,summary:this.state.summary};
            await this.orm.call('jakh.designer.automation','save_rule',[this.state.name,this.state.model,Number(this.state.company),spec]);
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
            this.state.name=''; this.state.message=_t('Rule saved disabled. Review it, then enable it explicitly.');
        });
    }
    get readOnlyScreen() { return Boolean(this.modelInfo?.screen && !this.modelInfo.can_act); }
    ruleModel(rule) { return this.state.catalog.models.find(item => item.model === rule.model)?.label || rule.model; }
    ruleCompany(rule) { return this.state.catalog.companies.find(item => item.id === rule.company_id)?.name || _t('Company unavailable'); }
    ruleField(rule, key) { return this.state.catalog.models.find(item => item.model === rule.model)?.fields[key]?.string || key; }
    ruleTrigger(rule) {
        return {created:_t('Record created after enabling'),changed:_t('Selected field changes'),date:_t('Selected date is due')}[rule.spec.trigger] || rule.spec.trigger;
    }
    ruleAction(rule) { return rule.spec.action === 'activity' ? _t('Schedule a to-do for me') : _t('Update a custom field'); }
    ruleValue(rule) {
        if(typeof rule.spec.value === 'boolean')return rule.spec.value ? _t('Yes') : _t('No');
        return rule.spec.value === null || rule.spec.value === '' ? _t('Empty value') : rule.spec.value.toString();
    }
    async enable(rule) {
        return this.run(async()=>{
            await this.orm.call('jakh.designer.automation','set_enabled',[rule.id,!rule.enabled]);
            this.state.catalog=await this.orm.call('jakh.designer.automation','get_automation_catalog',[]);
        });
    }
    async execute(rule) {
        return this.run(async()=>{
            const result=await this.orm.call('jakh.designer.automation','run_rule_now',[rule.id]);
            this.state.message=result.last_error || _t('Rule checked. Open history to review deliveries.');
        });
    }
    async history(rule) { return this.run(async()=>{this.state.history=await this.orm.call('jakh.designer.automation','get_rule_history',[rule.id]);}); }
}

registry.category('actions').add('jakh_report_builder',JakhReportBuilder);
registry.category('actions').add('jakh_automation_builder',JakhAutomationBuilder);
