"""Empty business views must represent actual records, not generated examples."""
from odoo import api, models


# Fill gaps in native search views only for models and unchanged labels found in QA.
_ARABIC_SEARCH_LABELS = {
    'Acquired': ('تاريخ الاقتناء', ('jakh.fixed.asset',)),
    'Acquired (month)': ('الاقتناء (الشهر)', ('jakh.fixed.asset',)),
    'Action Required': ('مطلوب إجراء', ('hr.expense',)),
    'Active': ('نشط', ('jakh.bank.guarantee', 'spreadsheet.dashboard.share')),
    'Active Employees': ('الموظفون النشطون', ('hr.leave.allocation', 'hr.version')),
    'Approved': ('معتمد', ('maintenance.request',)),
    'Archived Employees': ('الموظفون المؤرشفون', ('hr.leave.allocation',)),
    'Cash In': ('النقد الوارد', ('account.bank.statement.line',)),
    'Cash Out': ('النقد الصادر', ('account.bank.statement.line',)),
    'Category': ('الفئة', ('account.analytic.line',)),
    'Changes Requested': ('تعديلات مطلوبة', ('maintenance.request',)),
    'Contract End': ('نهاية العقد', ('hr.employee',)),
    'Contract Start': ('بداية العقد', ('hr.employee',)),
    'Date': ('التاريخ', ('jakh.landed.cost',)),
    'Document': ('المستند', ('jakh.document.renewal',)),
    'Draft': ('مسودة', ('calendar.event', 'hr.attendance', 'jakh.cost.allocation', 'jakh.fixed.asset', 'jakh.landed.cost', 'jakh.site.diary', 'jakh.site.receipt')),
    'Exclude Refused': ('استبعاد المرفوض', ('hr.leave.report.calendar',)),
    'Expenses to post': ('مصروفات للترحيل', ('account.move',)),
    'Expiration Date': ('تاريخ انتهاء الصلاحية', ('fleet.vehicle.log.contract',)),
    'Fixed-term Contract': ('عقد محدد المدة', ('hr.employee',)),
    'Give Salary': ('التعويض بأجر', ('hr.time.rule',)),
    'Give Time': ('التعويض بوقت', ('hr.time.rule',)),
    'High': ('مرتفع', ('project.task', 'report.project.task.user')),
    'Holiday Rate': ('معدل العطلات', ('hr.time.rule',)),
    'In Contract': ('بعقد ساري المفعول', ('hr.leave',)),
    'Inactive': ('غير نشط', ('spreadsheet.dashboard.share',)),
    'Language': ('اللغة', ('res.users',)),
    'Last 12 Months': ('آخر 12 شهرًا', ('account.bank.statement.line',)),
    'Last 2 Months': ('آخر شهرين', ('hr.leave.attendance.report',)),
    'Low': ('منخفض', ('project.task', 'report.project.task.user')),
    'Machine': ('الآلة', ('jakh.fixed.asset',)),
    'Medium': ('متوسط', ('project.task', 'report.project.task.user')),
    'Mine': ('سجلاتي', ('account.analytic.line',)),
    'Missing Document': ('مستند مفقود', ('hr.leave',)),
    'Missing Hours': ('ساعات ناقصة', ('hr.leave.attendance.report',)),
    'Month': ('الشهر', ('jakh.site.diary',)),
    'My Channels': ('قنواتي', ('discuss.channel',)),
    'My Opportunities': ('فرصي', ('crm.lead',)),
    'My Projects/Tasks': ('مشاريعي ومهامي', ('account.analytic.line', 'timesheets.analysis.report')),
    'My Requests': ('طلباتي', ('mail.activity',)),
    'Non-Linked Talents': ('المواهب غير المرتبطة', ('hr.applicant',)),
    'Not Cancelled': ('غير ملغى', ('sale.order', 'sale.report')),
    'Not Joined': ('لم ينضم', ('discuss.channel',)),
    'Notice Period': ('فترة الإشعار', ('hr.employee',)),
    'Open': ('مفتوح', ('maintenance.request',)),
    'Operation Category': ('فئة العملية', ('stock.picking.type',)),
    'Order Deadline: Last 365 Days': ('الموعد النهائي للطلب خلال آخر 365 يومًا', ('purchase.report',)),
    'Outstanding': ('قائم', ('account.payment',)),
    'Overdue Invoices': ('الفواتير المتأخرة', ('res.partner',)),
    'Overtime Entries': ('قيود العمل الإضافي', ('hr.attendance', 'hr.leave')),
    'Permanent Contract': ('عقد دائم', ('hr.employee',)),
    'Posted': ('مرحّل', ('jakh.landed.cost',)),
    'Present': ('حاضر', ('hr.employee',)),
    'Product': ('المنتج', ('jakh.wbs.budget.line',)),
    'Project': ('المشروع', ('jakh.bank.guarantee', 'jakh.project.correspondence', 'jakh.schedule.activity', 'jakh.site.diary', 'jakh.site.receipt', 'jakh.wbs.budget.line')),
    'Projects with financial activity': ('المشاريع ذات النشاط المالي', ('jakh.project.portfolio.summary',)),
    'Published': ('منشور', ('spreadsheet.dashboard',)),
    'Reimbursement': ('رد المصروفات', ('hr.expense',)),
    'Remaining': ('المتبقي', ('stock.move',)),
    'Return period': ('فترة الإقرار الضريبي', ('jakh.vat.return.summary',)),
    'Rotting': ('راكد', ('project.task',)),
    'Running': ('جارٍ', ('jakh.fixed.asset',)),
    'Salary Rate': ('معدل الأجر', ('hr.time.rule',)),
    'Section': ('القسم', ('spreadsheet.dashboard',)),
    'Section Templates': ('قوالب الأقسام', ('sale.order.template',)),
    'Source Attendances': ('سجلات الحضور الأصلية', ('hr.attendance',)),
    'Source Leaves': ('الإجازات الأصلية', ('hr.leave',)),
    'Status': ('الحالة', ('jakh.fixed.asset', 'jakh.schedule.activity')),
    'Subject to VAT': ('خاضع لضريبة القيمة المضافة', ('res.partner',)),
    'Team Members': ('أعضاء الفريق', ('project.role',)),
    'Time Type': ('نوع الوقت', ('hr.leave.report.calendar', 'resource.calendar.leaves')),
    'To Assign': ('بانتظار الإسناد', ('mail.activity',)),
    'To Confirm': ('بانتظار التأكيد', ('sale.order',)),
    'To Deliver': ('بانتظار التسليم', ('sale.order',)),
    'To Validate': ('بانتظار التحقق', ('hr.attendance',)),
    'Tracked Stock': ('المخزون المتتبّع', ('product.product', 'product.template')),
    'Type': ('النوع', ('sale.order.template',)),
    'Validated': ('تم التحقق', ('hr.attendance',)),
    'Vehicle': ('المركبة', ('maintenance.equipment',)),
    'Withholding': ('الاستقطاع', ('account.tax',)),
    'Work location': ('موقع العمل', ('hr.employee',)),
}


class BusinessViews(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type == 'search' and self.env.lang == 'ar_001':
            for node in arch.iter('filter'):
                fallback = _ARABIC_SEARCH_LABELS.get(node.get('string'))
                if fallback and self._name in fallback[1]:
                    node.set('string', fallback[0])
        if view_type == 'form' and self._name == 'maintenance.request' and self.env.lang == 'ar_001':
            labels = {('user_ids', 'Assignees'): 'المكلّفون', ('schedule_date', 'Planned Date'): 'التاريخ المخطط'}
            for node in arch.iter('field'):
                label = labels.get((node.get('name'), node.get('string')))
                if label:
                    node.set('string', label)
        # Native sample="1" invents visible names/amounts when a query is empty.
        # This applies equally to fresh customers, filtered queues and the demo:
        # real demo fixtures live in the database and need no placeholder rows.
        for node in arch.iter():
            if node.tag in ('kanban', 'list', 'graph', 'pivot', 'cohort') and 'sample' in node.attrib:
                node.set('sample', '0')
        return arch, view
