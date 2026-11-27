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
        ('tender-course-part-one', 'Part 1 · Tender, contract and site setup', 'من المناقصة إلى التسليم · الجزء الأول', '20:23',
         'Play the first ten linked exercises as one chaptered walkthrough, from tender intake to the site store.',
         'شاهد التمارين العشرة المترابطة في فيديو واحد بفصول، من تسجيل المناقصة إلى تجهيز مخزن الموقع.'),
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
