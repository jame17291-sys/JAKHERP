from pathlib import Path
import ast, re, sys
import polib
from lxml import etree

ROOT=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp')
AR={
'Forecast loss':'خسارة متوقعة',
'Updated':'آخر تحديث',
'Contract value and profit need an active or closed contract basis. Project cost remains available.':'تتطلب قيمة العقد والربح أساس عقد نشط أو مغلق؛ وتبقى تكلفة المشروع متاحة.',
'There is no active or closed contract basis for the project. Ask Finance to review the contract configuration before interpreting profit.':'لا يتوفر للمشروع أساس عقد نشط أو مغلق. اطلب من المالية مراجعة إعداد العقد قبل تفسير الربح.',
'Complete the snapshot period before preparing its WIP adjustment.':'أكمل فترة اللقطة قبل إعداد تعديل الأعمال تحت التنفيذ الخاص بها.',
'WIP source snapshot':'لقطة مصدر الأعمال تحت التنفيذ',
'WIP source project':'مشروع مصدر الأعمال تحت التنفيذ',
'WIP policy':'سياسة الأعمال تحت التنفيذ',
'Prepare payment application':'إعداد طلب دفعة',
'Select the project company and use your Financial Data access to open this overview.':'اختر شركة المشروع واستخدم صلاحية البيانات المالية لفتح هذه النظرة العامة.',
'Choose an available contract in this project.':'اختر عقداً متاحاً ضمن هذا المشروع.',
'Finance must activate the contract before preparing an application.':'يجب على المالية تفعيل العقد قبل إعداد طلب الدفعة.',
'Verified milestones':'المراحل المتحقق منها',
'Applications to prepare':'طلبات الدفعات قيد الإعداد',
'Applications awaiting approval':'طلبات دفعات بانتظار الاعتماد',
'Approved certificates to invoice':'مستخلصات معتمدة بانتظار الفوترة',
'Client invoices awaiting posting':'فواتير عملاء بانتظار الترحيل',
'Client invoices awaiting collection':'فواتير عملاء بانتظار التحصيل',
'Review submitted cost forecasts':'مراجعة توقعات التكلفة المقدّمة',
'Resolve pending variations':'حسم الأوامر التغييرية المعلّقة',
'Check approaching claim notice dates':'مراجعة مواعيد إشعارات المطالبات القريبة',
'WBS and forecasts':'هيكل تقسيم العمل والتوقعات',
'Approved contract value':'قيمة العقد المعتمدة',
'Posted project cost':'تكلفة المشروع المرحّلة',
'Posted gross billing':'إجمالي الفوترة المرحّلة',
'Revised budget fallback':'استخدام الميزانية المعدّلة بديلاً',
'%s WBS lines need an approved forecast':'تحتاج %s بنود من هيكل العمل إلى توقع معتمد',
'Contracts and retention':'العقود والمحتجزات',
'Variations and changes':'الأوامر التغييرية والتغييرات',
'WIP and month-end evidence':'الأعمال تحت التنفيذ وأدلة نهاية الشهر',
'Finance WIP policy':'سياسة المالية للأعمال تحت التنفيذ',
'Approve the WIP policy through its Finance action.':'اعتمد سياسة الأعمال تحت التنفيذ من إجراء المالية المخصص.',
'Use the WIP policy workflow actions.':'استخدم إجراءات سير عمل سياسة الأعمال تحت التنفيذ.',
'Approved WIP policy mappings are frozen. Retire the policy after its balances are cleared.':'تُقفل تعيينات حسابات السياسة المعتمدة. أوقف السياسة بعد تصفية أرصدتها.',
'Keep approved WIP policies for the audit trail.':'احتفظ بسياسات الأعمال تحت التنفيذ المعتمدة لأغراض التدقيق.',
'Select the WIP policy company.':'اختر شركة سياسة الأعمال تحت التنفيذ.',
'Use distinct active company-currency asset, liability and income accounts, a general journal, and a documented Finance policy.':'استخدم حسابات أصول والتزامات وإيرادات منفصلة ونشطة بعملة الشركة، ودفتر يومية عام، وسياسة مالية موثقة.',
'Use an approved snapshot with WIP detail in the policy company.':'استخدم لقطة معتمدة تتضمن تفاصيل الأعمال تحت التنفيذ في شركة السياسة.',
'WIP targets must be finite, non-negative amounts.':'يجب أن تكون الأرصدة المستهدفة للأعمال تحت التنفيذ أرقاماً محدودة وغير سالبة.',
'A later WIP adjustment is posted. Review the close sequence before preparing an earlier period.':'رُحّل تعديل أعمال تحت التنفيذ لفترة لاحقة. راجع تسلسل الإقفال قبل إعداد فترة أقدم.',
'Select the snapshot company.':'اختر شركة اللقطة.',
'Finance must configure and approve one WIP policy before preparing adjustment drafts.':'يجب على المالية إعداد سياسة واحدة للأعمال تحت التنفيذ واعتمادها قبل إعداد مسودات التعديلات.',
'Review the project’s existing WIP draft before preparing another period.':'راجع مسودة تعديل الأعمال تحت التنفيذ الحالية للمشروع قبل إعداد فترة أخرى.',
'Posted WIP balances already match this approved snapshot. No adjustment is needed.':'تطابق الأرصدة المرحّلة بالفعل هذه اللقطة المعتمدة؛ لا حاجة إلى تعديل.',
'WIP · %(project)s · %(period)s':'أعمال تحت التنفيذ · %(project)s · %(period)s',
'Prepare WIP journals from an approved snapshot.':'أعد قيود الأعمال تحت التنفيذ من لقطة معتمدة.',
'The WIP source snapshot cannot be reassigned.':'لا يمكن تغيير ارتباط قيد الأعمال تحت التنفيذ بلقطة المصدر.',
'Use an approved snapshot or native WIP reversal for policy-controlled WIP accounts.':'استخدم لقطة معتمدة أو إجراء العكس الأصلي لقيود الأعمال تحت التنفيذ للحسابات التي تضبطها السياسة.',
'The snapshot period is locked. Resolve the close policy instead of moving this adjustment to another date.':'فترة اللقطة مقفلة. عالج سياسة الإقفال بدلاً من نقل هذا التعديل إلى تاريخ آخر.',
'WIP line attribution comes from snapshot preparation or native reversal.':'يأتي إسناد بنود القيد من إعداد اللقطة أو إجراء العكس الأصلي.',
'WIP line attribution cannot be reassigned.':'لا يمكن تغيير إسناد بنود قيد الأعمال تحت التنفيذ.',
'Only a configuration draft can be approved.':'يمكن اعتماد مسودة الإعداد فقط.',
'Choose dedicated WIP accounts without unattributed posted history. Reconcile legacy balances separately before activating this policy.':'اختر حسابات مخصصة للأعمال تحت التنفيذ دون قيود تاريخية مرحّلة غير مسندة. سوِّ الأرصدة القديمة بشكل منفصل قبل تفعيل السياسة.',
'The company already has an active WIP policy.':'لدى الشركة سياسة نشطة للأعمال تحت التنفيذ بالفعل.',
'Resolve the policy’s draft journals before retiring it.':'عالج مسودات القيود المرتبطة بالسياسة قبل إيقافها.',
'Reconcile and clear every project WIP balance before retiring this policy.':'سوِّ وصفِّ رصيد الأعمال تحت التنفيذ لكل مشروع قبل إيقاف السياسة.',
'WIP adjustment · %s':'تعديل أعمال تحت التنفيذ · %s',
'Review the Finance policy before posting adjustments or reversals.':'راجع السياسة المالية قبل ترحيل التعديلات أو القيود العكسية.',
'Keep the approved WIP policy, journal and snapshot period before posting.':'احتفظ بالسياسة المعتمدة ودفتر اليومية وفترة اللقطة قبل الترحيل.',
'Every WIP line must keep the source project.':'يجب أن يحتفظ كل بند في قيد الأعمال تحت التنفيذ بمشروع المصدر.',
'The WIP draft no longer matches approved targets and posted balances. Review it before posting.':'لم تعد المسودة تطابق الأرصدة المستهدفة المعتمدة والأرصدة المرحّلة. راجعها قبل الترحيل.',
'Only an active WIP policy can be retired.':'يمكن إيقاف سياسة نشطة فقط.',
'Reconcile unattributed postings in the dedicated WIP accounts before preparing or posting this adjustment.':'سوِّ القيود غير المسندة في حسابات الأعمال تحت التنفيذ المخصصة قبل إعداد هذا التعديل أو ترحيله.',
'Generate source excerpts from the uploaded document.':'استخرج مقتطفات المصدر من المستند المرفوع.',
'Source identity and generated excerpts cannot be reassigned.':'لا يمكن تغيير هوية المصدر والمقتطفات المولّدة.',
'Use a PDF document no larger than 20 MiB.':'استخدم مستند PDF لا يتجاوز حجمه 20 ميبيبايت.',
'Reset the intake preview before changing source documents.':'أعد ضبط معاينة الاستيراد قبل تغيير مستندات المصدر.',
'Choose a saved BOQ intake before attaching evidence.':'اختر عملية استيراد جدول كميات محفوظة قبل إرفاق الأدلة.',
'Attach source documents to a draft intake.':'أرفق مستندات المصدر بمسودة استيراد.',
'Page %(page)s\n%(text)s':'الصفحة %(page)s\n%(text)s',
'This PDF cannot provide a bounded text excerpt. Use an unlocked PDF with a text layer, at most 60 pages and 50,000 characters. Scanned documents need a reviewed transcription.':'لا يمكن استخراج مقتطف نصي ضمن الحدود من هذا الملف. استخدم PDF غير مشفّر يتضمن طبقة نصية وبحد أقصى 60 صفحة و50,000 حرف. تتطلب المستندات الممسوحة تفريغاً نصياً مُراجعاً.',
'Project overview':'نظرة عامة على المشروع',
'This project overview could not be loaded. Check your company and access, then try again.':'تعذر تحميل النظرة العامة على المشروع. راجع الشركة والصلاحيات ثم حاول مجدداً.',
'Not available':'غير متاح',
'Why does forecast margin differ from budget?':'لماذا يختلف هامش الربح المتوقع عن الميزانية؟',
'What is waiting to be billed?':'ما الذي ينتظر الفوترة؟',
'What changed since the approved month end?':'ما الذي تغيّر منذ نهاية الشهر المعتمدة؟',
'What does the latest WIP show?':'ماذا تظهر أحدث بيانات الأعمال تحت التنفيذ؟',
'Add and review the project budget and contract basis before interpreting these figures.':'أضف ميزانية المشروع وأساس العقد وراجعهما قبل تفسير هذه الأرقام.',
'Forecast margin differs from the revised-budget margin by %s. Approved revenue is unchanged in this comparison; the movement comes from forecast final cost versus revised budget. Review the WBS basis below before deciding.':'يختلف هامش الربح المتوقع عن هامش الميزانية المعدّلة بمقدار %s. الإيراد المعتمد ثابت في هذه المقارنة؛ وينتج الفرق من التكلفة النهائية المتوقعة مقارنة بالميزانية المعدّلة. راجع أساس بنود العمل أدناه قبل اتخاذ القرار.',
'Certified value less posted gross billing is %s. This is a certification-to-billing comparison, not cash due. Use the journey to review applications, approved certificates and draft invoices; advances, retention, taxes and credits need their own review.':'تبلغ القيمة المصدّقة ناقص إجمالي الفوترة المرحّلة %s. هذه مقارنة بين التصديق والفوترة وليست نقداً مستحقاً. استخدم المسار لمراجعة الطلبات والمستخلصات المعتمدة ومسودات الفواتير؛ وتُراجع المقدمات والمحتجزات والضرائب والإشعارات الدائنة بشكل مستقل.',
'There is no comparable approved month-end basis available. A change is not inferred from missing history.':'لا يتوفر أساس معتمد لنهاية شهر قابل للمقارنة. لا يُستنتج التغيّر من تاريخ مفقود.',
'Compared with the approved month end %s, approved revenue changed by %s and forecast final cost changed by %s. The resulting forecast margin change is %s. Review changes and cost forecasts in the source records.':'مقارنة بنهاية الشهر المعتمدة %s، تغيّر الإيراد المعتمد بمقدار %s والتكلفة النهائية المتوقعة بمقدار %s. ويبلغ التغيّر الناتج في هامش الربح المتوقع %s. راجع التغييرات وتوقعات التكلفة في سجلات المصدر.',
'There is no approved month-end snapshot with WIP detail available to you. WIP is not assumed to be zero.':'لا تتوفر لك لقطة معتمدة لنهاية الشهر تتضمن تفاصيل الأعمال تحت التنفيذ. لا يُفترض أن قيمتها صفر.',
'The approved snapshot for %s shows earned revenue of %s and billing of %s. This is the approved month-end reporting basis, not an instruction to post revenue or a measure of cash collected.':'تظهر اللقطة المعتمدة للفترة %s إيراداً مكتسباً قدره %s وفوترة قدرها %s. هذا أساس تقارير نهاية الشهر المعتمد، وليس أمراً بترحيل الإيراد أو مقياساً للنقد المحصّل.',
'Preparing your project overview…':'جارٍ إعداد النظرة العامة على المشروع…',
'One place for your forecast, billing and next decisions.':'مكان واحد للتوقعات والفوترة والقرارات القادمة.',
'As of':'حتى تاريخ',
'Project records':'سجلات المشروع',
'The project has no WBS calculation basis yet. Missing figures are shown as unavailable.':'لم يُحدد أساس حساب بنود العمل للمشروع بعد. تظهر القيم المفقودة بوصفها غير متاحة.',
'Project figures':'مؤشرات المشروع',
'Your next decisions':'قراراتك القادمة',
'Open the evidence, then use the record’s normal review and approval steps.':'افتح الأدلة، ثم اتبع خطوات المراجعة والاعتماد المعتادة للسجل.',
'No pending items were found in the queues you can access.':'لم تُعثر على بنود معلّقة في القوائم التي يمكنك الوصول إليها.',
'Understand your figures':'افهم أرقامك',
'Answers use the current project’s controlled records.':'تستند الإجابات إلى السجلات المنضبطة للمشروع الحالي.',
'Open a source below to inspect the records behind the answer.':'افتح مصدراً أدناه لمراجعة السجلات التي تستند إليها الإجابة.',
'From verified work to collection':'من الأعمال المتحقق منها إلى التحصيل',
'Milestones are one progress evidence source. Quantities, lump sums and other measurement methods are reviewed in their contract records.':'المراحل أحد مصادر إثبات التقدم. تُراجع الكميات والمبالغ المقطوعة وطرق القياس الأخرى في سجلات عقودها.',
'Prepare application':'إعداد طلب دفعة',
'Access not available':'الصلاحية غير متاحة',
'What is behind the forecast?':'ما أساس التوقع؟',
'A budget fallback is not an approved forecast. Forecasts older than 30 days are flagged for review.':'استخدام الميزانية بديلاً لا يعني وجود توقع معتمد. تُعلَّم التوقعات الأقدم من 30 يوماً للمراجعة.',
'using budget fallback':'تستخدم الميزانية بديلاً',
'forecasts to refresh':'توقعات تحتاج إلى تحديث',
'Work breakdown':'تقسيم العمل',
'Posted cost':'التكلفة المرحّلة',
'Cost to complete':'التكلفة اللازمة للإكمال',
'Basis':'الأساس',
'Review forecast date':'مراجعة تاريخ التوقع',
'Source records and month-end evidence':'سجلات المصدر وأدلة نهاية الشهر',
'Approved WIP period':'فترة الأعمال تحت التنفيذ المعتمدة',
'Earned revenue':'الإيراد المكتسب',
'Under-billing':'إيراد مكتسب لم يُفوتر',
'Over-billing':'فوترة تتجاوز الإيراد المكتسب',
'How these figures are calculated':'كيفية حساب هذه الأرقام',
'WIP follows the latest approved snapshot available to you. Forecast and billing figures above use today’s controlled sources. Cash collection must be checked through reconciled accounting records.':'تتبع الأعمال تحت التنفيذ أحدث لقطة معتمدة متاحة لك. تستند أرقام التوقع والفوترة أعلاه إلى مصادر اليوم المنضبطة. يُتحقق من التحصيل النقدي عبر السجلات المحاسبية المسوّاة.',
'Finance WIP adjustment policy':'السياسة المالية لتعديل الأعمال تحت التنفيذ',
'Configuration':'الإعداد',
'Approved by Finance':'معتمد من المالية',
'Retired':'متوقف',
'Under-billing asset account':'حساب أصل الإيراد المكتسب غير المفوتر',
'Over-billing liability account':'حساب التزام الفوترة الزائدة',
'Revenue adjustment account':'حساب تعديل الإيراد',
'Finance-approved accounting basis, assumptions and permitted use of the approved WIP snapshot. This configuration does not determine statutory revenue-recognition policy.':'الأساس المحاسبي والافتراضات والاستخدام المسموح للقطة الأعمال تحت التنفيذ وفق اعتماد المالية. لا يحدد هذا الإعداد سياسة الاعتراف النظامي بالإيراد.',
'Approve Finance policy':'اعتماد السياسة المالية',
'Approve these account mappings and the documented policy? They will be frozen.':'هل تريد اعتماد تعيينات الحسابات والسياسة الموثقة؟ ستُقفل بعد الاعتماد.',
'Retire policy':'إيقاف السياسة',
'Finance-approved method':'الطريقة المعتمدة من المالية',
'WIP adjustment policies':'سياسات تعديل الأعمال تحت التنفيذ',
'Prepare WIP adjustment draft':'إعداد مسودة تعديل الأعمال تحت التنفيذ',
'WIP close evidence':'أدلة إقفال الأعمال تحت التنفيذ',
'Prepare adjustment drafts from approved month-end snapshots. Finance reviews and posts through the journal’s normal controls. Targets are reconciled against posted WIP adjustments for the same project and policy, including native reversals. Use dedicated WIP asset and liability accounts without unattributed posted history. Reconcile legacy balances separately before activating the policy.':'أعد مسودات التعديلات من لقطات نهاية الشهر المعتمدة. تراجع المالية القيود وترحّلها وفق ضوابط دفتر اليومية المعتادة. تُسوّى الأرصدة المستهدفة مع تعديلات الأعمال تحت التنفيذ المرحّلة للمشروع والسياسة نفسيهما، بما يشمل القيود العكسية الأصلية. استخدم حسابات أصول والتزامات مخصصة دون قيود تاريخية غير مسندة، وسوِّ الأرصدة القديمة بشكل منفصل قبل تفعيل السياسة.',
'BOQ source document evidence':'أدلة مستندات مصدر جدول الكميات',
'BOQ intake':'استيراد جدول الكميات',
'Source PDF':'ملف PDF المصدر',
'Scope or mapping question':'النطاق أو سؤال التعيين',
'Identify what this document supports or what must be resolved before the BOQ is reviewed.':'حدد ما يثبته المستند أو المسألة المطلوب حسمها قبل مراجعة جدول الكميات.',
'Source SHA-256':'بصمة المصدر SHA-256',
'Pages':'الصفحات',
'Page-referenced text':'نص مع مراجع الصفحات',
'Supporting PDF evidence':'أدلة PDF الداعمة',
'1. Read and reference the source documents':'١. قراءة مستندات المصدر وتوثيق مراجعها',
'Attach the contract scope or priced PDF, extract page-referenced text, and record unresolved mapping questions. Use the workbook template to prepare structured quantities and rates. Extracted text is evidence to review; it does not create or approve a contract.':'أرفق نطاق العقد أو ملف PDF المسعّر، واستخرج النص مع مراجع الصفحات وسجّل أسئلة التعيين غير المحسومة. استخدم قالب المصنف لإعداد الكميات والأسعار المنظمة. النص المستخرج دليل للمراجعة ولا ينشئ عقداً أو يعتمده.',
'Read PDF evidence':'قراءة أدلة PDF',
'2. Map structured BOQ rows and reconcile the totals':'٢. تعيين صفوف جدول الكميات المنظمة وتسوية الإجماليات',
'3. Review the evidence before creating draft BOQ lines':'٣. مراجعة الأدلة قبل إنشاء مسودة بنود جدول الكميات',
}

FILES={
 'jakh_operations':['models/project_workspace.py','models/wip_close.py','static/src/project_workspace.js','static/src/project_workspace.xml','views/wip_close_views.xml'],
 'jakh_estimate':['models/source_documents.py','views/boq_intake_views.xml']}
all_known={e.msgid:e.msgstr for p in (ROOT/'addons').glob('*/i18n/ar.po') for e in polib.pofile(str(p)) if e.msgstr}

missing=set()
for module, files in FILES.items():
    path=ROOT/'addons'/module/'i18n/ar.po'; po=polib.pofile(str(path)); catalog={e.msgid:e for e in po}
    def put(message, occurrence, kind='odoo-python'):
        if not message or not message.strip():return
        translation=AR.get(message) or all_known.get(message)
        if not translation:missing.add(message);return
        entry=catalog.get(message)
        if not entry:
            entry=polib.POEntry(msgid=message,msgstr=translation,comment='module: '+module+'\n'+kind);po.append(entry);catalog[message]=entry
        elif kind not in entry.comment:entry.comment+='\n'+kind
        if occurrence not in entry.occurrences:entry.occurrences.append(occurrence)
    for rel in files:
        source=ROOT/'addons'/module/rel; text=source.read_text();code=('code:addons/'+module+'/'+rel,'0')
        if source.suffix=='.py':
            tree=ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node,ast.Call) and node.args and getattr(node.func,'attr',None)=='_' and isinstance(node.args[0],ast.Constant):put(node.args[0].value,code)
            # Native field/selection/help references must name the actual model,
            # not just a Python code term, to translate metadata in forms.
            for cls in [n for n in tree.body if isinstance(n,ast.ClassDef)]:
                attrs={n.targets[0].id:n.value for n in cls.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
                model=attrs.get('_name',attrs.get('_inherit'))
                if not isinstance(model,ast.Constant):continue
                model=model.value.replace('.','_')
                description=attrs.get('_description')
                if isinstance(description,ast.Constant):put(description.value,('model:ir.model,name:'+module+'.model_'+model,''))
                for name, call in attrs.items():
                    if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Attribute) or not isinstance(call.func.value,ast.Name) or call.func.value.id!='fields':continue
                    kwargs={k.arg:k.value for k in call.keywords}; label=kwargs.get('string')
                    if not label and call.func.attr in ('Char','Text','Binary','Integer','Datetime','Boolean','Selection') and call.args and isinstance(call.args[0],ast.Constant) and isinstance(call.args[0].value,str):label=call.args[0]
                    value=label.value if isinstance(label,ast.Constant) else (name[:-4] if name.endswith('_ids') else name[:-3] if name.endswith('_id') else name).replace('_',' ').title()
                    put(value,('model:ir.model.fields,field_description:'+module+'.field_'+model+'__'+name,''))
                    help_=kwargs.get('help')
                    if isinstance(help_,ast.Constant):put(help_.value,('model:ir.model.fields,help:'+module+'.field_'+model+'__'+name,''))
                    if call.func.attr=='Selection' and call.args and isinstance(call.args[0],ast.List):
                        for item in call.args[0].elts:
                            if isinstance(item,ast.Tuple) and all(isinstance(v,ast.Constant) for v in item.elts):put(item.elts[1].value,('model:ir.model.fields.selection,name:'+module+'.selection__'+model+'__'+name+'__'+item.elts[0].value,''))
        elif source.suffix=='.js':
            for literal in re.findall(r'_t\(\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')',text):put(ast.literal_eval(literal),code,'odoo-javascript')
        else:
            tree=etree.fromstring(text.encode())
            records=tree.findall('record') if tree.tag=='odoo' else [tree]
            for record in records:
                occurrence=code if tree.tag!='odoo' else ('model_terms:ir.ui.view,arch_db:'+module+'.'+record.get('id'),'')
                if record.get('model')=='ir.actions.act_window':
                    label=record.find("field[@name='name']")
                    if label is not None:put(label.text,('model:ir.actions.act_window,name:'+module+'.'+record.get('id'),''))
                for node in record.iter():
                    for key in ('string','confirm','help','aria-label','placeholder'):
                        if node.get(key):put(node.get(key),occurrence,'odoo-javascript' if tree.tag!='odoo' else 'odoo-python')
                    for raw in (node.text,node.tail):
                        if raw and raw.strip() and node.tag not in ('field',):
                            msg=' '.join(raw.split())
                            if any(c.isalpha() for c in msg):put(msg,occurrence,'odoo-javascript' if tree.tag!='odoo' else 'odoo-python')
            for menu in tree.findall('menuitem'):put(menu.get('name'),('model:ir.ui.menu,name:'+module+'.'+menu.get('id'),''))
    po.save(str(path))
if missing:
    print('Missing translations:');print('\n'.join(repr(s) for s in sorted(missing)));sys.exit(1)
print('New Python, frontend, field and view Arabic terms merged with native references.')
