import { Component, onWillStart, onWillUpdateProps, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { standardWidgetProps } from '@web/views/widgets/standard_widget_props';

/** "Automation history" on a record's form (R44): what each automation rule did on this record. Shows nothing
 * when no rule acted on it. Anyone who may read the record sees it. */
export class JakhAutomationHistory extends Component {
    static template = 'jakh_designer.AutomationHistory';
    props = useProps(standardWidgetProps);

    setup() {
        this.orm = useService('orm');
        this.state = proxy({rows: [], key: ''});
        onWillStart(() => this.load(this.props.record));
        onWillUpdateProps((next) => this.load(next.record));
    }

    async load(record) {
        const key = record?.resId ? `${record.resModel},${record.resId}` : '';
        if (key === this.state.key) { return; }
        this.state.key = key;
        if (!key) { this.state.rows = []; return; }
        try {
            this.state.rows = await this.orm.call('jakh.designer.automation', 'get_record_history', [record.resModel, record.resId]);
        } catch {
            this.state.rows = [];
        }
    }
}

registry.category('view_widgets').add('jakh_automation_history', {component: JakhAutomationHistory});
