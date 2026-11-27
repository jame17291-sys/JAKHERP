import { ArrowRightIcon, CameraIcon, CheckCircleIcon, ClipboardTextIcon, EnvelopeSimpleIcon, EyeIcon, FileTextIcon, FileXlsIcon, FirstAidKitIcon, HandshakeIcon, HardHatIcon, ListChecksIcon, LockIcon, PackageIcon, PaperPlaneTiltIcon, SealCheckIcon, ShieldCheckIcon, SparkleIcon, WarningIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { PlantSection } from './plant-experience.jsx';
import { fullScreen, screenImage } from './screens.js';

// Website R14 (15 November 2026). Every statement below follows evidence recorded for the live
// R34 demo or an earlier live release; see handover/website-value-review-2026-11-15/README.md.
// Supplier and consultant portals: R28, rechecked through View as on R30/R31. Client and
// subcontractor portals: r5. Implementation & Data Centre: R28 (library live; import path proven
// on a synthetic copy). Quality/HSE/document control: jakh_assurance, jakh_operations, jakh_portal.
// Do not add meeting recording or tax-compliance claims here (payroll and WPS: see PEOPLE_AREAS). AI review is described
// only as released (checks-only mode, R38) in AI_CARDS below.
const url = (locale, key) => pageById(`${locale}.${key}`).path;
const pick = (locale, value) => Array.isArray(value) ? value[locale === 'ar' ? 1 : 0] : value;

export const CAPABILITY_PAGES = {
  portals: {
    label: ['PORTALS', 'البوابات'],
    title: ['Bring the consultant, suppliers, subcontractors and clients into the same records.', 'أشرك الاستشاري والموردين ومقاولي الباطن والعملاء في السجلات نفسها.'],
    intro: ['Outside parties work in their own JAKH portal, in English or Arabic. Each one sees only the projects and records you grant, and every response lands on the record your team already uses.', 'تعمل الأطراف الخارجية في بوابة JAKH خاصة بها، بالعربية أو الإنجليزية. لا يرى كل طرف إلا المشاريع والسجلات التي تمنحه إياها، وتصل كل إجابة إلى السجل الذي يستخدمه فريقك أصلاً.'],
    figure: { name: 'consultant', alt: ['Consultant portal: an installation inspection with its evidence and decision, using fictional records', 'بوابة الاستشاري: فحص تركيب مع أدلته وقراره، ببيانات توضيحية'] },
    groups: [
      { icon: EyeIcon, title: ['The consultant (the Engineer)', 'الاستشاري (المهندس)'], body: ['Technical approvals without long email chains.', 'اعتمادات فنية دون سلاسل بريد طويلة.'], points: [
        ['Answer RFIs and code submittals online. Your team sees whose turn it is.', 'الرد على طلبات الاستيضاح وإعطاء رموز الاعتماد للمستندات المقدَّمة إلكترونياً، ويرى فريقك على من يقع الدور.'],
        ['Inspect material deliveries and installations: approve, approve with conditions or ask for resubmission, with the evidence attached.', 'فحص توريد المواد وتركيبها: اعتماد أو اعتماد بشروط أو طلب إعادة التقديم، مع إرفاق الأدلة.'],
        ['Follow pending and answered items in one register.', 'متابعة البنود المعلّقة والمُجاب عنها في سجل واحد.'],
      ] },
      { icon: PackageIcon, title: ['Suppliers', 'الموردون'], body: ['Quotations and bills without retyping.', 'عروض الأسعار والفواتير دون إعادة إدخال.'], points: [
        ['Answer requests for quotation and confirm availability.', 'الرد على طلبات عروض الأسعار وتأكيد التوفر.'],
        ['Submit a draft bill against the order. Your team reviews it before anything is posted.', 'تقديم مسودة فاتورة مقابل أمر الشراء، ويراجعها فريقك قبل أي ترحيل.'],
        ['Follow payment advice for their invoices.', 'متابعة إشعارات الدفع لفواتيرهم.'],
      ] },
      { icon: HardHatIcon, title: ['Subcontractors', 'مقاولو الباطن'], body: ['Payment applications in one consistent form.', 'طلبات دفع بصيغة واحدة ثابتة.'], points: [
        ['Apply for payment against the subcontract agreement.', 'التقدم بطلب دفع وفق اتفاقية مقاولة الباطن.'],
        ['Follow the status of each application.', 'متابعة حالة كل طلب.'],
        ['Your team still accepts and certifies the work itself.', 'ويواصل فريقك قبول الأعمال واعتماد مستخلصاتها بنفسه.'],
      ] },
      { icon: HandshakeIcon, title: ['Owners and clients', 'الملاك والعملاء'], body: ['Share certificates and variations, not your whole system.', 'شارك المستخلصات والتغييرات، لا نظامك كله.'], points: [
        ['Review the certificates and variations you send, and respond online.', 'مراجعة المستخلصات والتغييرات التي ترسلها، والرد عليها إلكترونياً.'],
        ['See site photos from their project.', 'الاطلاع على صور الموقع الخاصة بمشروعهم.'],
        ['Print the client payment certificate in English or Arabic.', 'طباعة مستخلص الدفع للعميل بالعربية أو الإنجليزية.'],
      ] },
    ],
    controlTitle: ['Your team stays in control.', 'يبقى القرار لفريقك.'],
    controls: [
      ['Nothing is shared by default. Access is granted per contact and per project.', 'لا يُشارك شيء تلقائياً، وتُمنح الصلاحية لكل جهة اتصال ولكل مشروع.'],
      ['Removing access withdraws the portal user’s documents, links and files together.', 'سحب الصلاحية يسحب مستندات مستخدم البوابة وروابطه وملفاته معاً.'],
      ['Responses and draft bills are reviewed by your team. Approval, posting and payment stay internal steps.', 'يراجع فريقك الردود ومسودات الفواتير، وتبقى الاعتمادات والترحيل والدفع خطوات داخلية.'],
      ['In the demo, switch to a supplier or consultant view to see exactly what they see.', 'في العرض التجريبي، انتقل إلى واجهة المورد أو الاستشاري لترى ما يراه بالضبط.'],
    ],
    related: [['quality-documents', 'Quality, HSE & documents', 'الجودة والسلامة والمستندات'], ['workflow.commercial-certificates-variations', 'Certificates & variations', 'المستخلصات والتغييرات'], ['workflow.procurement-site-operations', 'Procurement & site', 'المشتريات والموقع']],
    demo: 'commercial-certificates-variations',
  },
  'data-migration': {
    label: ['IMPLEMENTATION & DATA CENTRE', 'مركز التهيئة والبيانات'],
    title: ['Move from Excel without retyping.', 'انتقل من Excel دون إعادة الإدخال.'],
    intro: ['The Implementation & Data Centre brings your existing spreadsheets into JAKH through one controlled path: download the workbook, fill it in, check every row, review and import. Ordinary data entry stays available.', 'ينقل مركز التهيئة والبيانات جداولك الحالية إلى JAKH عبر مسار واحد مضبوط: نزّل المصنف، واملأه، وتحقق من كل صف، وراجع، ثم استورد. ويبقى الإدخال العادي متاحاً.'],
    figure: { name: 'data-centre', alt: ['Implementation & Data Centre library with workbooks by area, using fictional records', 'مكتبة مركز التهيئة والبيانات مع المصنفات حسب المجال، ببيانات توضيحية'] },
    steps: [
      [['Choose the dataset', 'اختر مجموعة البيانات'], ['Pick an area and dataset from the library. What you see follows your permissions.', 'اختر المجال ومجموعة البيانات من المكتبة، ويتبع ما تراه صلاحياتك.']],
      [['Download the workbook', 'نزّل المصنف'], ['Each workbook is bilingual. Its guide explains the headings, keys and the records it depends on.', 'كل مصنف ثنائي اللغة، ويشرح دليله العناوين والمفاتيح والسجلات التي يعتمد عليها.']],
      [['Fill it in and upload', 'املأه وارفعه'], ['Formulas, unexpected sheets and oversized files are refused before anything is read.', 'تُرفض الصيغ والأوراق غير المتوقعة والملفات الكبيرة جداً قبل قراءة أي بيانات.']],
      [['Check and correct', 'تحقّق وصحّح'], ['JAKH checks every row and gives you a corrections file for any row that needs attention.', 'يتحقق JAKH من كل صف ويعطيك ملف تصحيحات لأي صف يحتاج إلى معالجة.']],
      [['Review the batch', 'راجع الدفعة'], ['Review before importing. Changing the file or the selection cancels the review.', 'راجع قبل الاستيراد، وأي تغيير في الملف أو الاختيار يلغي المراجعة.']],
      [['Import all or nothing', 'استورد الكل أو لا شيء'], ['Each batch is imported as one job: every row or none. The completed history cannot be edited.', 'تُستورد كل دفعة كمهمة واحدة: كل الصفوف أو لا شيء، ولا يمكن تعديل السجل بعد اكتماله.']],
    ],
    controlTitle: ['What stays protected.', 'ما يبقى محمياً.'],
    controls: [
      ['Importing needs the same create and edit permissions, and the same company, as entering the record by hand.', 'يتطلب الاستيراد صلاحيات الإنشاء والتعديل نفسها، والشركة نفسها، كما في الإدخال اليدوي.'],
      ['Approvals, posting, opening stock validation and payments keep their normal controls. They are never bulk-loaded.', 'تحتفظ الاعتمادات والترحيل وتأكيد المخزون الافتتاحي والدفعات بضوابطها المعتادة، ولا تُحمّل دفعة واحدة.'],
      ['Blank optional cells keep existing values, and archived codes do not create duplicates.', 'الخلايا الاختيارية الفارغة تحافظ على القيم الحالية، والرموز المؤرشفة لا تُنشئ تكرارات.'],
      ['Uploads and row messages stay private to the person preparing them.', 'تبقى الملفات المرفوعة ورسائل الصفوف خاصة بمن يُعدّها.'],
      ['An AI app connected through MCP, if the person allows it, can only prepare drafts that go through this same review.', 'لا يستطيع تطبيق الذكاء الاصطناعي المتصل عبر MCP، إذا سمح له الشخص، إلا إعداد مسودات تمر بالمراجعة نفسها.'],
    ],
    note: ['BOQ workbooks and CRM data have their own review screens in the same library. Schedule progress from Primavera P6 or MS Project, and labour cost from Jisr, come in as files through agreed mappings, not live connections. Where a dataset has no workbook yet, the library says so and points to guided entry.', 'لجداول الكميات وبيانات إدارة العملاء شاشات مراجعة خاصة بها في المكتبة نفسها. ويصل تقدم الجدول الزمني من Primavera P6 أو MS Project، وتكلفة العمالة من جسر، كملفات عبر مطابقات متفق عليها، لا عبر ربط مباشر. وإذا لم يتوفر بعد مصنف لمجموعة بيانات، توضح المكتبة ذلك وتوجّهك إلى الإدخال الموجّه.'],
    related: [['implementation', 'Implementation process', 'إجراءات التنفيذ'], ['workflow.tendering-estimating', 'Tendering & estimating', 'المناقصات والتقدير'], ['demo', 'Request a demo', 'اطلب عرضاً توضيحياً']],
    demo: '',
  },
  'quality-documents': {
    label: ['QUALITY, HSE & DOCUMENTS', 'الجودة والسلامة والمستندات'],
    title: ['Quality, safety and documents on the same project record.', 'الجودة والسلامة والمستندات على سجل المشروع نفسه.'],
    intro: ['Drawings, inspections, permits and site records sit with the project, its WBS and the consultant’s response, so the evidence is there when you certify, close out or answer a question.', 'تبقى المخططات والفحوصات والتصاريح وسجلات الموقع مع المشروع وهيكل تجزئة العمل ورد الاستشاري، فتجد الأدلة حاضرة عند إصدار المستخلص أو الإقفال أو الرد على أي استفسار.'],
    groups: [
      { icon: ClipboardTextIcon, title: ['RFIs and submittals', 'طلبات الاستيضاح والمستندات المقدَّمة'], body: ['See whose turn it is.', 'اعرف على من يقع الدور.'], points: [
        ['RFI and submittal registers that show who must act next.', 'سجلات لطلبات الاستيضاح والمستندات المقدَّمة تبيّن من عليه التصرف التالي.'],
        ['The consultant answers and codes them through the portal.', 'يرد الاستشاري عليها ويمنحها رموز الاعتماد عبر البوابة.'],
        ['A review-turnaround report.', 'تقرير لمدة المراجعة.'],
      ] },
      { icon: SealCheckIcon, title: ['Inspections and NCRs', 'الفحوصات وتقارير عدم المطابقة'], body: ['From the delivery to the installed item.', 'من التوريد إلى البند المركّب.'], points: [
        ['Inspections, non-conformance reports and corrective actions.', 'فحوصات وتقارير عدم مطابقة وإجراءات تصحيحية.'],
        ['Deliveries held until quality release; installations recorded with their lot or serial number.', 'توقيف التوريدات حتى الإفراج من الجودة، وتسجيل التركيبات برقم الدفعة أو الرقم التسلسلي.'],
        ['Rejected items followed through replacement or scrap.', 'متابعة البنود المرفوضة حتى الاستبدال أو الإتلاف.'],
      ] },
      { icon: FirstAidKitIcon, title: ['Health, safety and environment', 'الصحة والسلامة والبيئة'], body: ['Safety records on the same project.', 'سجلات السلامة على المشروع نفسه.'], points: [
        ['Permits to work, incidents and risk assessments.', 'تصاريح العمل والحوادث وتقييمات المخاطر.'],
        ['Corrective actions followed to closure.', 'متابعة الإجراءات التصحيحية حتى الإغلاق.'],
        ['An HSE statistics report.', 'تقرير إحصاءات الصحة والسلامة والبيئة.'],
      ] },
      { icon: CameraIcon, title: ['Site records', 'سجلات الموقع'], body: ['Recorded where the work happens.', 'تُسجّل حيث يجري العمل.'], points: [
        ['Daily site diaries linked to the project and WBS.', 'يوميات موقع مرتبطة بالمشروع وهيكل تجزئة العمل.'],
        ['Site receipts entered from a phone browser, with a photo of the delivery note.', 'استلامات الموقع من متصفح الهاتف مع صورة مذكرة التسليم.'],
        ['Snag lists with photos.', 'قوائم ملاحظات مع الصور.'],
      ] },
      { icon: ListChecksIcon, title: ['Mobilisation and closeout', 'التجهيز والإقفال'], body: ['Start and finish with a checklist.', 'ابدأ وأنهِ بقائمة تحقق.'], points: [
        ['Mobilisation plans with their tasks.', 'خطط تجهيز مع مهامها.'],
        ['Closeout reviews of outstanding certificates, retention and field evidence before the final account.', 'مراجعات إقفال للمستخلصات المعلّقة والمحتجزات وأدلة الموقع قبل الحساب الختامي.'],
        ['Records stay linked for later questions and claims.', 'تبقى السجلات مترابطة لأي استفسارات أو مطالبات لاحقة.'],
      ] },
    ],
    figure: { name: 'quality', alt: ['Quality & HSE actions: inspections, NCRs and risk assessments by project, using fictional records', 'إجراءات الجودة والسلامة: الفحوصات وتقارير عدم المطابقة وتقييمات المخاطر حسب المشروع، ببيانات توضيحية'] },
    related: [['portals', 'Portals', 'البوابات'], ['workflow.procurement-site-operations', 'Procurement & site', 'المشتريات والموقع'], ['workflow.projects-contracts', 'Projects & contracts', 'المشاريع والعقود']],
    demo: 'projects-contracts',
  },
};

const DOCUMENT_CONTROL_FEATURES = [
  [FileTextIcon, ['Revision tracking', 'تتبّع الإصدارات'], [
    'See which drawings and documents are current, superseded or issued for construction. Link drawings to BOQ items and get a warning when a superseded revision is used.',
    'اعرف أي المخططات والمستندات سارية أو مستبدلة أو صادرة للتنفيذ. اربط المخططات ببنود جدول الكميات وتلقَّ تنبيهاً عند استخدام إصدار مستبدل.',
  ]],
  [EnvelopeSimpleIcon, ['Automatic email capture', 'التقاط البريد الإلكتروني تلقائياً'], [
    'Automatically capture incoming messages from a configured project mailbox. The correspondence register keeps the original email and its attachments with the project.',
    'التقط الرسائل الواردة تلقائياً من صندوق البريد المهيّأ للمشروع. يحتفظ سجل المراسلات بالرسالة الأصلية ومرفقاتها ضمن المشروع.',
  ]],
  [ListChecksIcon, ['Configurable multi-step approvals', 'اعتمادات متعددة المراحل قابلة للتهيئة'], [
    'Set the order of review steps and assign the approvers for each step. See who needs to act and review the recorded decisions and comments before issuing documents.',
    'حدّد ترتيب مراحل المراجعة وعيّن المعتمدين لكل مرحلة. تابع من عليه اتخاذ الإجراء وراجع القرارات والتعليقات المسجّلة قبل إصدار المستندات.',
  ]],
  [PaperPlaneTiltIcon, ['Portal transmittals with acknowledgements', 'إرسال المستندات عبر البوابة مع إقرارات الاستلام'], [
    'Issue specific document revisions to authorised recipients in the JAKH portal. Recipients can download the issued files and acknowledge receipt, which JAKH records against the transmittal.',
    'أرسل إصدارات محددة من المستندات إلى المستلمين المخوّلين عبر بوابة JAKH. يمكنهم تنزيل الملفات الصادرة والإقرار باستلامها، ويُحفظ الإقرار في سجل الإرسال.',
  ]],
];

function DocumentControlSection({ locale }) {
  return <section className="container plant-section capability-groups" id="document-management" aria-labelledby="document-management-title">
    <div className="plant-heading">
      <h2 id="document-management-title">{pick(locale, ['Document Management & Control', 'إدارة المستندات وضبطها'])}</h2>
      <p>{pick(locale, ['JAKH ERP includes a built-in document management system (DMS) for construction projects. Track drawings, controlled documents and project correspondence from receipt through approval, issue and acknowledgement.', 'يتضمّن JAKH ERP نظاماً مدمجاً لإدارة مستندات مشاريع المقاولات (DMS). تابع المخططات والمستندات المضبوطة ومراسلات المشروع من ورودها إلى اعتمادها وإصدارها وتأكيد استلامها.'])}</p>
    </div>
    <div className="plant-grid">{DOCUMENT_CONTROL_FEATURES.map(([Icon, title, body]) => <article key={title[0]}>
      <Icon size={28} aria-hidden="true"/>
      <h3>{pick(locale, title)}</h3>
      <p>{pick(locale, body)}</p>
    </article>)}</div>
  </section>;
}

function Arrow() { return <ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/>; }
function Figure({ locale, figure, labels }) {
  return <figure className="product-figure capability-figure"><img {...screenImage(figure.name, locale)} loading="eager" decoding="async" alt={pick(locale, figure.alt)}/><figcaption><span>{labels.demoData}</span><a href={fullScreen(figure.name, locale)} target="_blank" rel="noopener noreferrer">{labels.viewFull}</a></figcaption></figure>;
}

export function CapabilityContent({ page, labels }) {
  const locale = page.locale, content = CAPABILITY_PAGES[page.key];
  return <>
    {page.key === 'quality-documents' && <DocumentControlSection locale={locale}/>}
    {content.figure && <section className="container capability-hero-figure"><Figure locale={locale} figure={content.figure} labels={labels}/></section>}
    {content.steps && <section className="process-section"><div className="container"><ol className="capability-steps">{content.steps.map(([title, body], index) => <li key={title[0]}><span className="step-number">{String(index + 1).padStart(2, '0')}</span><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p></li>)}</ol></div></section>}
    {content.groups && <section className="container plant-section capability-groups"><div className="plant-grid">{content.groups.map(({ icon: Icon, title, body, points }) => <article key={title[0]}><Icon size={28} aria-hidden="true"/><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p><ul className="plant-points">{points.map(point => <li key={point[0]}>{pick(locale, point)}</li>)}</ul></article>)}</div></section>}
    {content.controls && <section className="container capability-section"><div><p className="eyebrow">{locale === 'ar' ? 'الضوابط' : 'CONTROLS'}</p><h2>{pick(locale, content.controlTitle)}</h2></div><ul className="capability-list">{content.controls.map(item => <li key={item[0]}>{locale === 'ar' ? <LockIcon size={24}/> : <ShieldCheckIcon size={24}/>}<span>{pick(locale, item)}</span></li>)}</ul></section>}
    {content.note && <section className="container"><p className="plant-note capability-note"><WarningIcon size={20} aria-hidden="true"/> {pick(locale, content.note)}</p></section>}
    <section className="container connected-pages"><h2>{locale === 'ar' ? 'صفحات مرتبطة' : 'Related pages'}</h2><div>{content.related.map(([key, en, ar]) => <a className="text-link" key={key} href={url(locale, key)}>{locale === 'ar' ? ar : en}<Arrow/></a>)}</div></section>
  </>;
}

export function PlantPage({ page, labels }) {
  const locale = page.locale;
  return <>
    <section className="container capability-hero-figure"><figure className="product-figure capability-figure"><img {...screenImage('plant', locale)} loading="eager" decoding="async" alt={locale === 'ar' ? 'لوحة الآليات والمعدات في JAKH ببيانات توضيحية' : 'JAKH plant and equipment dashboard with fictional records'}/><figcaption><span>{labels.demoData}</span><a href={fullScreen('plant', locale)} target="_blank" rel="noopener noreferrer">{labels.viewFull}</a></figcaption></figure></section>
    <PlantSection locale={locale}/>
    <section className="container connected-pages"><h2>{locale === 'ar' ? 'صفحات مرتبطة' : 'Related pages'}</h2><div><a className="text-link" href={url(locale, 'workflow.procurement-site-operations')}>{locale === 'ar' ? 'المشتريات والموقع' : 'Procurement & site'}<Arrow/></a><a className="text-link" href={url(locale, 'workflow.cost-control-finance-reporting')}>{locale === 'ar' ? 'رقابة التكلفة والمالية' : 'Cost control & finance'}<Arrow/></a><a className="text-link" href={`${url(locale, 'roles')}#supply`}>{locale === 'ar' ? 'المسميات الوظيفية والصلاحيات' : 'Job titles and access'}<Arrow/></a></div></section>
  </>;
}

// Owner-confirmed live releases only (deploy/CURRENT-RELEASE.md and START-HERE.md). Never list a
// prepared, rehearsed or pending release here. Dates are UAE dates of the owner's confirmation.
export const RELEASE_NOTES = [
  ['2026-11-15', ['AI review on every screen, checks only', 'مراجعة بالذكاء الاصطناعي في كل شاشة، فحوص فقط'], [
    ['A review button on every screen runs JAKH’s fixed checks on what you can see and lists what needs attention. No AI model is called and nothing leaves the system.', 'زر مراجعة في كل شاشة يشغّل فحوص JAKH الثابتة على ما تراه ويعرض ما يحتاج إلى انتباه، دون استدعاء أي نموذج ذكاء اصطناعي ودون أن يخرج شيء من النظام.'],
    ['Read-only, and off until a company administrator switches it on in Settings.', 'للقراءة فقط، ومتوقفة حتى يشغّلها مسؤول الشركة من الإعدادات.'],
  ]],
  ['2026-11-15', ['New icons and a top bar for smaller screens', 'أيقونات جديدة وشريط علوي يناسب الشاشات الأصغر'], [['Every app has a JAKH icon in the Apps list, module pages, activity menu and notifications. Navigation and menu search results show module icons, and the top bar fits smaller screens.', 'لكل تطبيق رمز JAKH في قائمة التطبيقات وصفحات الوحدات وقائمة الأنشطة والإشعارات. وتظهر رموز الوحدات في التنقل ونتائج البحث في القوائم، ويناسب الشريط العلوي الشاشات الأصغر.']]],
  ['2026-11-14', ['A fuller demo company', 'شركة تجريبية أكثر اكتمالاً'], [['The demo company gained connected examples for material plans, portals, finance and reviews, and its plant, mobilisation, fixed-asset, overhead, landed-cost and expense reports now show sample data. A new customer installation still starts empty.', 'أضيفت إلى الشركة التجريبية أمثلة مترابطة لخطط المواد والبوابات والمالية والمراجعات، وأصبحت تقارير الآليات والتجهيز والأصول الثابتة والمصاريف العامة وتكاليف الاستيراد والمصروفات فيها تعرض بيانات نموذجية. ويظل نظام العميل الجديد يبدأ فارغاً.']]],
  ['2026-11-14', ['Timesheet analysis by WBS', 'تحليل سجلات الوقت حسب هيكل تجزئة العمل'], [['Timesheet analysis can be grouped by WBS item.', 'يمكن تجميع تحليل سجلات الوقت حسب بند هيكل تجزئة العمل.']]],
  ['2026-11-13', ['Portals, material lifecycle and the Data Centre', 'البوابات ودورة حياة المواد ومركز البيانات'], [
    ['Supplier and consultant portals: quotations, availability, draft bills, RFIs, submittals and inspections.', 'بوابتا الموردين والاستشاري: عروض الأسعار والتوفر ومسودات الفواتير وطلبات الاستيضاح والمستندات المقدَّمة والفحوصات.'],
    ['Material lifecycle: approved quantity plans by location, quality release, lot or serial installation and inspection history.', 'دورة حياة المواد: خطط كميات معتمدة حسب الموقع، والإفراج من الجودة، والتركيب برقم الدفعة أو الرقم التسلسلي، وسجل الفحص.'],
    ['Implementation & Data Centre: workbooks, row checks, review and all-or-nothing import.', 'مركز التهيئة والبيانات: مصنفات وفحص للصفوف ومراجعة واستيراد كامل أو لا شيء.'],
  ]],
  ['2026-11-11', ['Clearer forms and tables', 'نماذج وجداول أوضح'], [['Forms use the full width with readable labels and exact amounts, and large tables scroll instead of cutting values short, in English and Arabic.', 'تستخدم النماذج العرض الكامل مع تسميات مقروءة ومبالغ دقيقة، وتُمرَّر الجداول الكبيرة بدلاً من اقتطاع القيم، بالعربية والإنجليزية.']]],
  ['2026-10-30', ['Plant servicing and fixed assets', 'صيانة الآليات والأصول الثابتة'], [['Hour-meter servicing, repair parts from stores, a fixed asset register with depreciation, and plant job titles.', 'صيانة حسب عداد الساعات، وقطع إصلاح من المخازن، وسجل أصول ثابتة مع الإهلاك، ومسميات وظيفية للآليات.']]],
  ['2026-10-26', ['AI connections (MCP)', 'اتصالات الذكاء الاصطناعي (MCP)'], [['AI apps that support MCP can read JAKH as the signed-in person, within that person’s permissions. Read-only by default; if allowed, they can prepare draft imports for review. Every call is recorded, and the connection is set up with you.', 'تستطيع تطبيقات الذكاء الاصطناعي التي تدعم MCP قراءة JAKH بصفة المستخدم المسجّل وضمن صلاحياته. القراءة فقط هي الوضع الافتراضي، وإذا سُمح لها يمكنها إعداد مسودات استيراد للمراجعة. يُسجَّل كل طلب، ويُعدّ الربط معك.']]],
  ['2026-10-25', ['Excel templates and imports', 'قوالب Excel والاستيراد'], [['Download Excel templates and import reviewed rows.', 'تنزيل قوالب Excel واستيراد الصفوف بعد مراجعتها.']]],
  ['2026-10-24', ['Excel export for every user', 'التصدير إلى Excel لكل مستخدم'], [['Every user can export the lists they can see to Excel, and each export is recorded.', 'يستطيع كل مستخدم تصدير القوائم التي يراها إلى Excel، ويُسجَّل كل تصدير.']]],
  ['2026-10-22', ['Client and subcontractor portals, site entry and snags', 'بوابتا العملاء ومقاولي الباطن وإدخال الموقع والملاحظات'], [['Phone-browser site receipts, snag lists, the drawing register, guided project set-up and role workspaces, plus portals for clients and subcontractors.', 'استلامات الموقع من متصفح الهاتف، وقوائم الملاحظات، وسجل المخططات، والإعداد الموجّه للمشروع، ومساحات العمل حسب الدور، إضافة إلى بوابتي العملاء ومقاولي الباطن.']]],
];

// People, HR and payroll (owner, 22 November 2026): shown as part of the product, where it belongs,
// with no "new" or "next release" label. The owner asked for payroll and WPS to be listed although
// they are not on the demo yet (ERP R47; the WPS file is still being built).
export const PEOPLE_AREAS = [
  { key: 'payroll', title: ['Payroll and WPS', 'الرواتب ونظام حماية الأجور'], short: ['Monthly payroll, English and Arabic payslips and the WPS salary file.', 'رواتب شهرية وقسائم راتب عربية وإنجليزية وملف الرواتب لنظام حماية الأجور.'], points: [
    ['Monthly payroll from each employee’s dated contract: basic wage, allowances, part months, unpaid leave and approved deductions.', 'رواتب شهرية من عقد كل موظف وتواريخه: الراتب الأساسي والبدلات وأجزاء الشهر والإجازة غير المدفوعة والخصومات المعتمدة.'],
    ['HR approves and Finance posts as two separate steps, and a posted payroll can be reversed.', 'تعتمد الموارد البشرية وترحّل المالية في خطوتين منفصلتين، ويمكن عكس الرواتب المرحّلة.'],
    ['Payslips in English and Arabic, and end-of-service gratuity worked out from the contract.', 'قسائم راتب بالعربية والإنجليزية، واحتساب مكافأة نهاية الخدمة من العقد.'],
    ['The Wage Protection System (WPS) salary file, ready for your bank or exchange house.', 'ملف الرواتب لنظام حماية الأجور (WPS) جاهزاً لمصرفك أو شركة الصرافة.'],
  ] },
  { key: 'record', title: ['One record for every employee', 'سجل واحد لكل موظف'], short: ['Contract, visa and Emirates ID expiry, time off, expenses, vehicles and equipment on one page.', 'العقد وانتهاء التأشيرة والهوية الإماراتية والإجازات والمصروفات والمركبات والعهد في صفحة واحدة.'], points: [
    ['One overview per employee: contract, time off, expenses, vehicles, equipment, training and history.', 'نظرة شاملة لكل موظف: العقد والإجازات والمصروفات والمركبات والعهد والتدريب والسجل.'],
    ['Visa, work permit, Emirates ID and passport expiry dates, shown in red when expired or due soon.', 'تواريخ انتهاء التأشيرة وتصريح العمل والهوية الإماراتية وجواز السفر، وتظهر بالأحمر عند انتهائها أو اقتراب موعدها.'],
    ['UAE employment contracts with work pattern, probation, notice, leave and allowances, printed in English and Arabic.', 'عقود عمل إماراتية تشمل نمط العمل وفترة التجربة والإشعار والإجازات والبدلات، وتُطبع بالعربية والإنجليزية.'],
    ['Pay and contract details are visible to HR only.', 'تفاصيل الراتب والعقد تظهر للموارد البشرية فقط.'],
  ] },
  { key: 'leave', title: ['Leave and My team', 'الإجازات و«فريقي»'], short: ['UAE leave types, and one place where managers see their people.', 'أنواع الإجازات في الإمارات، ومكان واحد يرى فيه المدير فريقه.'], points: [
    ['UAE leave types with their rules: annual, sick, maternity, parental, bereavement, study, Hajj and unpaid leave.', 'أنواع الإجازات في الإمارات مع قواعدها: السنوية والمرضية والوضع والوالدية والحداد والدراسية والحج وغير المدفوعة.'],
    ['My team: managers see their people’s time off, expenses and equipment, and what is waiting for their approval.', '«فريقي»: يرى المدير إجازات فريقه ومصروفاتهم وعهدهم وما ينتظر اعتماده.'],
    ['Every employee requests leave, claims expenses and records time from their own account.', 'يطلب كل موظف إجازته ويقدّم مصروفاته ويسجّل وقته من حسابه.'],
  ] },
  { key: 'approvals', title: ['Approvals that keep moving', 'اعتمادات لا تتوقف'], short: ['Hand approvals to a stand-in while you are away, with a full history on every document.', 'سلّم اعتماداتك إلى من ينوب عنك أثناء غيابك، مع سجل كامل لكل مستند.'], points: [
    ['Delegation: hand your approvals to a stand-in for set dates. Nobody approves two steps of the same document.', 'التفويض: سلّم اعتماداتك إلى من ينوب عنك لفترة محددة، ولا يعتمد أحد خطوتين في المستند نفسه.'],
    ['Every document keeps its history: who created it and who approved, rejected or returned it.', 'يحتفظ كل مستند بسجله: من أنشأه ومن اعتمده أو رفضه أو أعاده.'],
    ['Dashboards show a problem number in red, and one click opens the records that explain it.', 'تعرض اللوحات رقم المشكلة بالأحمر، وبنقرة واحدة تفتح السجلات التي تفسّره.'],
  ] },
];
const PEOPLE_ICONS = { payroll: ListChecksIcon, record: FileTextIcon, leave: HandshakeIcon, approvals: ShieldCheckIcon };

// The People & payroll page body (the page intro carries the heading).
export function PeopleSection({ locale }) {
  return <section className="container plant-section people-section" id="people" aria-label={pick(locale, ['People, HR and payroll', 'الموظفون والموارد البشرية والرواتب'])}>
    <div className="plant-grid">{PEOPLE_AREAS.map(area => { const Icon = PEOPLE_ICONS[area.key]; return <article key={area.key}><Icon size={28} aria-hidden="true"/><h2>{pick(locale, area.title)}</h2><p>{pick(locale, area.short)}</p><ul className="plant-points">{area.points.map(point => <li key={point[0]}>{pick(locale, point)}</li>)}</ul></article>; })}</div>
    <p className="plant-note">{pick(locale, ['Your WPS agent, worker categories and payroll policies are confirmed with you during setup. JAKH does not pay salaries itself.', 'نحدد معك أثناء الإعداد وكيل نظام حماية الأجور وفئات العاملين وسياسات الرواتب. لا يصرف JAKH الأجور بنفسه.'])}</p>
  </section>;
}

// Platform page hub (22 November 2026): the page was about 13,000 px long. A strip of links to its
// own blocks and to the pages that carry the detail; the five workflows share one tabbed block.
const HUB = [
  ['#workflows', ['The five workflows', 'مسارات العمل الخمسة']], ['#designer', ['Forms, reports and follow-up', 'النماذج والتقارير والمتابعة']],
  ['#documentation', ['Built-in documentation', 'الوثائق داخل النظام']], ['#companies', ['Several companies', 'عدة شركات']],
];
const HUB_PAGES = [['ai', ['AI and MCP', 'الذكاء الاصطناعي و MCP']], ['people', ['People & payroll', 'الموظفون والرواتب']], ['roles', ['For every role', 'لكل دور']], ['portals', ['Portals', 'البوابات']], ['plant-equipment', ['Plant & equipment', 'الآليات والمعدات']], ['quality-documents', ['Document Management & Control', 'إدارة المستندات وضبطها'], '#document-management'], ['data-migration', ['Move from Excel', 'الانتقال من Excel']]];
export function PlatformHub({ locale }) {
  return <nav className="container platform-hub" aria-label={pick(locale, ['Platform contents', 'محتويات المنصة'])}>
    <div><p className="eyebrow">{pick(locale, ['ON THIS PAGE', 'في هذه الصفحة'])}</p><ul>{HUB.map(([hash, label]) => <li key={hash}><a href={hash}>{pick(locale, label)}</a></li>)}</ul></div>
    <div><p className="eyebrow">{pick(locale, ['ON THEIR OWN PAGES', 'في صفحات مستقلة'])}</p><ul>{HUB_PAGES.map(([key, label, hash = '']) => <li key={key}><a href={url(locale, key) + hash}>{pick(locale, label)}<ArrowRightIcon className="direction-arrow" size={15} aria-hidden="true"/></a></li>)}</ul></div>
  </nav>;
}

// Homepage: the same four areas as short cards that open the People & payroll page.
export function PeopleTeaser({ locale, href }) {
  return <section className="container people-teaser" aria-labelledby="people-teaser-title">
    <div className="people-teaser-copy"><p className="eyebrow">{pick(locale, ['PEOPLE AND PAYROLL', 'الموظفون والرواتب'])}</p><h2 id="people-teaser-title">{pick(locale, ['HR, payroll and WPS, connected to your projects.', 'الموارد البشرية والرواتب ونظام حماية الأجور، مرتبطة بمشاريعك.'])}</h2><p>{pick(locale, ['Employee records, UAE leave and contracts, payslips and the WPS salary file, in English and Arabic.', 'سجلات الموظفين والإجازات والعقود وفق أنظمة الإمارات، وقسائم الراتب وملف الرواتب لنظام حماية الأجور، بالعربية والإنجليزية.'])}</p><a className="text-link" href={href}>{pick(locale, ['See people and payroll', 'اطّلع على الموظفين والرواتب'])}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div>
    <ol className="people-ladder">{PEOPLE_AREAS.map(area => <li key={area.key}><span className="ladder-name">{pick(locale, area.title)}</span><span className="ladder-users">{pick(locale, area.short)}</span></li>)}</ol>
  </section>;
}

export function ChangelogContent({ locale }) {
  const format = date => new Intl.DateTimeFormat(locale === 'ar' ? 'ar-AE' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${date}T00:00:00Z`));
  return <section className="container release-notes"><p className="release-notes-intro">{locale === 'ar' ? 'نذكر هنا الإصدارات المتاحة فعلياً على العرض التجريبي فقط، الأحدث أولاً. وتُراجع متطلبات كل عميل وتُقبل أثناء التنفيذ.' : 'Only releases that are live on the demo are listed, newest first. Each customer’s requirements are still reviewed and accepted during implementation.'}</p><ol>{RELEASE_NOTES.map(([date, title, items]) => <li key={`${date}-${title[0]}`}><time dateTime={date}>{format(date)}</time><div><h2>{pick(locale, title)}</h2><ul>{items.map(item => <li key={item[0]}><CheckCircleIcon size={18} aria-hidden="true"/><span>{pick(locale, item)}</span></li>)}</ul></div></li>)}</ol></section>;
}

export const CAPABILITY_ICONS = { portals: HandshakeIcon, 'data-migration': FileXlsIcon, 'quality-documents': SealCheckIcon };

// Procurement & site page (R14): the material lifecycle deployed in R28 and a pointer to the
// plant page that now holds the former plant section.
const MATERIAL_STEPS = [
  [['Plan the quantity', 'خطّط الكمية'], ['Approve material quantities by floor, zone or location, traced to the BOQ, the approved estimate, rates and waste allowance.', 'اعتمد كميات المواد حسب الطابق أو المنطقة أو الموقع، مع ربطها بجدول الكميات والدراسة المعتمدة والأسعار ونسبة الهدر.']],
  [['Release on quality', 'أفرج بعد الجودة'], ['Hold a delivery until it passes its quality check; rejected items stay visible.', 'أوقف التوريد حتى يجتاز فحص الجودة، وتبقى البنود المرفوضة ظاهرة.']],
  [['Install with a serial', 'ركّب مع الرقم التسلسلي'], ['Record which lot or serial number was installed, and where.', 'سجّل رقم الدفعة أو الرقم التسلسلي الذي رُكّب ومكان تركيبه.']],
  [['Inspect and replace', 'افحص واستبدل'], ['Keep every inspection, rejection, replacement and scrap on the record, with stock and accounting controls underneath.', 'احتفظ بكل فحص ورفض واستبدال وإتلاف على السجل، مع بقاء ضوابط المخزون والمحاسبة.']],
];

export function MaterialLifecycleSection({ locale }) {
  return <section className="container plant-section material-lifecycle" id="material-lifecycle">
    <div className="plant-heading"><p className="eyebrow">{locale === 'ar' ? 'دورة حياة المواد' : 'MATERIAL LIFECYCLE'}</p><h2>{locale === 'ar' ? 'من كمية جدول الكميات إلى البند المركّب والمفحوص.' : 'From the BOQ quantity to the installed, inspected item.'}</h2><p>{locale === 'ar' ? 'للمواد التي تحتاج إلى تتبع دقيق، مثل النوافذ أو المعدات، تابع كل بند من الكمية المعتمدة إلى التركيب والفحص.' : 'For materials that need close tracking, such as windows or equipment, follow each item from the approved quantity to installation and inspection.'}</p></div>
    <ol className="capability-steps">{MATERIAL_STEPS.map(([title, body], index) => <li key={title[0]}><span className="step-number">{String(index + 1).padStart(2, '0')}</span><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p></li>)}</ol>
    <div className="capability-teaser"><div><h3>{locale === 'ar' ? 'الآليات والمعدات والأسطول' : 'Plant, equipment and fleet'}</h3><p>{locale === 'ar' ? 'احجز الآليات للمشروع، وتابع الصيانة حسب عداد الساعات والإصلاحات والمركبات والأصول الثابتة.' : 'Book plant to the job, and follow servicing by hour meter, repairs, vehicles and fixed assets.'}</p></div><a className="text-link" href={url(locale, 'plant-equipment')}>{locale === 'ar' ? 'تعرّف على الآليات والمعدات' : 'See plant and equipment'}<Arrow/></a></div>
  </section>;
}

// Demo page (R14): what a prospect gets after the qualification call (docs/DEMO-ACCESS.md: the
// owner grants a personal sign-in for 1-14 days as a Construction Director in the sample company,
// with View as for prepared job titles and portal users; banner, nightly reset, no outgoing e-mail).
const DEMO_OFFER = [
  [['Your own sign-in', 'تسجيل دخول خاص بك'], ['After the call we give you your own sign-in to a sample contracting company in Dubai, with about a year of connected project history, for up to two weeks.', 'بعد المكالمة نمنحك تسجيل دخول خاصاً بك إلى شركة مقاولات تجريبية في دبي، مع سجل مشاريع مترابط لنحو عام، لمدة تصل إلى أسبوعين.']],
  [['Every job title', 'كل المسميات الوظيفية'], ['Switch between job titles such as estimator, quantity surveyor, project manager, storekeeper and accountant, or see what a supplier or the consultant sees.', 'انتقل بين المسميات الوظيفية مثل مهندس التكاليف والتقدير ومهندس حصر الكميات ومدير المشروع وأمين المخزن والمحاسب، أو اطّلع على ما يراه المورد أو الاستشاري.']],
  [['Safe to try', 'تجربة آمنة'], ['The sample data is shared with other visitors and reset every night, and no e-mail leaves the demo. Please do not enter real business information.', 'البيانات التجريبية مشتركة مع زوار آخرين ويُعاد ضبطها كل ليلة، ولا يُرسل أي بريد من العرض التجريبي. يرجى عدم إدخال معلومات أعمال حقيقية.']],
];

export function DemoOffer({ locale }) {
  return <section className="container demo-offer" aria-labelledby="demo-offer-title"><p className="eyebrow">{locale === 'ar' ? 'بعد العرض' : 'AFTER THE DEMO'}</p><h2 id="demo-offer-title">{locale === 'ar' ? 'بعد المكالمة، استكشف JAKH بنفسك.' : 'After the call, explore JAKH yourself.'}</h2><ul>{DEMO_OFFER.map(([title, body]) => <li key={title[0]}><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p></li>)}</ul></section>;
}

// Platform page and homepage (R14 owner request "mention AI and MCP"; R15 status correction).
// AI connections (jakh_mcp): live since r8/r11 on the demo for leads, OAuth endpoints checked live,
// full flow proven on a synthetic copy, a real AI app on the demo not yet recorded
// (deploy/CURRENT-RELEASE.md, docs/MCP.md). AI review (jakh_ai 20.0.1.4.1): released in checks-only
// mode by R38, live since 15 November 2026 12:09 UTC (handover/ai-review-checks-only-2026-11-15):
// fixed checks only, no model call, no key, nothing leaves the system, read-only, off until a
// company administrator switches it on. The AI summary (a connected provider) is NOT live: describe
// it only as optional and set up later with the customer. Do not say it can be tried on the demo
// until the owner confirms the demo switch is on.
const AI_CARDS = [
  { status: ['Available · set up with you', 'متاح · يُعدّ معك'], title: ['AI connections (MCP)', 'اتصالات الذكاء الاصطناعي (MCP)'],
    body: ['AI apps that support MCP connectors can read JAKH as the person who signs in. They see only what that person’s job title can see, and every question is recorded in the business audit.', 'تستطيع تطبيقات الذكاء الاصطناعي التي تدعم موصلات MCP قراءة JAKH بصفة الشخص الذي يسجّل الدخول. لا ترى إلا ما يسمح به مسماه الوظيفي، ويُسجَّل كل سؤال في سجل تدقيق الأعمال.'],
    points: [
      ['Read-only by default. If the person allows it, the app can prepare draft imports that go through the same review as an Excel upload. It never approves, posts, pays or deletes.', 'للقراءة فقط افتراضياً. وإذا سمح الشخص بذلك، يمكن للتطبيق إعداد مسودات استيراد تمر بالمراجعة نفسها التي يمر بها ملف Excel، ولا يعتمد أو يرحّل أو يدفع أو يحذف أبداً.'],
      ['An administrator can switch AI connections off.', 'يمكن للمسؤول إيقاف اتصالات الذكاء الاصطناعي.'],
      ['On a customer system they work while the subscription is active. Leads with demo access can try them on the demo.', 'تعمل على نظام العميل ما دام الاشتراك سارياً، ويمكن للعملاء المحتملين الذين لديهم دخول إلى العرض التجريبي تجربتها.'],
      ['The connection to the AI app you choose is set up and checked with you during implementation.', 'يُعدّ الاتصال بتطبيق الذكاء الاصطناعي الذي تختاره ويُتحقق منه معك أثناء التنفيذ.'],
    ] },
  { status: ['Released · checks only', 'متاحة · فحوص فقط'], title: ['AI review on every screen', 'مراجعة بالذكاء الاصطناعي في كل شاشة'],
    body: ['A review button on every screen runs JAKH’s fixed checks on what you can see and lists what needs attention.', 'زر مراجعة في كل شاشة يشغّل فحوص JAKH الثابتة على ما تراه، ويعرض ما يحتاج إلى انتباه.'],
    points: [
      ['Checks only: no AI model is called, no API key is used and nothing leaves your system.', 'فحوص فقط: لا يُستدعى أي نموذج ذكاء اصطناعي، ولا يُستخدم أي مفتاح API، ولا يخرج شيء من نظامك.'],
      ['Read-only: it never approves, posts, pays or changes a record.', 'للقراءة فقط: لا يعتمد أو يرحّل أو يدفع أو يغيّر أي سجل.'],
      ['Off until a company administrator switches it on in Settings.', 'متوقفة حتى يشغّلها مسؤول الشركة من الإعدادات.'],
      ['Optional, later: an AI summary from an AI provider your company connects, set up with you after your company reviews what would be sent.', 'اختياري لاحقاً: ملخص بالذكاء الاصطناعي من مزوّد تربطه شركتك، يُعدّ معك بعد أن تراجع شركتك ما سيُرسل.'],
    ] },
];

// Multi-company (owner request, 15 November 2026: "mention in the website multi company
// management"). Evidence: the ERP's built-in multi-company support plus JAKH tests in addons/*/tests, e.g.
// test_dashboard_keeps_each_company_currency_and_drilldown_totals_separate,
// test_cross_company_selection_refused, test_company_limited_admin_cannot_remove_foreign_existing_memberships,
// test_cfo_administers_accounting_and_sets_company_lock_dates_on_the_audited_screen; the live demo has two
// companies. Do not claim consolidation, inter-company billing or per-company terms.
const COMPANY_POINTS = [
  [['Switch company from the top bar, or work in several companies at once when your access allows it.', 'بدّل الشركة من الشريط العلوي، أو اعمل في عدة شركات معاً إذا سمحت صلاحياتك بذلك.']],
  [['Each company keeps its own records, currency and accounting lock dates.', 'تحتفظ كل شركة بسجلاتها وعملتها وتواريخ الإقفال المحاسبي الخاصة بها.']],
  [['Dashboards and reports follow the companies you select, with each company’s currency kept separate.', 'تتبع لوحات البيانات والتقارير الشركات التي تختارها، مع فصل عملة كل شركة.']],
  [['People see only the companies they are given, and an administrator can be limited to one company.', 'لا يرى المستخدمون إلا الشركات الممنوحة لهم، ويمكن قصر صلاحيات المسؤول على شركة واحدة.']],
  [['JAKH refuses to link one company’s records to another company’s project.', 'يرفض JAKH ربط سجلات شركة بمشروع شركة أخرى.']],
];

export function CompaniesSection({ locale }) {
  const ar = locale === 'ar';
  return <section className="container plant-section companies-section" id="companies" aria-labelledby="companies-title">
    <div className="plant-heading"><p className="eyebrow">{ar ? 'عدة شركات في نظام واحد' : 'SEVERAL COMPANIES, ONE SYSTEM'}</p><h2 id="companies-title">{ar ? 'أدر كل شركة على حدة، في نظام JAKH واحد.' : 'Run each company separately, in one JAKH.'}</h2><p>{ar ? 'لمجموعات المقاولات التي تضم مقاولاً رئيسياً وشركات شقيقة، مثل التشطيبات أو الأعمال الكهروميكانيكية أو تأجير المعدات.' : 'For contracting groups with a main contractor and sister companies, such as fit-out, MEP or plant hire.'}</p></div>
    <ul className="capability-list">{COMPANY_POINTS.map(([point]) => <li key={point[0]}><CheckCircleIcon size={24} aria-hidden="true"/><span>{pick(locale, point)}</span></li>)}</ul>
  </section>;
}

// Platform page: a short AI block that opens the AI page (the detail lives in src/ai-experience.jsx).
export function AiSection({ locale }) {
  return <section className="container plant-section ai-section" id="ai" aria-labelledby="ai-title">
    <div className="plant-heading"><p className="eyebrow">{locale === 'ar' ? 'الذكاء الاصطناعي ضمن صلاحياتك' : 'AI, WITHIN YOUR PERMISSIONS'}</p><h2 id="ai-title">{locale === 'ar' ? 'استخدم مساعد الذكاء الاصطناعي مع JAKH دون أن تمنحه المفاتيح.' : 'Use your AI assistant with JAKH, without handing it the keys.'}</h2><p>{locale === 'ar' ? 'يبقى القرار لفريقك: الذكاء الاصطناعي يقرأ ويقترح، والأشخاص يعتمدون ويرحّلون ويدفعون.' : 'Your team stays in charge: AI reads and suggests, while people approve, post and pay.'}</p></div>
    <div className="plant-grid">{AI_CARDS.map(card => <article key={card.title[0]}><SparkleIcon size={28} aria-hidden="true"/><p className="eyebrow ai-status">{pick(locale, card.status)}</p><h3>{pick(locale, card.title)}</h3><p>{pick(locale, card.body)}</p></article>)}</div>
    <a className="text-link" href={url(locale, 'ai')}>{locale === 'ar' ? 'اطّلع على طريقة عمل الذكاء الاصطناعي في JAKH' : 'See how AI works in JAKH'}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a>
  </section>;
}
