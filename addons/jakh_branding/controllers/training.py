from pathlib import Path

from odoo.tools import config


MEDIA_TYPES = {
    'video.mp4': 'video/mp4',
    'ar.vtt': 'text/vtt; charset=utf-8',
    'en.vtt': 'text/vtt; charset=utf-8',
    'poster.jpg': 'image/jpeg',
}

# Files live in the deployment's private data directory, outside the web asset tree.
GROUPS = (
    ('tender-course', 'Arabic course · Tender to Handover', 'الدورة العربية · من المناقصة إلى التسليم', (
        ('tender-course-complete', 'Tender to Handover · Complete Walkthrough', 'من المناقصة إلى التسليم · الدورة الكاملة', '45:01',
         'Follow the same twenty-five connected exercises from tender intake through billing, payment and project closeout.',
         'تابع التمارين الخمسة والعشرين المترابطة من تسجيل المناقصة إلى الفوترة والتحصيل وإقفال المشروع.'),
        ('tender-course-part-one', 'Part 1 · Tender, contract and site setup', 'من المناقصة إلى التسليم · الجزء الأول', '20:23',
         'Play the first ten linked exercises as one chaptered walkthrough, from tender intake to the site store.',
         'شاهد التمارين العشرة المترابطة في فيديو واحد بفصول، من تسجيل المناقصة إلى تجهيز مخزن الموقع.'),
        ('tender-course-part-two', 'Tender to Handover · Part 2 · Procurement, inventory and supplier payment', 'من المناقصة إلى التسليم · الجزء الثاني · المشتريات والمخزون وسداد المورد', '16:53',
         'Ten continuous chapters from site demand through receipt, stock issue, site diary and supplier settlement.',
         'عشرة فصول متصلة من طلب مواد الموقع إلى الاستلام والصرف واليومية وتسوية فاتورة المورد.'),
        ('tender-course-part-three', 'Tender to Handover · Part 3 · Quality, client cash and project closeout', 'من المناقصة إلى التسليم · الجزء الثالث · الجودة والتحصيل والإقفال', '7:45',
         'Follow five chapters from site inspection through client billing, collection, and project closeout.',
         'تابع خمسة فصول من فحص الموقع إلى فوترة العميل وتحصيل الدفعة وإقفال المشروع.'),
        ('tender-course-intake', 'Register a tender and decide to bid', 'تسجيل دعوة المناقصة واتخاذ قرار التقدم', '2:32',
         'Enter the client, deadline and estimator, record the decision, and reopen the tender to verify its status.',
         'سجّل العميل والموعد ومهندس التكاليف، ثم وثّق القرار وتحقق منه بعد إعادة فتح المناقصة.'),
        ('tender-course-estimate', 'Build and submit the linked BOQ estimate', 'إعداد دراسة جدول الكميات وإرسالها للمراجعة', '2:29',
         'Price the window line, verify the cost and selling amount, and send the study for review.',
         'سعّر بند النافذة، وراجع التكلفة ومبلغ البيع، ثم أرسل الدراسة للمراجعة.'),
        ('tender-course-approval', 'Review and lock the estimate', 'مراجعة دراسة المناقصة واعتماد نسخة مقفلة', '1:50',
         'Review the BOQ and verify the locked approved version.',
         'راجع جدول الكميات وتحقق من النسخة المعتمدة المقفلة.'),
        ('tender-course-handover', 'Create the draft quotation and project', 'إنشاء مسودة عرض السعر والمشروع', '2:11',
         'Verify the draft quotation, linked project and matching work-breakdown budget.',
         'تحقق من مسودة عرض السعر والمشروع المرتبط وموازنة بند هيكل الأعمال.'),
        ('tender-course-award', 'Record submission and a simulated award', 'توثيق تقديم المناقصة ونتيجة الترسية', '1:47',
         'Save the submission and simulated award references and verify the tender status.',
         'احفظ مرجعي التقديم والترسية التدريبية وتحقق من حالة المناقصة.'),
        ('tender-course-budget', 'Check and release the project budget', 'مراجعة موازنة بند المشروع واعتمادها', '1:47',
         'Map the budget product and verify the released quantity and amount.',
         'اربط المنتج بالموازنة وتحقق من الكمية والمبلغ بعد الاعتماد.'),
        ('tender-course-task', 'Assign and complete a quantity review task', 'إنشاء مهمة مطابقة الكمية وتنفيذها وإغلاقها', '2:54',
         'Compare the real quotation and budget records, record the result, and close the task.',
         'قارن سجلي العرض والموازنة وسجّل النتيجة ثم أغلق المهمة.'),
        ('tender-course-locations', 'Set up the building and work zone', 'إعداد المبنى ومنطقة العمل', '1:40',
         'Create a building and child zone and check the project and company links.',
         'أنشئ المبنى والمنطقة التابعة له، وتحقق من ربطهما بالمشروع والشركة.'),
        ('tender-course-contract', 'Configure and activate the training contract', 'ضبط العقد التدريبي واعتماده', '2:02',
         'Review the linked contract BOQ, enter the approved journal and income account, and verify the active contract.',
         'راجع جدول كميات العقد وحدد دفتر اليومية وحساب الإيرادات وتحقق من سريان العقد.'),
        ('tender-course-site-store', 'Create and check a project site store', 'إنشاء مخزن الموقع والتحقق من ربطه بالمشروع', '1:11',
         'Create the site warehouse and verify the attached returnable-materials location.',
         'أنشئ مخزن المشروع وتحقق من موقع المواد القابلة للإرجاع المرتبط به.'),
        ('tender-course-demand', 'Raise and approve a site material demand', 'إنشاء طلب مواد الموقع واعتماده', '2:14',
         'Link the quantity to its BOQ, budget and zone. Approve the demand and check the recorded shortage.',
         'اربط الكمية بجدول الكميات والموازنة والمنطقة، واعتمد الطلب وتحقق من العجز.'),
        ('tender-course-requisition', 'Turn a site shortage into a requisition', 'تحويل عجز مواد الموقع إلى طلب شراء', '1:35',
         'Prepare the linked purchase requisition and submit the exact shortage quantities.',
         'أنشئ طلب الشراء المرتبط وأرسل كميات العجز الفعلية للمراجعة.'),
        ('tender-course-pricing', 'Price the requisition and create the draft order', 'تسعير طلب الشراء وإنشاء مسودة الأمر', '2:14',
         'Check supplier pricing against the budget, approve the reservation, and open the linked order.',
         'راجع تسعير المورد مقابل الموازنة واعتمد الحجز وافتح أمر الشراء المرتبط.'),
        ('tender-course-confirm', 'Confirm the purchase order and check the receipt', 'تأكيد أمر الشراء والتحقق من مستند الاستلام', '1:50',
         'Verify the supplier quote, confirm the order, and check the linked warehouse receipt.',
         'طابق عرض المورد وأكّد أمر الشراء وتحقق من مستند استلام المخزن المرتبط.'),
        ('tender-course-receipt', 'Receive and verify serial-tracked materials', 'استلام المواد المتتبعة بالأرقام التسلسلية والتحقق منها', '1:52',
         'Resolve a missing serial error, validate 12 windows, and reopen the receipt to verify the moves.',
         'عالج خطأ الأرقام التسلسلية وأكّد استلام ١٢ نافذة، ثم أعد فتح الحركة للتحقق.'),
        ('tender-course-issue', 'Reserve and complete the project stock issue', 'حجز مواد المشروع وإتمام الصرف', '1:19',
         'Verify available stock, issue the reserved serials, and reopen the approved demand.',
         'تحقق من المخزون المتاح واصرف الأرقام المحجوزة ثم أعد فتح الطلب.'),
        ('tender-course-issue-cost', 'Verify the posted window issue cost', 'التحقق من تكلفة صرف النوافذ المرحّلة', '1:18',
         'Generate the project cost report and reconcile the AED 14,400 actual cost to the issued material.',
         'أنشئ تقرير التكلفة وطابق مبلغ ١٤٬٤٠٠ درهم مع صرف النوافذ.'),
        ('tender-course-diary', 'Record and approve the site diary', 'تسجيل يومية الموقع واعتمادها', '1:51',
         'Enter crew, equipment and delays, then approve the diary tied to the issued windows.',
         'سجّل العمالة والمعدات والتأخير واعتمد اليومية المرتبطة بالنوافذ المصروفة.'),
        ('tender-course-vendor-bill', 'Match and post the supplier bill', 'مطابقة فاتورة المورد وترحيلها', '1:24',
         'Create the bill from the confirmed purchase order, enter the reference and date, then post it.',
         'أنشئ الفاتورة من أمر الشراء المؤكد وسجّل المرجع والتاريخ ثم رحّلها.'),
        ('tender-course-vendor-payment', 'Record and verify the supplier payment', 'تسجيل دفعة المورد والتحقق منها', '1:16',
         'Use the manual payment journal, confirm the zero balance, and reopen the linked payment.',
         'سجّل الدفع اليدوي وتحقق من تصفير الرصيد ثم أعد فتح الدفعة المرتبطة.'),
        ('tender-course-quality-check', 'Verify and close the site inspection', 'تسجيل فحص الموقع والتحقق منه وإغلاقه', '2:04',
         'Create the general site inspection, record the result, attach the approved diary and verify closure.',
         'أنشئ فحص الموقع العام وسجّل النتيجة وأرفق اليومية المعتمدة وتحقق من الإغلاق.'),
        ('tender-course-certificate', 'Measure and approve the client certificate', 'قياس الأعمال واعتماد مستخلص العميل', '1:34',
         'Prepare the cumulative BOQ, link the inspection evidence and approve AED 15,840.',
         'جهّز الكميات التراكمية واربط دليل الفحص واعتمد ١٥٬٨٤٠ درهمًا.'),
        ('tender-course-client-invoice', 'Create and post the customer invoice', 'إنشاء فاتورة العميل وترحيلها', '1:08',
         'Open the draft from the approved certificate, match the amount, and post the invoice.',
         'افتح المسودة من المستخلص المعتمد وطابق القيمة ثم رحّل الفاتورة.'),
        ('tender-course-client-payment', 'Record and verify the customer payment', 'تسجيل تحصيل العميل والتحقق منه', '1:16',
         'Record the manual training collection and verify the zero balance and linked payment.',
         'سجّل التحصيل التدريبي اليدوي وتحقق من الرصيد الصفري والدفعة المرتبطة.'),
        ('tender-course-closeout', 'Close the final account, contract and project', 'إغلاق الحساب الختامي والعقد والمشروع', '1:43',
         'Record the settlement basis, approve closure and reopen the contract and archived project.',
         'سجّل أساس التسوية واعتمد الإقفال ثم أعد فتح العقد والمشروع المؤرشف.'),
    )),
    ('cost-recovery-course', 'Arabic course · Cost Overrun to Recovery', 'الدورة العربية · من تجاوز التكلفة إلى التعافي', (
        ('cost-recovery-cvr', 'Read the cost and forecast report', 'قراءة تقرير تكلفة المشروع وتوقعاته', '1:33',
         'Generate the CVR for Harbour Logistics Warehouse and trace the steel-package variance.',
         'أنشئ تقرير التكلفة لمستودع هاربور وتتبّع تجاوز بند الهيكل الفولاذي.'),
        ('cost-recovery-threshold', 'Approve and evaluate the cost threshold', 'اعتماد حد تجاوز التكلفة وتقييمه', '1:28',
         'Assign a rule owner, approve the threshold, and verify the generated project exception.',
         'عيّن مالك القاعدة واعتمد الحد وتحقق من الاستثناء الناتج.'),
        ('cost-recovery-investigate', 'Trace the cost exception and record a recovery plan', 'تتبّع استثناء التكلفة وتوثيق خطة التعافي', '2:01',
         'Follow the owner’s activity, drill into source costs, and record the proposed action.',
         'تابع النشاط المسند، وافتح الوقائع المصدرية، وسجّل إجراء التعافي المقترح.'),
        ('cost-recovery-forecast', 'Build and approve the reconciled forecast', 'إعداد توقع التكلفة المصالَح واعتماده', '2:03',
         'Reconcile posted actuals, remaining commitments, open work and risk, then approve the new forecast.',
         'طابق الفعلي والالتزامات والأعمال المتبقية والمخاطر، ثم اعتمد التوقع الجديد.'),
        ('cost-recovery-closure', 'Recheck and close the cost exception', 'إعادة تقييم استثناء التكلفة والتحقق من إغلاقه', '1:18',
         'Recheck the same alert, verify its closure and reconcile the updated cost forecast.',
         'أعد تقييم الاستثناء نفسه وتحقق من إغلاقه وطابق التوقع المحدّث.'),
    )),
    ('quality-course', 'Arabic course · Rejected Inspection to Acceptance', 'الدورة العربية · من رفض الفحص إلى قبوله', (
        ('quality-course-trace', 'Trace MAR, MIR and WIR', 'تتبّع اعتماد المواد وفحصها وفحص الأعمال', '2:10',
         'Open the three dedicated registers and find the material approval, receipt and rejected installation inspection.',
         'افتح السجلات الثلاثة وتتبّع اعتماد المادة وفحص الاستلام وفحص التركيب المرفوض.'),
        ('quality-course-reinspection', 'Create and verify the work reinspection', 'إنشاء إعادة فحص الأعمال والتحقق منها', '2:06',
         'Create the same-opening reinspection, record the simulated decision and attach verification evidence.',
         'أنشئ إعادة الفحص لنفس الفتحة وسجّل نتيجة المحاكاة وأرفق الدليل.'),
        ('quality-course-accept', 'Apply the accepted inspection to installation', 'تطبيق نتيجة الفحص المقبولة على التركيب', '1:38',
         'Apply the new inspection to the rejected opening and verify receipt, issue and historical decisions.',
         'طبّق الفحص الجديد على الفتحة المرفوضة وتحقق من الاستلام والصرف وسجل القرارات.'),
        ('quality-course-register-material-spec', 'Create the Controlled Material Document', 'إنشاء مستند المادة في سجل ضبط الوثائق', '0:46',
         'Register a distinct fictional material document for the Crescent Tower façade package.',
         'أدرج مستند مادة تدريبية منفصلة ضمن حزمة واجهة برج كريسنت.'),
        ('quality-course-submit-material-spec', 'Attach and Submit the Controlled Material Revision', 'إرفاق إصدار المادة المضبوط وإرساله للمراجعة', '1:00',
         'Add revision A, attach the training material data and freeze the file for review.',
         'أضف الإصدار أ وأرفق بيانات المادة التدريبية ثم أرسل الملف للمراجعة.'),
    )),
    ('subcontract-course', 'Arabic course · Subcontract Award to Final Payment', 'الدورة العربية · من ترسية عقد الباطن إلى السداد', (
        ('subcontract-course-award-intake', 'Prepare a subcontract package requisition', 'إعداد طلب حزمة أعمال مقاول الباطن', '1:44',
         'Build a service requisition against the released work package and submit its quantities.',
         'أنشئ طلب حزمة الخدمات على بند هيكل العمل المعتمد وأرسل كمياته.'),
        ('subcontract-course-award-order', 'Price and confirm the subcontract order', 'تسعير أمر مقاول الباطن وتأكيده', '1:31',
         'Price two service units, reserve AED 5,000 and confirm the linked purchase order.',
         'سعّر وحدتي خدمة واحجز خمسة آلاف درهم ثم أكد أمر الشراء المرتبط.'),
        ('subcontract-course-finance-terms', 'Set and approve subcontract finance terms', 'إعداد الشروط المالية لمقاول الباطن واعتمادها', '1:22',
         'Tie the retention rule to the purchase order and approve the agreement before certification.',
         'اربط قاعدة المحتجزات بأمر الشراء واعتمد الاتفاقية قبل إعداد المستخلص.'),
    )),
    ('payroll-course', 'Arabic course · Site Timesheet to Payslip and Project Cost', 'الدورة العربية · من ساعات الموقع إلى الراتب وتكلفة المشروع', (
        ('payroll-course-timesheet', 'Enter and verify the project timesheet', 'إدخال ساعات الموقع والتحقق من حفظها', '1:32',
         'Enter four hours for one employee and verify the task and released work package.',
         'سجّل أربع ساعات لموظفٍ واحد وتحقق من المهمة وبند العمل المعتمد.'),
        ('payroll-course-prepare-payroll', 'Set up and prepare the company payroll', 'إعداد فترة الرواتب واحتساب كشوفها', '1:32',
         'Choose the company period, general journal and three accounts, then prepare the payroll.',
         'حدد فترة الشركة واليومية العامة والحسابات الثلاثة ثم أعد كشوف الرواتب.'),
        ('payroll-course-approve-payroll', 'Review and approve payroll under a separate HR role', 'مراجعة الرواتب واعتمادها من مسؤول موارد بشرية آخر', '0:53',
         'Open the prepared period under a separate reviewer and verify the approval entry.',
         'افتح الفترة المحتسبة بحساب مراجع آخر وتحقق من اعتمادها.'),
        ('payroll-course-post-payroll', 'Post and verify the payroll accrual', 'ترحيل استحقاق الرواتب والتحقق من قيده', '0:57',
         'Post with the distinct finance role and verify the linked journal entry.',
         'رحّل الاستحقاق بحساب المراجع المالي وتحقق من القيد المرتبط.'),
        ('payroll-course-payslip-trace', 'Trace the payslip to site hours', 'تتبّع كشف الراتب إلى ساعات الموقع', '0:51',
         'Open the fictional AED 5,200 payslip and trace it to the employee’s own four-hour entry.',
         'افتح كشف الراتب التدريبي بقيمة خمسة آلاف ومئتي درهم وتتبّع الساعات الأربع لهذا الموظف.'),
        ('payroll-course-labour-charge', 'Prepare the site labour allocation', 'إعداد تحميل ساعات الموقع على المشروع', '1:16',
         'Limit the cost run to the project and cutoff, and verify the AED 200 allocation.',
         'احصر التحميل في المشروع وتاريخ القطع وتحقق من مبلغ مئتي درهم.'),
        ('payroll-course-post-labour', 'Post and verify the AED 200 project cost', 'ترحيل تكلفة عمالة المشروع والتحقق من مئتي درهم', '1:02',
         'Accept the linked feed and verify the posted debit and offset against the four hours.',
         'اقبل التغذية المرتبطة وتحقق من القيد المدين والمقابل للساعات الأربع.'),
        ('payroll-course-new-fitout-employee', 'Create and verify an employee in the selected company', 'إنشاء موظف والتحقق من شركته', '1:10',
         'Switch to Fit-Out, create a fictional employee and verify the saved company before archiving the example.',
         'انتقل إلى شركة التشطيبات وأنشئ موظفًا تدريبيًا وتحقق من شركته ثم أرشف مثال التمرين.'),
    )),
    ('plant-course', 'Arabic course · Plant Breakdown to Return to Service', 'الدورة العربية · من عطل المعدة إلى العودة للخدمة', (
        ('plant-course-request-intake', 'Raise corrective and preventive requests', 'إنشاء طلبي الصيانة التصحيحية والوقائية', '2:57',
         'Create and verify separate breakdown and scheduled maintenance requests for the same excavator.',
         'أنشئ طلبي صيانة منفصلين للعطل وللخدمة المجدولة للحفارة نفسها.'),
        ('plant-course-parts', 'Start the repair and issue the spare part', 'بدء الإصلاح وصرف قطعة الغيار', '1:41',
         'Start the corrective job, issue one training part, and verify the recorded cost.',
         'ابدأ طلب الإصلاح واصرف قطعة التدريب وتحقق من التكلفة المسجّلة.'),
        ('plant-course-release', 'Complete the repair and verify availability', 'إقفال طلب الإصلاح والتحقق من إتاحة المعدة', '2:53',
         'Record the simulated repair result, verify the operational status, and release the excavator.',
         'سجّل نتيجة الإصلاح في المحاكاة وأقفل الطلب وتحقق من إتاحة الحفارة.'),
        ('plant-course-execute-preventive-service', 'Complete the preventive service and verify availability', 'تنفيذ الخدمة الوقائية والتحقق من إتاحة الآلية', '1:22',
         'Record the planned work checklist, finish the simulated service and verify availability in the equipment register.',
         'سجّل قائمة تحقق الخدمة، وأقفل التمرين، وتحقق من إتاحة الآلية في سجلها.'),
    )),
    ('materials-shortage-course', 'Arabic course · Site Material Shortage to Supplier Payment', 'الدورة العربية · من عجز مواد الموقع إلى سداد المورد', (
        ('material-course-tile-product', 'Create a Stocked Tile Product Measured in Square Metres', 'إنشاء صنف بلاط مخزني بوحدة المتر المربع', '1:04',
         'Create the tile for Palm Crest and verify the unit, company and costing setup.',
         'أنشئ بلاط بالم كريست وتحقق من وحدة القياس والشركة وإعداد التكلفة.'),
    )),
    ('projects', 'Projects', 'المشاريع', (
        ('project-task', 'Create and complete a project task', 'إنشاء مهمة مشروع وإكمالها', '1:50',
         'Assign the follow-up, check the drawing reference, and verify completion.',
         'أسند مهمة المتابعة، وتحقق من مرجع الرسم، وراجع اكتمال المهمة.'),
    )),
    ('contracts', 'Contract administration', 'إدارة العقود', (
        ('contract-rfi', 'Create, answer, and close an RFI', 'إنشاء طلب استيضاح وتسجيل الرد وإغلاقه', '3:00',
         'Send the request to the engineer, record the reply, and verify the closed record.',
         'أحل الطلب إلى المهندس، وسجّل الرد، وتحقق من إغلاق الطلب.'),
    )),
    ('stores', 'Stores and inventory', 'المخازن والمخزون', (
        ('material-request', 'Create a multi-item site material request', 'إنشاء طلب مواد لعدة بنود', '2:00',
         'Enter the cost references and stock locations, submit the batch, and verify both linked product requests.',
         'حدد بنود التكلفة ومواقع المخزون، وأرسل الطلب، وتحقق من الطلب المرتبط بكل صنف.'),
    )),
    ('equipment', 'Plant and equipment', 'الآليات والمعدات', (
        ('maintenance-create', 'Create and schedule maintenance requests', 'إنشاء طلبات الصيانة وجدولتها', '3:00',
         'Log a fault and schedule preventive service for the same asset.',
         'سجّل عطلًا، وجدول صيانة وقائية للمعدة نفسها.'),
        ('maintenance-close', 'Carry out and close a maintenance request', 'تنفيذ طلب صيانة وإغلاقه', '2:00',
         'Start the work, record the result, and check asset availability after closing the request.',
         'ابدأ العمل، وسجّل النتيجة، وتحقق من إتاحة المعدة بعد إغلاق الطلب.'),
    )),
    ('site', 'Site, quality and safety', 'الموقع والجودة والسلامة', (
        ('site-diary', 'Create and submit a daily site diary', 'إنشاء يومية الموقع وإرسالها للمراجعة', '1:50',
         'Enter the day’s crew, equipment, work and delays, then verify the submitted diary.',
         'سجّل العمالة والمعدات والأعمال والتأخير، ثم تحقق من إرسال اليومية للمراجعة.'),
    )),
)
LESSON_IDS = {lesson[0] for _, _, _, lessons in GROUPS for lesson in lessons}


def media_path(lesson, asset):
    if lesson not in LESSON_IDS or asset not in MEDIA_TYPES:
        return None
    base = Path(config['data_dir']).resolve()
    try:
        path = (base / 'jakh-training' / lesson / asset).resolve(strict=True)
        if path.is_relative_to(base / 'jakh-training') and path.is_file() and path.stat().st_size:
            return path
    except (OSError, RuntimeError):
        pass
    return None


def catalog(arabic):
    groups = []
    for key, en, ar, lessons in GROUPS:
        entries = [
            {'id': slug, 'title': title_ar if arabic else title_en, 'duration': duration,
             'description': desc_ar if arabic else desc_en,
             'media': '/jakh/help/training/media/' + slug}
            for slug, title_en, title_ar, duration, desc_en, desc_ar in lessons
            if all(media_path(slug, asset) for asset in MEDIA_TYPES)
        ]
        if entries:
            groups.append({'id': key, 'title': ar if arabic else en, 'lessons': entries})
    return groups
