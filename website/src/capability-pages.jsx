import { ArrowRightIcon, CameraIcon, CheckCircleIcon, ClipboardTextIcon, EyeIcon, FileTextIcon, FileXlsIcon, FirstAidKitIcon, HandshakeIcon, HardHatIcon, ListChecksIcon, LockIcon, PackageIcon, SealCheckIcon, ShieldCheckIcon, SparkleIcon, WarningIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { PlantSection } from './plant-experience.jsx';

// Website R14 (15 November 2026). Every statement below follows evidence recorded for the live
// R34 demo or an earlier live release; see handover/website-value-review-2026-11-15/README.md.
// Supplier and consultant portals: R28, rechecked through View as on R30/R31. Client and
// subcontractor portals: r5. Implementation & Data Centre: R28 (library live; import path proven
// on a synthetic copy). Quality/HSE/document control: jakh_assurance, jakh_operations, jakh_portal.
// Do not add AI review, meeting recording, payroll, WPS or tax-compliance claims here.
const url = (locale, key) => pageById(`${locale}.${key}`).path;
const pick = (locale, value) => Array.isArray(value) ? value[locale === 'ar' ? 1 : 0] : value;

export const CAPABILITY_PAGES = {
  portals: {
    label: ['PORTALS', 'البوابات'],
    title: ['Bring the consultant, suppliers and clients into the same records.', 'أشرك الاستشاري والموردين والعملاء في السجلات نفسها.'],
    intro: ['Outside parties work in their own JAKH portal, in English or Arabic. Each one sees only the projects and records you grant, and every response lands on the record your team already uses.', 'تعمل الأطراف الخارجية في بوابة JAKH خاصة بها، بالعربية أو الإنجليزية. لا يرى كل طرف إلا المشاريع والسجلات التي تمنحه إياها، وتصل كل إجابة إلى السجل الذي يستخدمه فريقك أصلاً.'],
    figure: { file: 'product-portal-consultant-ar-20261115.webp', width: 852, height: 532, alt: ['Consultant portal in Arabic: an installation inspection with its evidence and decision, using fictional records', 'بوابة الاستشاري: فحص تركيب مع أدلته وقراره، ببيانات توضيحية'] },
    groups: [
      { icon: EyeIcon, title: ['The consultant (the Engineer)', 'الاستشاري (المهندس)'], body: ['Technical approvals without long e-mail chains.', 'اعتمادات فنية دون سلاسل بريد طويلة.'], points: [
        ['Answer RFIs and code submittals online. Your team sees whose turn it is.', 'الرد على طلبات الاستيضاح وتصنيف المستندات المقدَّمة إلكترونياً، ويرى فريقك على من يقع الدور.'],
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
        ['Your team still values the work through service entries and certificates.', 'ويواصل فريقك تقييم الأعمال عبر إثباتات الخدمة والمستخلصات.'],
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
      ['In the demo, switch to a supplier or consultant view to see exactly what they see.', 'في العرض التجريبي، انتقل إلى عرض المورد أو الاستشاري لترى ما يراه بالضبط.'],
    ],
    related: [['quality-documents', 'Quality, HSE & documents', 'الجودة والسلامة والمستندات'], ['workflow.commercial-certificates-variations', 'Certificates & variations', 'المستخلصات والتغييرات'], ['workflow.procurement-site-operations', 'Procurement & site', 'المشتريات والموقع']],
    demo: 'commercial-certificates-variations',
  },
  'data-migration': {
    label: ['IMPLEMENTATION & DATA CENTRE', 'مركز التهيئة والبيانات'],
    title: ['Move from Excel without retyping.', 'انتقل من Excel دون إعادة الإدخال.'],
    intro: ['The Implementation & Data Centre brings your existing spreadsheets into JAKH through one controlled path: download the workbook, fill it in, check every row, review and import. Ordinary data entry stays available.', 'ينقل مركز التهيئة والبيانات جداولك الحالية إلى JAKH عبر مسار واحد مضبوط: نزّل المصنف، واملأه، وتحقق من كل صف، وراجع، ثم استورد. ويبقى الإدخال العادي متاحاً.'],
    figure: { file: 'product-data-centre-20261115.webp', width: 800, height: 598, arFile: 'product-data-centre-ar-20261115.webp', arWidth: 800, arHeight: 598, alt: ['Implementation & Data Centre library with workbooks by area, using fictional records', 'مكتبة مركز التهيئة والبيانات مع المصنفات حسب المجال، ببيانات توضيحية'] },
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
    note: ['BOQ workbooks and CRM data have their own review screens, opened from the same library. Import Primavera P6 or MS Project schedule progress, and labour cost from Jisr, through approved file mappings; no live connection to these systems is claimed. Where a dataset has no dedicated workbook yet, the library says so and points to guided entry.', 'لجداول الكميات وبيانات إدارة العملاء شاشات مراجعة خاصة بها تُفتح من المكتبة نفسها. استورد تقدم الجدول الزمني من Primavera P6 أو MS Project، وتكلفة العمالة من جسر، عبر مطابقات ملفات معتمدة؛ ولا ندّعي وجود اتصال مباشر بهذه الأنظمة. وإذا لم يتوفر بعد مصنف مخصص لمجموعة بيانات، توضح المكتبة ذلك وتوجّهك إلى الإدخال الموجّه.'],
    related: [['implementation', 'Implementation process', 'إجراءات التنفيذ'], ['workflow.tendering-estimating', 'Tendering & estimating', 'المناقصات والتقدير'], ['pricing', 'Pricing and hosting', 'الأسعار والاستضافة']],
    demo: '',
  },
  'quality-documents': {
    label: ['QUALITY, HSE & DOCUMENTS', 'الجودة والسلامة والمستندات'],
    title: ['Quality, safety and documents on the same project record.', 'الجودة والسلامة والمستندات على سجل المشروع نفسه.'],
    intro: ['Drawings, inspections, permits and site records sit with the project, its WBS and the consultant’s response, so the evidence is there when you certify, close out or answer a question.', 'تبقى المخططات والفحوصات والتصاريح وسجلات الموقع مع المشروع وهيكل تجزئة العمل ورد الاستشاري، فتجد الأدلة حاضرة عند إصدار المستخلص أو الإقفال أو الرد على أي استفسار.'],
    groups: [
      { icon: FileTextIcon, title: ['Drawings and controlled documents', 'المخططات والمستندات المضبوطة'], body: ['Know which revision is current.', 'اعرف أي إصدار هو المعتمد.'], points: [
        ['Controlled documents with their revisions.', 'مستندات مضبوطة مع إصداراتها.'],
        ['A drawing register showing current, superseded and issued-for-construction sheets, tagged to BOQ items.', 'سجل مخططات يبيّن اللوحات السارية والملغاة والمعتمدة للتنفيذ، مرتبطة ببنود جدول الكميات.'],
        ['A warning when a superseded revision is used.', 'تنبيه عند استخدام إصدار ملغى.'],
      ] },
      { icon: ClipboardTextIcon, title: ['RFIs and submittals', 'طلبات الاستيضاح والمستندات المقدَّمة'], body: ['See whose turn it is.', 'اعرف على من يقع الدور.'], points: [
        ['RFI and submittal registers that show who must act next.', 'سجلات لطلبات الاستيضاح والمستندات المقدَّمة تبيّن من عليه التصرف التالي.'],
        ['The consultant answers and codes them through the portal.', 'يرد الاستشاري عليها ويصنفها عبر البوابة.'],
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
    figure: { file: 'product-quality-20261115.webp', width: 800, height: 598, arFile: 'product-quality-ar-20261115.webp', arWidth: 800, arHeight: 598, alt: ['Quality & HSE actions: inspections, NCRs and risk assessments by project, using fictional records', 'إجراءات الجودة والسلامة: الفحوصات وتقارير عدم المطابقة وتقييمات المخاطر حسب المشروع، ببيانات توضيحية'] },
    related: [['portals', 'Portals', 'البوابات'], ['workflow.procurement-site-operations', 'Procurement & site', 'المشتريات والموقع'], ['workflow.projects-contracts', 'Projects & contracts', 'المشاريع والعقود']],
    demo: 'projects-contracts',
  },
};

function Arrow() { return <ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/>; }
function Figure({ locale, figure, labels }) {
  const ar = locale === 'ar' && figure.arFile, file = ar ? figure.arFile : figure.file;
  return <figure className="product-figure capability-figure"><img src={`/assets/${file}`} width={ar ? figure.arWidth : figure.width} height={ar ? figure.arHeight : figure.height} loading="eager" decoding="async" alt={pick(locale, figure.alt)}/><figcaption><span>{labels.demoData}</span><a href={`/assets/${file}`} target="_blank" rel="noopener noreferrer">{labels.viewFull}</a></figcaption></figure>;
}

export function CapabilityContent({ page, labels }) {
  const locale = page.locale, content = CAPABILITY_PAGES[page.key];
  return <>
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
    <section className="container capability-hero-figure"><figure className="product-figure capability-figure"><img src="/assets/product-plant-20261104.webp" width="1280" height="720" loading="eager" decoding="async" alt={locale === 'ar' ? 'لوحة الآليات والمعدات في JAKH ببيانات توضيحية' : 'JAKH plant and equipment dashboard with fictional records'}/><figcaption><span>{labels.demoData}</span><a href="/assets/product-plant-20261104.webp" target="_blank" rel="noopener noreferrer">{labels.viewFull}</a></figcaption></figure></section>
    <PlantSection locale={locale}/>
    <section className="container connected-pages"><h2>{locale === 'ar' ? 'صفحات مرتبطة' : 'Related pages'}</h2><div><a className="text-link" href={url(locale, 'workflow.procurement-site-operations')}>{locale === 'ar' ? 'المشتريات والموقع' : 'Procurement & site'}<Arrow/></a><a className="text-link" href={url(locale, 'workflow.cost-control-finance-reporting')}>{locale === 'ar' ? 'رقابة التكلفة والمالية' : 'Cost control & finance'}<Arrow/></a><a className="text-link" href={`${url(locale, 'roles')}#supply`}>{locale === 'ar' ? 'المسميات الوظيفية والصلاحيات' : 'Job titles and access'}<Arrow/></a></div></section>
  </>;
}

// Owner-confirmed live releases only (deploy/CURRENT-RELEASE.md and START-HERE.md). Never list a
// prepared, rehearsed or pending release here. Dates are UAE dates of the owner's confirmation.
export const RELEASE_NOTES = [
  ['2026-11-15', ['JAKH icons for every app', 'أيقونات JAKH لكل التطبيقات'], [['Every app shows a JAKH icon in the Apps list, module pages, the activity menu and notifications.', 'يظهر لكل تطبيق رمز JAKH في قائمة التطبيقات وصفحات الوحدات وقائمة الأنشطة والإشعارات.']]],
  ['2026-11-15', ['Module icons and a top bar that fits', 'أيقونات الوحدات وشريط علوي مناسب'], [['Module icons across navigation, and a top bar that fits smaller screens.', 'أيقونات للوحدات في التنقل، وشريط علوي يناسب الشاشات الأصغر.']]],
  ['2026-11-15', ['Icons in menu search', 'أيقونات في بحث القوائم'], [['Type a screen name to find it, with each result showing its area’s icon.', 'اكتب اسم الشاشة للعثور عليها، مع ظهور رمز مجالها بجانب كل نتيجة.']]],
  ['2026-11-14', ['More reports filled in the demo', 'تقارير أكثر بالبيانات في العرض التجريبي'], [['Plant, mobilisation, fixed-asset, overhead, landed-cost and expense reports now show sample data in the demo company.', 'تعرض تقارير الآليات والتجهيز والأصول الثابتة والمصاريف العامة وتكاليف الاستيراد والمصروفات بيانات نموذجية في الشركة التجريبية.']]],
  ['2026-11-14', ['A fuller demo company', 'شركة تجريبية أكثر اكتمالاً'], [['The demo company gained connected examples for material plans, portals, finance and reviews. A new customer installation still starts empty.', 'أضيفت إلى الشركة التجريبية أمثلة مترابطة لخطط المواد والبوابات والمالية والمراجعات، ويبدأ تركيب العميل الجديد فارغاً كما هو.']]],
  ['2026-11-14', ['Timesheet analysis by WBS', 'تحليل سجلات الوقت حسب هيكل تجزئة العمل'], [['Timesheet analysis can be grouped by WBS item.', 'يمكن تجميع تحليل سجلات الوقت حسب بند هيكل تجزئة العمل.']]],
  ['2026-11-13', ['Portals, material lifecycle and the Data Centre', 'البوابات ودورة حياة المواد ومركز البيانات'], [
    ['Supplier and consultant portals: quotations, availability, draft bills, RFIs, submittals and inspections.', 'بوابتا الموردين والاستشاري: عروض الأسعار والتوفر ومسودات الفواتير وطلبات الاستيضاح والمستندات المقدَّمة والفحوصات.'],
    ['Material lifecycle: approved quantity plans by location, quality release, lot or serial installation and inspection history.', 'دورة حياة المواد: خطط كميات معتمدة حسب الموقع، والإفراج من الجودة، والتركيب برقم الدفعة أو الرقم التسلسلي، وسجل الفحص.'],
    ['Implementation & Data Centre: workbooks, row checks, review and all-or-nothing import.', 'مركز التهيئة والبيانات: مصنفات وفحص للصفوف ومراجعة واستيراد كامل أو لا شيء.'],
  ]],
  ['2026-11-11', ['Clearer forms and tables', 'نماذج وجداول أوضح'], [['Forms use the full width with readable labels and exact amounts, and large tables scroll instead of cutting values short, in English and Arabic.', 'تستخدم النماذج العرض الكامل مع تسميات مقروءة ومبالغ دقيقة، وتُمرَّر الجداول الكبيرة بدلاً من اقتطاع القيم، بالعربية والإنجليزية.']]],
  ['2026-10-30', ['Plant servicing and fixed assets', 'صيانة الآليات والأصول الثابتة'], [['Hour-meter servicing, repair parts from stores, a fixed asset register with depreciation, and plant job titles.', 'صيانة حسب عداد الساعات، وقطع إصلاح من المخازن، وسجل أصول ثابتة مع الإهلاك، ومسميات وظيفية للآليات.']]],
  ['2026-10-26', ['AI connections (MCP)', 'اتصالات الذكاء الاصطناعي (MCP)'], [['AI apps that support MCP connectors can read JAKH as the signed-in person and, if allowed, prepare draft imports for review. Every call is recorded.', 'تستطيع تطبيقات الذكاء الاصطناعي التي تدعم موصلات MCP قراءة JAKH بصفة المستخدم المسجّل، وإعداد مسودات استيراد للمراجعة إذا سُمح لها بذلك، مع تسجيل كل طلب.']]],
  ['2026-10-25', ['Excel templates and imports', 'قوالب Excel والاستيراد'], [['Download Excel templates and import reviewed rows.', 'تنزيل قوالب Excel واستيراد الصفوف بعد مراجعتها.']]],
  ['2026-10-24', ['Excel export for every user', 'التصدير إلى Excel لكل مستخدم'], [['Every user can export the lists they can see to Excel, and each export is recorded.', 'يستطيع كل مستخدم تصدير القوائم التي يراها إلى Excel، ويُسجَّل كل تصدير.']]],
  ['2026-10-22', ['Client and subcontractor portals, site entry and snags', 'بوابتا العملاء ومقاولي الباطن وإدخال الموقع والملاحظات'], [['Client and subcontractor portals, phone-browser site receipts, snag lists, the drawing register, guided project set-up and role workspaces.', 'بوابتا العملاء ومقاولي الباطن، واستلامات الموقع من متصفح الهاتف، وقوائم الملاحظات، وسجل المخططات، والإعداد الموجّه للمشروع، ومساحات العمل حسب الدور.']]],
];

export function ChangelogContent({ locale }) {
  const format = date => new Intl.DateTimeFormat(locale === 'ar' ? 'ar-AE' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${date}T00:00:00Z`));
  return <section className="container release-notes"><p className="release-notes-intro">{locale === 'ar' ? 'نذكر هنا الإصدارات التي أكّد المالك تشغيلها على العرض التجريبي فقط. تُراجع متطلبات كل عميل وتُقبل أثناء التنفيذ.' : 'Only releases the owner has confirmed live on the demo are listed. Each customer’s requirements are still reviewed and accepted during implementation.'}</p><ol>{RELEASE_NOTES.map(([date, title, items]) => <li key={`${date}-${title[0]}`}><time dateTime={date}>{format(date)}</time><div><h2>{pick(locale, title)}</h2><ul>{items.map(item => <li key={item[0]}><CheckCircleIcon size={18} aria-hidden="true"/><span>{pick(locale, item)}</span></li>)}</ul></div></li>)}</ol></section>;
}

export const CAPABILITY_ICONS = { portals: HandshakeIcon, 'data-migration': FileXlsIcon, 'quality-documents': SealCheckIcon };

// Procurement & site page (R14): the material lifecycle deployed in R28 and a pointer to the
// plant page that now holds the former plant section.
const MATERIAL_STEPS = [
  [['Plan the quantity', 'خطّط الكمية'], ['Approve material quantities by floor, zone or location, traced to the BOQ, the approved study, rates and waste allowance.', 'اعتمد كميات المواد حسب الطابق أو المنطقة أو الموقع، مع ربطها بجدول الكميات والدراسة المعتمدة والأسعار ونسبة الهدر.']],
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
  [['Your own sign-in', 'تسجيل دخول خاص بك'], ['After the call we give you your own sign-in to a sample contracting company in Dubai, with about a year of connected project history, for up to two weeks.', 'بعد الاتصال نمنحك تسجيل دخول خاصاً بك إلى شركة مقاولات تجريبية في دبي، مع سجل مشاريع مترابط لنحو عام، لمدة تصل إلى أسبوعين.']],
  [['Every job title', 'كل المسميات الوظيفية'], ['Switch between job titles such as estimator, quantity surveyor, project manager, storekeeper and accountant, or see what a supplier or the consultant sees.', 'انتقل بين المسميات الوظيفية مثل المقدّر ومهندس الكميات ومدير المشروع وأمين المخزن والمحاسب، أو اطّلع على ما يراه المورد أو الاستشاري.']],
  [['Safe to try', 'تجربة آمنة'], ['The sample data is shared with other visitors and reset every night, and no e-mail leaves the demo. Please do not enter real business information.', 'البيانات التجريبية مشتركة مع زوار آخرين وتُعاد كل ليلة، ولا يُرسل أي بريد من العرض التجريبي. يرجى عدم إدخال معلومات أعمال حقيقية.']],
];

export function DemoOffer({ locale }) {
  return <section className="container demo-offer" aria-labelledby="demo-offer-title"><p className="eyebrow">{locale === 'ar' ? 'بعد العرض' : 'AFTER THE DEMO'}</p><h2 id="demo-offer-title">{locale === 'ar' ? 'بعد الاتصال، استكشف JAKH بنفسك.' : 'After the call, explore JAKH yourself.'}</h2><ul>{DEMO_OFFER.map(([title, body]) => <li key={title[0]}><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p></li>)}</ul></section>;
}

// Platform page (R14, owner request 15 November 2026: "mention AI and MCP"). Status as evidenced:
// AI connections (jakh_mcp) live since r8/r11 on the demo for leads, OAuth endpoints checked live,
// full flow proven on a synthetic copy, a real AI app on the demo not yet recorded
// (deploy/CURRENT-RELEASE.md, docs/MCP.md). AI review (jakh_ai) is built but off, not released and
// has never called a model (docs/AI-REVIEW.md). Keep these labels until that evidence changes.
const AI_CARDS = [
  { status: ['Available · set up with you', 'متاح · يُعدّ معك'], title: ['AI connections (MCP)', 'اتصالات الذكاء الاصطناعي (MCP)'],
    body: ['AI apps that support MCP connectors can read JAKH as the person who signs in. They see only what that person’s job title can see, and every question is recorded in the business audit.', 'تستطيع تطبيقات الذكاء الاصطناعي التي تدعم موصلات MCP قراءة JAKH بصفة الشخص الذي يسجّل الدخول. لا ترى إلا ما يسمح به مسماه الوظيفي، ويُسجَّل كل سؤال في سجل تدقيق الأعمال.'],
    points: [
      ['Read-only by default. If the person allows it, the app can prepare draft imports that go through the same review as an Excel upload. It never approves, posts, pays or deletes.', 'للقراءة فقط افتراضياً. وإذا سمح الشخص بذلك، يمكن للتطبيق إعداد مسودات استيراد تمر بالمراجعة نفسها التي يمر بها ملف Excel، ولا يعتمد أو يرحّل أو يدفع أو يحذف أبداً.'],
      ['An administrator can switch AI connections off.', 'يمكن للمسؤول إيقاف اتصالات الذكاء الاصطناعي.'],
      ['On a customer system they work while the subscription is active. Leads with demo access can try them on the demo.', 'تعمل على نظام العميل ما دام الاشتراك سارياً، ويمكن للعملاء المحتملين الذين لديهم دخول إلى العرض التجريبي تجربتها.'],
      ['The connection to the AI app you choose is set up and checked with you during implementation.', 'يُعدّ الاتصال بتطبيق الذكاء الاصطناعي الذي تختاره ويُتحقق منه معك أثناء التنفيذ.'],
    ] },
  { status: ['In preparation · not yet released', 'قيد الإعداد · لم تُطلق بعد'], title: ['AI review on every screen', 'مراجعة بالذكاء الاصطناعي في كل شاشة'],
    body: ['A review button that first runs fixed checks on what you can see, then adds a short AI summary of the risks that need attention.', 'زر مراجعة يشغّل أولاً فحوصاً ثابتة على ما تراه، ثم يضيف ملخصاً قصيراً بالذكاء الاصطناعي للمخاطر التي تحتاج إلى انتباه.'],
    points: [
      ['Read-only: it never approves, posts, pays or changes a record.', 'للقراءة فقط: لا يعتمد أو يرحّل أو يدفع أو يغيّر أي سجل.'],
      ['Off until your company chooses to turn it on and each person agrees to what is sent.', 'متوقفة حتى تقرر شركتك تشغيلها ويوافق كل مستخدم على ما يُرسل.'],
      ['Not yet available in the demo or on customer systems.', 'غير متاحة بعد في العرض التجريبي أو على أنظمة العملاء.'],
    ] },
];

export function AiSection({ locale, home = false }) {
  return <section className={`container plant-section ai-section${home ? ' ai-section-home' : ''}`} id={home ? 'ai-home' : 'ai'} aria-labelledby={home ? 'ai-home-title' : 'ai-title'}>
    <div className="plant-heading"><p className="eyebrow">{locale === 'ar' ? 'الذكاء الاصطناعي ضمن صلاحياتك' : 'AI, WITHIN YOUR PERMISSIONS'}</p><h2 id={home ? 'ai-home-title' : 'ai-title'}>{locale === 'ar' ? 'استخدم مساعد الذكاء الاصطناعي مع JAKH دون أن تمنحه المفاتيح.' : 'Use your AI assistant with JAKH, without handing it the keys.'}</h2><p>{locale === 'ar' ? 'يبقى القرار لفريقك: الذكاء الاصطناعي يقرأ ويقترح، والأشخاص يعتمدون ويرحّلون ويدفعون.' : 'Your team stays in charge: AI reads and suggests, while people approve, post and pay.'}</p></div>
    <div className="plant-grid">{AI_CARDS.map(card => <article key={card.title[0]}><SparkleIcon size={28} aria-hidden="true"/><p className="eyebrow ai-status">{pick(locale, card.status)}</p><h3>{pick(locale, card.title)}</h3><p>{pick(locale, card.body)}</p><ul className="plant-points">{card.points.map(point => <li key={point[0]}>{pick(locale, point)}</li>)}</ul></article>)}</div>
    {home && <a className="text-link ai-more" href={`${url(locale, 'platform')}#ai`}>{locale === 'ar' ? 'المزيد عن الذكاء الاصطناعي في JAKH' : 'More about AI in JAKH'}<Arrow/></a>}
  </section>;
}
