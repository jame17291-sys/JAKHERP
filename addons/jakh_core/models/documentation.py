"""Read-only knowledge library and native, permission-scoped interface reference.

No business records, defaults, configuration values or executable action contexts
are read. View/schema discovery uses the caller's model/field access. Only action
metadata is elevated, after its menu has passed native workspace visibility.
"""
from functools import lru_cache
import json
from pathlib import Path

from lxml import etree

from odoo import api, models
from odoo.tools import html2plaintext
from odoo.exceptions import AccessError, UserError


@lru_cache(maxsize=1)
def handbook():
    return json.loads((Path(__file__).resolve().parents[1] / 'data/documentation/handbook.json').read_text())


@lru_cache(maxsize=1)
def pictures():
    """Screen pictures of each article, written by scripts/build_walkthrough.py from the sample company."""
    return json.loads((Path(__file__).resolve().parents[1] / 'static/documentation/pictures.json').read_text())


@lru_cache(maxsize=1)
def tasks():
    """Step-by-step guides, written by scripts/build_walkthrough.py from docs/walkthrough/tasks and the captured screens."""
    return json.loads((Path(__file__).resolve().parents[1] / 'data/documentation/tasks.json').read_text())


@lru_cache(maxsize=1)
def roles():
    """The habits that matter for each designation, by the code of its access preset."""
    return {row['code']: row for row in json.loads((Path(__file__).resolve().parents[1] / 'data/documentation/roles.json').read_text())}


MANUAL = Path(__file__).resolve().parents[1] / 'data/documentation/manual'
MEDIA = '/jakh_core/static/documentation/manual/'


@lru_cache(maxsize=1)
def manual():
    """One page for each screen: titles, places and purposes. Written by scripts/build_manual.py."""
    return {row['key']: row for row in json.loads((MANUAL / 'index.json').read_text())}


@lru_cache(maxsize=4)
def manual_pages(name):
    """The full pages of one area. Only an area that somebody reads is kept in memory."""
    return json.loads((MANUAL / (name + '.json')).read_text())


def localized(value, lang):
    return value.get('ar' if (lang or '').startswith('ar') else 'en', value.get('en', ''))


# An article stands in the contents where most of its screens are. These four explain something else than the screens that lead to them.
HOMES = {'access': 'jakh_core.menu_administration', 'reference': 'jakh_core.menu_construction',
         'project-overview': 'jakh_core.menu_area_projects', 'pdf-estimate-evidence': 'jakh_core.menu_area_sales'}
LABELS = {
 'title': ('Documentation', 'الوثائق'),
 'subtitle': ('Workflows, screen reference and answers for every area of JAKH ERP.', 'مسارات العمل ومرجع الشاشات والإجابات لكل مجالات نظام JAKH.'),
 'search': ('Search topics, screens, tabs and field labels', 'ابحث في الموضوعات والشاشات والتبويبات والحقول'),
 'guides': ('Step-by-step guides', 'أدلة خطوة بخطوة'),
 'contents': ('Contents', 'المحتويات'), 'onPage': ('On this page', 'في هذه الصفحة'), 'home': ('Start', 'البداية'),
 'whoSees': ('Who has this screen', 'من لديه هذه الشاشة'), 'whenUse': ('When to use it', 'متى تستخدمها'), 'firstTime': ('Set it up the first time', 'الإعداد لأول مرة'),
 'stepByStep': ('Step by step', 'خطوة بخطوة'), 'watch': ('Watch how it works', 'شاهد طريقة العمل'),
 'clipNote': ('A short clip without sound. The steps are written below it.', 'مقطع قصير بلا صوت، وخطواته مكتوبة أسفله.'),
 'fieldTable': ('Every field explained', 'شرح كل حقل'), 'buttonTable': ('What each button does', 'وظيفة كل زر'),
 'example': ('Worked example', 'مثال عملي'), 'mistakes': ('Common mistakes and how to correct them', 'أخطاء شائعة وكيفية تصحيحها'),
 'words': ('Words explained', 'شرح المصطلحات'), 'relatedPages': ('Related pages', 'صفحات مرتبطة'), 'concepts': ('How it works', 'كيف يعمل'),
 'fullTasks': ('Complete tasks on this screen', 'مهام كاملة على هذه الشاشة'),
 'previous': ('Previous', 'السابق'), 'next': ('Next', 'التالي'), 'close': ('Close', 'إغلاق'), 'enlarge': ('Enlarge the picture', 'تكبير الصورة'),
 'results': ('Search results', 'نتائج البحث'), 'chooseApp': ('Choose an area', 'اختر مجالاً'),
 'pagesCount': ('pages', 'صفحات'), 'tip': ('Tip', 'نصيحة'), 'choicesAre': ('Choices', 'الخيارات'), 'columnsAre': ('Columns', 'الأعمدة'),
 'liveReference': ('Columns, filters and settings of this screen in your workspace', 'أعمدة هذه الشاشة ومرشحاتها وإعداداتها في مساحة عملك'),
 'notWritten': ('The full page of this screen is still being written. Below is its reference, read from the screen itself.', 'ما زالت الصفحة الكاملة لهذه الشاشة قيد الكتابة. وفيما يلي مرجعها مقروءاً من الشاشة نفسها.'),
 'yourGuides': ('Your guides', 'أدلتك'), 'otherGuides': ('Other guides', 'أدلة أخرى'),
 'yourRole': ('What matters in your work', 'المهم في عملك'), 'everyone': ('Everyone', 'الجميع'),
 'when': ('When', 'متى'), 'who': ('Who does this', 'من يقوم بذلك'), 'menu': ('Menu', 'القائمة'),
 'after': ('What happens next', 'ماذا يحدث بعد ذلك'), 'different': ('If something is different', 'إذا اختلف شيء'),
 'notYours': ('This screen is not in your workspace. The guide shows how your colleagues do it.', 'هذه الشاشة ليست ضمن مساحة عملك. يبين الدليل كيف يقوم بها زملاؤك.'),
 'howTo': ('How to do it, step by step', 'كيفية التنفيذ خطوة بخطوة'), 'more': ('More about this area', 'المزيد عن هذا المجال'),
 'articles': ('Knowledge articles', 'مقالات المعرفة'), 'screens': ('Screen reference', 'مرجع الشاشات'),
 'all': ('All areas', 'كل المجالات'), 'open': ('Open screen', 'فتح الشاشة'),
 'purpose': ('What this feature does', 'وظيفة هذه الميزة'), 'steps': ('How to use it', 'كيفية الاستخدام'),
 'pictures': ('Screens', 'الشاشات'),
 'pictureNote': ('The pictures show an invented sample company. Your screens show your own records. Select a picture to enlarge it.', 'تعرض الصور شركة مختلقة للأمثلة، وتعرض شاشاتك سجلاتك أنت. اختر الصورة لتكبيرها.'),
 'checks': ('Checks, permissions and troubleshooting', 'التحقق والصلاحيات واستكشاف المشكلات'),
 'terms': ('Terms and calculations', 'المصطلحات والحسابات'),
 'related': ('Related screens', 'شاشات مرتبطة'), 'workflow': ('Read the workflow', 'اقرأ مسار العمل'),
 'tabs': ('Form tabs and sections', 'تبويبات النموذج وأقسامه'),
 'fields': ('Fields', 'الحقول'), 'field': ('Field', 'الحقل'), 'meaning': ('Meaning and use', 'المعنى والاستخدام'),
 'required': ('Required', 'مطلوب'), 'readonly': ('Read only', 'للقراءة فقط'),
 'conditional': ('May depend on the current record', 'قد يعتمد على السجل الحالي'),
 'buttons': ('Buttons and actions', 'الأزرار والإجراءات'),
 'buttonNote': ('Buttons follow the live form’s state, field values and your permissions. A button listed here may not be available on every record.', 'تتبع الأزرار حالة النموذج وقيمه وصلاحياتك. وقد لا يتاح كل زر في كل سجل.'),
 'columns': ('List columns', 'أعمدة القائمة'), 'filters': ('Search filters and grouping', 'مرشحات البحث والتجميع'),
 'children': ('Pages in this area', 'صفحات هذا المجال'), 'loading': ('Loading the current interface reference…', 'جارٍ تحميل مرجع الواجهة الحالي…'),
 'failed': ('The reference could not be loaded. Retry, or ask your administrator to check this screen.', 'تعذر تحميل المرجع. أعد المحاولة أو اطلب من المسؤول فحص الشاشة.'),
 'retry': ('Try again', 'إعادة المحاولة'), 'empty': ('No matching documentation. Try a shorter phrase or choose another area.', 'لا توجد وثائق مطابقة. جرّب عبارة أقصر أو مجالاً آخر.'),
 'current': ('Current interface', 'الواجهة الحالية'), 'reviewed': ('Workflow content reviewed', 'مراجعة محتوى المسارات'),
 'scope': ('Only screens in your current workspace are listed. Documentation does not grant access to records or actions.', 'تظهر شاشات مساحة عملك الحالية فقط. لا تمنح الوثائق صلاحية للسجلات أو الإجراءات.'),
 'viewNote': ('This reference describes configured screens without reading a business record. Conditional visibility, required values and editability are determined by the actual record.', 'يصف المرجع الشاشات المهيأة دون قراءة سجل أعمال. ويحدد السجل الفعلي الظهور المشروط والإلزام وإمكانية التعديل.'),
 'clientNote': ('This page uses a dashboard, workspace or client interface rather than an ordinary record form. Read its workflow and follow the related pages below.', 'تستخدم الصفحة لوحة أو مساحة عمل بدلاً من نموذج سجل عادي. اقرأ مسارها واتبع الصفحات المرتبطة أدناه.'),
 'reportReference': ('Report purpose, measures and outputs', 'غرض التقرير ومقاييسه ومخرجاته'),
 'views': ('Available views', 'العروض المتاحة'),
 'general': ('Main form', 'النموذج الرئيسي'), 'lines': ('Line items', 'البنود'),
 'options': ('Available choices', 'الخيارات المتاحة'), 'form': ('Form', 'نموذج'),
}


FIELD_NOTES = {
 'name': ('The record title or internal document number. Keep generated identities unchanged; a protected source is revised through its workflow.', 'عنوان السجل أو رقمه الداخلي. حافظ على الهوية المولدة وعدّل المصدر المحمي عبر مساره.'),
 'company_id': ('The legal company that owns this record. It must agree with related documents and your allowed company scope.', 'الشركة المالكة للسجل؛ ويجب توافقها مع المستندات المرتبطة ونطاق شركاتك المسموح.'),
 'project_id': ('The project this document belongs to. Project scope controls access and reporting; selecting it alone does not post cost.', 'المشروع المرتبط بالمستند. يضبط نطاقه الصلاحية والتقارير، ولا يرحّل اختياره تكلفة تلقائياً.'),
 'wbs_id': ('The work package charged or measured by this document. Use the correct released line and review its budget and scope before submission.', 'حزمة العمل التي يقيسها المستند أو يحمّلها. اختر البند الصادر الصحيح وراجع ميزانيته ونطاقه قبل التقديم.'),
 'contract_id': ('The governing project contract. Its awarded scope, financial terms and review rules apply to the linked document.', 'عقد المشروع الحاكم؛ وتنطبق شروطه ونطاقه المُرسى وقواعد مراجعته على المستند.'),
 'contract_line_id': ('The specific awarded BOQ item. Quantities and location references must match the item rather than a similarly named work package.', 'بند جدول الكميات المُرسى المحدد. طابق الكميات والموقع معه لا مع حزمة عمل مشابهة الاسم.'),
 'cost_code_id': ('The reviewed work/cost classification used for estimating and analysis. A cost code is not a separate approved spending allowance.', 'تصنيف العمل والتكلفة المستخدم للتقدير والتحليل، وليس مخصص إنفاق معتمداً مستقلاً.'),
 'discipline_id': ('The trade or technical discipline. Where consultant access is restricted by discipline, this context helps determine the permitted review scope.', 'التخصص الفني أو التجاري؛ ويساعد في تحديد نطاق المراجعة عند تقييد صلاحيات الاستشاري بالتخصص.'),
 'source_reference': ('An auditable reference back to the originating evidence or source. Keep it stable; changing a reference must not duplicate an existing fact.', 'مرجع قابل للتدقيق إلى الأصل أو الدليل. حافظ عليه ثابتاً ولا تستخدم تغييره لتكرار حقيقة موجودة.'),
 'external_id': ('The source system’s identity for this event/fact. It participates in duplicate protection and must not be changed to replay an accepted source.', 'هوية الحدث أو الحقيقة في النظام المصدر. تُستخدم لمنع التكرار ولا تُغيّر لإعادة مصدر مقبول.'),
 'state': ('The current workflow stage. Use the document’s permitted actions; a status label does not by itself prove invoicing, posting or payment.', 'مرحلة المسار الحالية. استخدم الإجراءات المسموحة؛ ولا تثبت الحالة وحدها الفوترة أو الترحيل أو الدفع.'),
 'currency_id': ('The currency used for the document’s monetary values. Company-currency reporting and foreign-currency document totals must be compared on the correct basis.', 'عملة قيم المستند. قارن إجماليات العملة الأجنبية وتقارير عملة الشركة بالأساس الصحيح.'),
 'uom_id': ('The quantity unit. Rates, stock quantities and measurements must use compatible units; hours, days, physical units and currency are different measures.', 'وحدة الكمية. يجب توافق وحدات الأسعار والمخزون والقياس؛ فالساعات والأيام والوحدات والنقد مقاييس مختلفة.'),
 'quantity': ('The quantity in this line’s unit. Check whether the workflow expects a period quantity or a cumulative quantity, and respect source/remaining-quantity limits.', 'الكمية بوحدة البند. تحقق هل المطلوب كمية فترة أم تراكمية، واحترم حدود المصدر والمتبقي.'),
 'employee_id': ('The employee concerned by this record. Personal training, expenses and employee requests depend on the employee’s linked user and company.', 'الموظف المعني بالسجل. تعتمد الصفحات الشخصية للتدريب والمصروفات والطلبات على مستخدمه المرتبط وشركته.'),
 'required_date': ('When the site needs the goods or equipment. This is a planning requirement, separate from a confirmed supplier promise and actual receipt.', 'موعد احتياج الموقع للمواد أو المعدات، وهو مستقل عن وعد المورد المؤكد والاستلام الفعلي.'),
 'expected_date': ('The planned date of the expected event or cash movement. Review the supporting basis; an expected date is not evidence the event occurred.', 'الموعد المخطط للحدث أو الحركة النقدية. راجع أساسه؛ فالتوقع ليس دليلاً على وقوع الحدث.'),
 'attachment_ids': ('Files supporting the document. Check that they belong to this source; uploading a file does not approve it, and submitted evidence may become immutable.', 'ملفات تؤيد المستند. تحقق من ارتباطها بالمصدر؛ فالرفع لا يعتمدها وقد تُثبت الأدلة بعد التقديم.'),
 'journal_id': ('The accounting journal used by this workflow. Check company and the required sales, purchase, bank or general journal type before approval.', 'اليومية المحاسبية للمسار. تحقق من الشركة ومن النوع المطلوب للبيع أو الشراء أو البنك أو اليومية العامة قبل الاعتماد.'),
 'retention_percent': ('The percentage of eligible certified gross withheld as retention under the reviewed agreement. It is not a discount or advance recovery.', 'نسبة الإجمالي المؤهل المعتمد التي تُحجز كمحتجز وفق الاتفاق المُراجع، وليست خصماً أو استرداد مقدّم.'),
 'retention_cap': ('The maximum cumulative retention in the document currency. A positive cap is required when this contract uses retention.', 'الحد الأعلى للمحتجز التراكمي بعملة المستند. يلزم سقف موجب عند تطبيق المحتجز في هذا العقد.'),
 'retention_account_id': ('The approved control account used for withheld retention. This is separate from the invoice payment-term receivable/payable account.', 'حساب التحكم المعتمد للمحتجز المحجوز، وهو مستقل عن حساب ذمم شروط دفع الفاتورة.'),
 'advance_account_id': ('The approved control account used for advances and their recovery. Review it with the contract terms rather than using the ordinary income or payment-term account.', 'حساب التحكم المعتمد للمقدّم واسترداده. راجعه وفق شروط العقد ولا تستبدله بحساب الدخل أو ذمم الدفع المعتاد.'),
 'income_account_id': ('The company income account for certified gross revenue on the generated invoice. Approval of the source document and posting the invoice remain separate.', 'حساب دخل الشركة لإجمالي الإيراد المعتمد في الفاتورة الناتجة. ويبقى اعتماد المصدر منفصلاً عن ترحيل الفاتورة.'),
 'deduction_account_id': ('The reviewed control account for documented other deductions on a certificate invoice. Deductions also need their reason and applicable tax treatment.', 'حساب التحكم المُراجع للاستقطاعات الأخرى الموثقة في فاتورة المستخلص، مع السبب والمعالجة الضريبية المنطبقة.'),
 'retention_tax_ids': ('The reviewed sales-tax treatment applied to the retention deduction line. It can differ from the gross-work line; confirm Finance’s configured policy.', 'معالجة ضريبة المبيعات المُراجعة لبند حجز المحتجز، وقد تختلف عن بند إجمالي الأعمال وفق سياسة المالية.'),
 'recovery_tax_ids': ('The reviewed tax treatment of the advance-recovery deduction line, separate from the original advance and gross-work tax lines.', 'المعالجة الضريبية المُراجعة لبند استرداد المقدّم، مستقلة عن ضريبة المقدّم الأصلي وإجمالي الأعمال.'),
 'deduction_tax_ids': ('The reviewed tax treatment of other documented deductions. A tax choice is configuration, not statutory acceptance.', 'المعالجة الضريبية المُراجعة للاستقطاعات الأخرى الموثقة. اختيار الضريبة إعداد وليس قبولاً قانونياً.'),
 'jakh.project.contract.original_contract_value': ('Sum of the original contract BOQ quantities multiplied by their unit selling prices, before eligible approved owner variations.', 'مجموع كميات جدول العقد الأصلي مضروبة في أسعار بيعها قبل تغييرات المالك المعتمدة المؤهلة.'),
 'jakh.project.contract.current_contract_value': ('Original contract value plus approved or fully certified owner variation amounts, including the signed effect of additions/omissions. This is not posted billing or collected cash.', 'قيمة العقد الأصلية مضافاً إليها تغييرات المالك المعتمدة أو المعتمدة بالكامل، بأثر الإضافة أو الحذف. وليست مفوترات مرحّلة أو نقداً محصّلاً.'),
 'jakh.project.contract.recovery_percent': ('Advance recovery rate applied to eligible period measurement under the contract’s start/complete thresholds and remaining recoverable advance. It is not an extra retention rate.', 'معدل استرداد المقدّم من قياس الفترة المؤهل وفق حدود البدء والإكمال والمتبقي القابل للاسترداد، وليس محتجزاً إضافياً.'),
 'jakh.payment.certificate.cumulative_gross': ('Gross measured value to the current certificate, including its eligible original and variation measurement, before retention, advance recovery and other deductions.', 'إجمالي القياس التراكمي للمستخلص، بما فيه الأصل والتغييرات المؤهلة، قبل المحتجز واسترداد المقدّم والاستقطاعات.'),
 'jakh.payment.certificate.previous_gross': ('Previously approved eligible gross against this same contract. It is deducted from cumulative gross to calculate the new period’s measurement.', 'الإجمالي السابق المعتمد المؤهل للعقد نفسه، ويُخصم من التراكمي لحساب قياس الفترة الجديدة.'),
 'jakh.payment.certificate.period_gross': ('Current cumulative gross minus relevant previously approved gross. This is the new gross measured in this certificate period.', 'التراكمي الحالي ناقص الإجمالي السابق المعتمد المنطبق، وهو إجمالي القياس الجديد في الفترة.'),
 'jakh.payment.certificate.retention_amount': ('The current certificate’s calculated retention, limited by the reviewed percentage, cap and retention already withheld.', 'المحتجز المحسوب للمستخلص الحالي وفق النسبة والسقف والمحتجز المحجوز سابقاً.'),
 'jakh.payment.certificate.recovery_amount': ('The current certificate’s advance deduction after the applicable threshold, rate, remaining advance and gross-available limits are checked.', 'خصم المقدّم في المستخلص الحالي بعد مراعاة الحد والنسبة والمتبقي وحدود الإجمالي المتاح.'),
 'jakh.payment.certificate.net_before_tax': ('Period gross less retention, advance recovery and documented other deductions, before the invoice’s tax calculation.', 'إجمالي الفترة ناقص المحتجز واسترداد المقدّم والاستقطاعات الموثقة، قبل حساب ضريبة الفاتورة.'),
 'jakh.wbs.budget_amount': ('The original WBS cost-budget baseline. Released changes go through approved revisions; do not confuse this with selling value or a forecast.', 'أساس ميزانية التكلفة الأصلي للبند. تمر تغييرات الصادر بمراجعات معتمدة، ولا يُخلط بقيمة البيع أو التوقع.'),
 'jakh.project.budget.revision.proposed_budget': ('The proposed new total budget for this WBS, not just the change amount. Approval calculates the difference from the reviewed existing budget.', 'إجمالي الميزانية الجديدة المقترحة للبند وليس مقدار الزيادة فقط. يحسب الاعتماد الفرق عن الميزانية القائمة المُراجعة.'),
 'jakh.equipment.meter.reading.hours': ('The cumulative hours shown on the physical meter at the reading date, not the hours worked during one diary shift.', 'إجمالي ساعات العداد الفعلي بتاريخ القراءة، وليس ساعات العمل في وردية يومية واحدة.'),
 'jakh.payment.certificate.line.cumulative_quantity': ('Total measured quantity to this certificate’s date. The period measurement is obtained after the relevant earlier certified quantity is deducted.', 'إجمالي القياس حتى تاريخ المستخلص. تُحسب كمية الفترة بعد خصم القياس السابق المعتمد المنطبق.'),
}


class Documentation(models.AbstractModel):
    _name = 'jakh.documentation'
    _description = 'JAKH documentation and screen reference'

    def _require_internal(self):
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(self.env._('Documentation is available to internal users only.'))

    def _label(self, key):
        en, ar = LABELS[key]
        return ar if (self.env.lang or '').startswith('ar') else en

    def _articles(self):
        return [dict(key=row['key'], title=localized(row['title'], self.env.lang),
                     models=row['models'], **{key: localized(row[key], self.env.lang)
                     for key in ('purpose', 'steps', 'checks', 'terms')}) for row in handbook()['articles']]

    def _guides(self, menus):
        """Every guide whose module is installed; the ones of the user's own designation are marked."""
        side = 'ar' if (self.env.lang or '').startswith('ar') else 'en'
        own = self._own_designation()
        visible, out = {row.get('xmlid'): key for key, row in menus.items()}, []
        for row in tasks():
            if not self.env.ref(row['menu'], raise_if_not_found=False):
                continue
            screen = visible.get(row['menu'], False)
            out.append(dict(row[side], key=row['key'], area=row['area'], article=row['topic'], screen=screen,
                            mine=bool(screen and {own, 'everyone'} & set(row['roles'])),
                            who=[self._label('everyone') if code == 'everyone' else localized(roles()[code]['name'], self.env.lang) for code in row['roles']],
                            shots=[dict(shot, picture='/jakh_core/static/documentation/guides/' + shot['picture']) for shot in row[side]['shots']]))
        role = roles().get(own)
        return {'guides': out, 'role': {'name': localized(role['name'], self.env.lang), 'habits': role[side]} if role else False}

    def _own_designation(self):
        user = self.env.user
        return user.sudo().jakh_access_preset_id.code or ('administrator' if user.has_group('base.group_system') else '')

    def _pages(self, menus):
        """The manual: every page whose module is installed, and the menu that opens its screen for this user."""
        side = 'ar' if (self.env.lang or '').startswith('ar') else 'en'
        visible, out = {row.get('xmlid'): key for key, row in menus.items()}, []
        for row in manual().values():
            if self.env.ref(row['menus'][0], raise_if_not_found=False):
                out.append(dict(row[side], key=row['key'], article=row['article'],
                                screens=[visible[menu] for menu in row['menus'] if menu in visible]))
        return out

    @api.model
    def get_page(self, key):
        """One page of the manual in the language of the user. It holds texts and pictures of the sample company only."""
        self._require_internal()
        known = manual().get(key) if isinstance(key, str) else None
        if not known or not self.env.ref(known['menus'][0], raise_if_not_found=False):
            raise UserError(self.env._('This page does not exist.'))
        side = 'ar' if (self.env.lang or '').startswith('ar') else 'en'
        row = manual_pages(known['file'])[key]
        page = dict(row[side], key=key, tasks=row['tasks'], related=row['related'], article=row['article'],
                    who=[localized(roles()[code]['name'], self.env.lang) for code in row['who'] if code in roles()],
                    shots=[dict(shot, picture=MEDIA + shot['picture']) for shot in row[side]['shots']])
        if page.get('clip'):
            page['clip'] = dict(page['clip'], video=MEDIA + page['clip']['video'], poster=MEDIA + page['clip']['poster'])
        return page

    def _menus(self):
        self._require_internal()
        return {key: row for key, row in self.env['ir.ui.menu'].load_menus(False).items() if type(key) is int}

    def _side_bar(self, menus):
        """The menus in the order of the side bar."""
        found, waiting = {}, list(self.env['ir.ui.menu'].load_menus(False).get('root', {}).get('children', []))
        while waiting:
            key = waiting.pop(0)
            if key in menus and key not in found:
                found[key] = True
                waiting = list(menus[key].get('children', [])) + waiting
        return [*found, *(key for key in menus if key not in found)]

    def _topic(self, model, menu, menus):
        for row in handbook()['articles']:
            if model in row['models']:
                return row['key']
        prefixes = [('stock.', 'stores'), ('product.', 'products'), ('uom.', 'products'), ('sale.', 'sales'),
                    ('quotation.', 'sales'), ('purchase.', 'procurement'), ('fleet.', 'maintenance'),
                    ('maintenance.', 'maintenance'), ('hr.expense', 'expenses'), ('hr.', 'people'),
                    ('account.', 'accounting'), ('survey.', 'training'), ('crm.', 'crm'),
                    ('calendar.', 'communication'), ('discuss.', 'communication'), ('mail.', 'communication'),
                    ('ir.', 'settings'), ('res.', 'access'), ('jakh.meeting.', 'communication'), ('jakh.hire.', 'hire')]
        for prefix, topic in prefixes:
            if model.startswith(prefix):
                return topic
        root = menus.get(menu.get('app_id'), menu).get('xmlid', '')
        for prefix, topic in [('mail.', 'communication'), ('calendar.', 'communication'), ('account.', 'accounting'), ('hr_', 'people'), ('spreadsheet_', 'reports'), ('project_todo.', 'workspace')]:
            if root.startswith(prefix):
                return topic
        areas = [('plant', 'plant'), ('subcontract', 'subcontracts'), ('procurement', 'procurement'),
                 ('stores', 'stores'), ('commercial', 'contract'), ('contract_administration', 'portal'),
                 ('assurance', 'quality'), ('projects', 'projects'), ('estimates', 'estimate'),
                 ('reports', 'reports'), ('studio', 'studio'), ('administration', 'settings'), ('construction', 'workspace')]
        return next((topic for key, topic in areas if key in root), 'reference')

    @api.model
    def get_index(self):
        menus = self._menus()
        parents = {child: key for key, row in menus.items() for child in row.get('children', [])}
        def names(key):
            found, seen = [], set()
            while key in menus and key not in seen:
                seen.add(key); found.append(menus[key]['name']); key = parents.get(key)
            return found[::-1]
        ids = {row['action_id'] for row in menus.values() if row.get('action_model') == 'ir.actions.act_window'}
        actions = {row.id: row for row in self.env['ir.actions.act_window'].sudo().browse(sorted(ids)).exists()}
        field_terms, tab_terms, screens = {}, {}, []
        for ident in self._side_bar(menus):
            menu = menus[ident]
            action = actions.get(menu.get('action_id')) if menu.get('action_model') == 'ir.actions.act_window' else None
            model = action.res_model if action else ''
            if model and (model not in self.env or not self.env[model].has_access('read')):
                continue
            if model not in field_terms:
                field_terms[model] = ''
                if model:
                    # Human metadata only; no defaults, values or privileged fields.
                    metadata = self.env[model].fields_get(attributes=['string', 'help'])
                    field_terms[model] = ' '.join(str(v.get('string', '')) + ' ' + str(v.get('help') or '') for v in metadata.values())
            tabs = ''
            if action:
                form_id = next((view_id for view_id, kind in action.views if kind == 'form'), None)
                if form_id is not None:
                    cache_key = (model, form_id)
                    if cache_key not in tab_terms:
                        try:
                            view = self.env[model].get_view(view_id=form_id or None, view_type='form')
                            described = self._describe_arch(self.env[model], view['arch'])
                            tab_terms[cache_key] = ' '.join(tab['title'] + ' ' + ' '.join(field['section'] for field in tab['fields']) for tab in described['tabs'])
                        except (AccessError, UserError, ValueError, etree.XMLSyntaxError):
                            tab_terms[cache_key] = ''
                    tabs = tab_terms[cache_key]
            screens.append({'id': ident, 'title': menu['name'], 'path': ' / '.join(names(ident)), 'names': names(ident), 'area_id': menu.get('app_id') or ident,
                'area': menus.get(menu.get('app_id'), menu)['name'], 'article': self._topic(model, menu, menus),
                'has_action': bool(menu.get('action_id')), 'keywords': field_terms[model] + ' ' + tabs})
        side = 'ar' if (self.env.lang or '').startswith('ar') else 'en'
        articles = [dict(row, pictures=[{'src': '/jakh_core/static/documentation/%s-%s.webp' % (item['name'], side), 'phone': item['phone'],
                                         'caption': localized(item['caption'], self.env.lang)} for item in pictures().get(row['key'], [])])
                    for row in self._articles()]
        named = {row.get('xmlid'): row['name'] for row in menus.values()}
        for row in articles:
            row['home'] = named.get(HOMES.get(row['key']), '')
        return {'articles': articles, 'screens': screens, 'pages': self._pages(menus), **self._guides(menus),
                'labels': {key: self._label(key) for key in LABELS}, 'reviewed_on': handbook()['reviewed_on']}

    def _field_reference(self, Model, name, node, location):
        meta = Model.fields_get([name], attributes=['string', 'help', 'type', 'required', 'readonly', 'selection', 'relation']).get(name)
        if not meta:
            return None
        kind = meta['type']
        help_text = str(meta.get('help') or '').strip()
        note = FIELD_NOTES.get(Model._name + '.' + name) or FIELD_NOTES.get(name)
        if not help_text and note:
            help_text = note[1] if (self.env.lang or '').startswith('ar') else note[0]
        if not help_text:
            descriptions = {
                'char': ('Enter the identifying text or reference shown by this label.', 'أدخل النص أو المرجع الذي تحدده التسمية.'),
                'text': ('Record the explanation or supporting detail for this part of the document.', 'سجّل الشرح أو التفاصيل المؤيدة لهذا الجزء من المستند.'),
                'html': ('Read or maintain the formatted content for this section, when editing is allowed.', 'اقرأ أو حدّث محتوى القسم المنسق عند السماح بالتحرير.'),
                'boolean': ('A yes/no option. Its effect follows the workflow and any help shown on the live form.', 'خيار نعم أو لا، ويتبع أثره المسار والمساعدة الظاهرة في النموذج.'),
                'date': ('A calendar date. Check the field label to distinguish document, work, due and posting dates.', 'تاريخ تقويمي؛ ميّز حسب التسمية تاريخ المستند والعمل والاستحقاق والترحيل.'),
                'datetime': ('A date and time displayed in your user timezone. Confirm the timezone for site events.', 'تاريخ ووقت بمنطقتك الزمنية؛ تحقق منها لأحداث الموقع.'),
                'monetary': ('A money amount in the document/company currency. Read the workflow for its financial effect.', 'قيمة نقدية بعملة المستند أو الشركة؛ راجع المسار لمعرفة أثرها المالي.'),
                'float': ('A numeric value; use the unit or percentage basis shown on the form.', 'قيمة رقمية بالوحدة أو أساس النسبة الموضح بالنموذج.'),
                'integer': ('A whole-number count or setting as identified by this label.', 'عدد صحيح أو إعداد وفق تسمية الحقل.'),
                'selection': ('Choose one of the configured values listed below; workflow status fields are normally action-controlled.', 'اختر إحدى القيم المهيأة أدناه؛ وتُضبط حالات المسار عادةً بالإجراءات.'),
                'binary': ('A file linked to this document. Approved or submitted evidence may be locked.', 'ملف مرتبط بالمستند؛ وقد تُقفل الأدلة المرسلة أو المعتمدة.'),
                'many2one': ('Select the related record. Choices are limited by your permissions and the form’s scope.', 'اختر السجل المرتبط ضمن صلاحياتك ونطاق النموذج.'),
                'many2many': ('A collection of related records; each selected record retains its own permissions and identity.', 'مجموعة سجلات مرتبطة تحتفظ بهوياتها وصلاحياتها.'),
                'one2many': ('Detail lines belonging to this document. Their fields are documented under the same section below.', 'بنود تفصيلية للمستند، وترد حقولها ضمن القسم نفسه أدناه.'),
            }
            en, ar = descriptions.get(kind, ('A configured field on this screen; the live form controls permitted use.', 'حقل مهيأ تضبط الشاشة الفعلية استخدامه المسموح.'))
            help_text = ar if (self.env.lang or '').startswith('ar') else en
        return {'key': Model._name + '.' + name + ':' + str(location), 'name': name, 'label': node.get('string') or meta['string'],
                'help': help_text, 'type': kind, 'required': bool(meta.get('required')) or node.get('required') in ('1', 'True'),
                'readonly': bool(meta.get('readonly')) or node.get('readonly') in ('1', 'True'),
                'conditional': any(node.get(attr) not in (None, '0', '1', 'True', 'False') for attr in ('required', 'readonly', 'invisible')),
                'choices': [{'key': str(key), 'label': label} for key, label in (meta.get('selection') or [])]}

    def _describe_arch(self, Model, arch, *, detail=False):
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        tree = etree.fromstring(arch.encode() if isinstance(arch, str) else arch, parser)
        tabs, fields, buttons, filters, seen = [], [], [], [], set()
        def walk(node, model, tab, section):
            if node.get('invisible') in ('1', 'True') or node.get('column_invisible') in ('1', 'True'):
                return
            if node.tag == 'page':
                tab = node.get('string') or self._label('general')
                if tab not in tabs: tabs.append(tab)
            if node.tag in ('group', 'separator') and node.get('string'):
                section = node.get('string')
            if node.tag == 'field' and node.get('name') in model._fields:
                name = node.get('name'); location = (tab, section)
                reference = self._field_reference(model, name, node, location)
                marker = (model._name, name, tab, section)
                if reference and marker not in seen:
                    seen.add(marker); fields.append(dict(reference, tab=tab, section=section))
                f = model._fields[name]
                children = [child for child in node if child.tag in ('list', 'form', 'kanban')]
                if children and f.type in ('one2many', 'many2many') and f.comodel_name in self.env:
                    child_model = self.env[f.comodel_name]
                    if child_model.has_access('read'):
                        for child in children:
                            walk(child, child_model, tab, (reference or {}).get('label') or section)
                return
            if node.tag == 'button' and (node.get('string') or node.get('title')):
                label = node.get('string') or node.get('title')
                if label not in buttons: buttons.append(label)
            if node.tag == 'filter' and node.get('string'):
                filters.append({'label': node.get('string'), 'help': node.get('help') or ''})
            for child in node: walk(child, model, tab, section)
        walk(tree, Model, self._label('general'), '')
        sections = []
        for tab in dict.fromkeys([self._label('general')] + tabs):
            items = [row for row in fields if row['tab'] == tab]
            if items: sections.append({'key': str(len(sections)), 'title': tab, 'fields': items})
        return {'tabs': sections, 'fields': fields, 'buttons': buttons, 'filters': filters}

    @api.model
    def get_screen(self, menu_id):
        menus = self._menus()
        if type(menu_id) is not int or menu_id not in menus:
            raise AccessError(self.env._('This screen is outside your current workspace.'))
        item = menus[menu_id]
        result = {'id': menu_id, 'title': item['name'], 'tabs': [], 'columns': [], 'buttons': [], 'filters': [], 'warnings': [],
                  'children': item.get('children', []), 'client': True, 'views': [], 'reports': []}
        for section in self.env['jakh.report.catalogue'].get_catalogue():
            for entry in section['entries']:
                if entry['menu_id'] == menu_id:
                    meta = self.env['jakh.report.catalogue'].search([('code', '=', entry['code'])], limit=1)
                    result['reports'].append(dict(entry, notes=html2plaintext(meta.kpi_notes or '')))
        if item.get('action_model') != 'ir.actions.act_window':
            return result
        action = self.env['ir.actions.act_window'].sudo().browse(item['action_id']).exists()
        if not action or action.res_model not in self.env:
            raise AccessError(self.env._('This screen is not available.'))
        Model = self.env[action.res_model]
        Model.check_access('read')
        result['client'] = False
        modes = {kind for _ident, kind in action.views}
        result['views'] = sorted(modes)
        for mode, target in [('form', 'tabs'), ('list', 'columns'), ('search', 'filters')]:
            if mode != 'search' and mode not in modes:
                continue
            try:
                view_id = next((ident for ident, kind in action.views if kind == mode), False)
                if mode == 'search': view_id = action.search_view_id.id
                view = Model.get_view(view_id=view_id or None, view_type=mode)
                described = self._describe_arch(Model, view['arch'])
                if mode == 'form': result['tabs'], result['buttons'] = described['tabs'], described['buttons']
                elif mode == 'list': result['columns'] = described['fields']
                else: result['filters'] = described['filters']
            except (AccessError, UserError, ValueError, etree.XMLSyntaxError):
                result['warnings'].append({'view': mode, 'message': self.env._('This view is not available for this screen or your permissions.')})
        return result
