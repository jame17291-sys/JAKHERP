import { Component, onMounted, onWillStart, proxy, useProps } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { _t } from '@web/core/l10n/translation';
import { standardActionServiceProps } from '@web/webclient/actions/action_plugin';

// The Studio landing page (R44): each tool in one line and what it holds now. It opens from the
// existing Studio menu; the tools keep their own menus.
export const STUDIO_TOOLS = [
    {key: 'forms', action: 'jakh_designer.action_designer', icon: 'fa-pencil-square-o', title: _t('Form Designer'),
     line: _t('Add fields to a business form: in its own tabs, inside an original tab or next to an original field, with conditions, help and defaults; rename or hide original fields a business rule does not need.')},
    {key: 'screens', action: 'jakh_designer.action_screen_builder', icon: 'fa-th-list', title: _t('Screen Builder'),
     line: _t('Make a new kind of record, such as toolbox talks or site visitors, with its own menu, list, cards, statuses, numbers and access.')},
    {key: 'reports', action: 'jakh_designer.action_report_builder', icon: 'fa-table', title: _t('Report Builder'),
     line: _t('Choose columns and filters over the records you may read, then preview, export to Excel or print.')},
    {key: 'rules', action: 'jakh_designer.action_automation_builder', icon: 'fa-bolt', title: _t('Automation Builder'),
     line: _t('Schedule your own to-dos or fill in a custom field when a record is created, changed or due.')},
];

export class JakhStudioHome extends Component {
    static template = 'jakh_designer.StudioHome';
    props = useProps(standardActionServiceProps);
    state = proxy({ overview: null, error: '' });

    setup() {
        this.orm = useService('orm');
        this.action = useService('action');
        this.menu = useService('menu');
        onWillStart(async () => {
            try { this.state.overview = await this.orm.call('jakh.designer.design', 'studio_overview', []); }
            catch (error) { this.state.error = error.data?.message || error.message || _t('The operation could not be completed.'); }
        });
        // Like an area page: the Studio menu stays the current app.
        onMounted(() => {
            const area = this.menu.getAll().find((menu) => menu.xmlid === 'jakh_designer.menu_area_studio');
            if (area && this.menu.getCurrentApp()?.id !== area.id && this.menu.setCurrentMenu) { this.menu.setCurrentMenu(area); }
        });
    }
    get tools() { return STUDIO_TOOLS; }
    count(key) { return this.state.overview?.[key]; }
    open(tool) { return this.action.doAction(tool.action); }
}

registry.category('actions').add('jakh_studio_home', JakhStudioHome);
