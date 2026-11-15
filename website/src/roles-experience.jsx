import { ArrowRightIcon, BriefcaseIcon, CalculatorIcon, ChartLineUpIcon, CloudIcon, EyeIcon, HandshakeIcon, HardHatIcon, IdentificationBadgeIcon, PackageIcon, ReceiptIcon, TagIcon, TranslateIcon, UserCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { SOFTWARE_PRICE_USD } from '../scripts/commercial-offer.mjs';
import { DESIGNATION_PRESET_COUNT, NEXT_RELEASE_LIVE } from './release-status.js';
import { localizedScreen } from './screens.js';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;

function Soon({ locale }) {
  return NEXT_RELEASE_LIVE ? null : <span className="release-badge">{word(locale, 'Next release', 'في الإصدار القادم')}</span>;
}

// Verifiable product facts only: no customers, certifications or service levels.
export function TrustStrip({ locale }) {
  const items = [
    [TranslateIcon, word(locale, 'English and Arabic', 'العربية والإنجليزية'), word(locale, 'English and Arabic, with right-to-left screens, across the product.', 'العربية والإنجليزية، مع شاشات من اليمين إلى اليسار، في أنحاء المنتج.'), 'gcc'],
    [IdentificationBadgeIcon, word(locale, 'Access by job title', 'صلاحيات حسب المسمى الوظيفي'), word(locale, `${DESIGNATION_PRESET_COUNT} ready-to-use job titles, from Estimator to CFO.`, `${DESIGNATION_PRESET_COUNT} مسمى وظيفياً جاهزاً للاستخدام، من المقدّر إلى المدير المالي.`), 'roles'],
    [TagIcon, word(locale, 'All apps, one price', 'جميع التطبيقات بسعر واحد'), word(locale, `$${SOFTWARE_PRICE_USD} USD per user per month. No app bundles.`, `${SOFTWARE_PRICE_USD} دولارات أمريكية لكل مستخدم شهرياً، دون باقات تطبيقات.`), 'pricing'],
    [CloudIcon, word(locale, 'Hosted on Google Cloud', 'مستضاف على Google Cloud'), word(locale, 'Sized to your project and paid directly to Google.', 'بحسب متطلبات مشروعك، وتُدفع تكلفته مباشرة إلى Google.'), 'pricing'],
    [EyeIcon, word(locale, 'Inspect before you talk', 'استكشف قبل التواصل'), word(locale, 'Product tour and sample reports with no form to fill in.', 'جولة المنتج وتقارير نموذجية دون تعبئة أي نموذج.'), 'tour'],
  ];
  return <section className="container trust-strip" aria-label={word(locale, 'What you can check about JAKH', 'ما يمكنك التحقق منه في JAKH')}><ul>{items.map(([Icon, title, body, target]) => <li key={title}><Icon size={24} aria-hidden="true"/><div><a href={url(locale, target)}>{title}</a><p>{body}</p></div></li>)}</ul></section>;
}

const shot = (file, width, height) => ({ file, width, height });
const ROLE_GROUPS = [
  { id: 'leadership', icon: ChartLineUpIcon, image: shot('product-project-control-20261115.webp', 800, 598),
    titles: ['Construction Director', 'Chief Financial Officer', 'Read-only Auditor'],
    titlesAr: ['مدير الإنشاءات', 'المدير المالي', 'مدقق للاطلاع فقط'],
    heading: ['Leadership and control', 'الإدارة والرقابة'],
    body: ['See every project’s position on one dashboard, then open the records behind any figure. Auditors get read-only access to the same evidence.', 'اطّلع على وضع كل مشروع في لوحة واحدة، ثم افتح السجلات التي تقف وراء أي رقم. يحصل المدققون على صلاحية اطلاع فقط على الأدلة نفسها.'],
    tasks: [['Review budget, commitments, actuals and forecast per project', 'مراجعة الميزانية والالتزامات والتكاليف الفعلية والتوقعات لكل مشروع'], ['Act on the approvals routed to the role', 'اتخاذ القرار في الاعتمادات الموجهة إلى الدور'], ['Export reports to CSV for reconciliation', 'تصدير التقارير بصيغة CSV للمطابقة'], ['Close accounting periods with lock dates, each change recorded with its reason', 'إقفال الفترات المحاسبية بتواريخ الإقفال، مع تسجيل كل تغيير وسببه']] },
  { id: 'tendering', icon: CalculatorIcon, image: shot('product-estimate-20261115.webp', 800, 624), workflow: 'tendering-estimating',
    titles: ['Tendering Manager', 'Estimator'], titlesAr: ['مدير المناقصات', 'المقدّر'],
    heading: ['Tendering and estimating', 'المناقصات والتقدير'],
    body: ['Price BOQ items from resource rates with the Excel source in view, compare versions and hand the approved study to the project team.', 'سعّر بنود جدول الكميات من أسعار الموارد مع بقاء مصدر Excel ظاهراً، وقارن النسخ، وسلّم الدراسة المعتمدة لفريق المشروع.'],
    tasks: [['Import and review BOQ quantities and units', 'استيراد كميات ووحدات جدول الكميات ومراجعتها'], ['Build rates from materials, labour, plant and subcontract', 'بناء الأسعار من المواد والعمالة والمعدات والمقاولين من الباطن'], ['Lock the approved study for handover', 'قفل الدراسة المعتمدة للتسليم']] },
  { id: 'commercial', icon: ReceiptIcon, image: shot('product-certificate-20261115.webp', 800, 598), workflow: 'commercial-certificates-variations',
    titles: ['Commercial Manager', 'Quantity Surveyor', 'Subcontract Manager'], titlesAr: ['المدير التجاري', 'مهندس الكميات', 'مدير عقود الباطن'],
    heading: ['Commercial and quantity surveying', 'الشؤون التجارية وحساب الكميات'],
    body: ['Measure work, prepare interim certificates with retention and advance recovery, and follow variations and subcontract valuations to billing.', 'قِس الأعمال، وأعدّ المستخلصات المرحلية مع المحتجزات واسترداد الدفعة المقدمة، وتابع أوامر التغيير وتقييمات مقاولي الباطن حتى الفوترة.'],
    tasks: [['Prepare client and subcontract certificates', 'إعداد مستخلصات العميل ومقاولي الباطن'], ['Register variation orders and their billing state', 'تسجيل أوامر التغيير وحالة فوترتها'], ['Keep certification, invoicing and payment as separate steps', 'إبقاء الاعتماد والفوترة والدفع خطوات منفصلة']] },
  { id: 'delivery', icon: BriefcaseIcon, image: shot('product-sales-order-20261115.webp', 800, 598), workflow: 'projects-contracts',
    titles: ['Project Manager', 'Planning Engineer', 'Technical Engineer'], titlesAr: ['مدير المشروع', 'مهندس التخطيط', 'المهندس الفني'],
    heading: ['Project delivery', 'تنفيذ المشاريع'],
    body: ['Start from the awarded scope and its cost basis. Release the execution budget, raise requisitions against the WBS and track earned value.', 'ابدأ من النطاق المرسى وأساس تكلفته. أطلق ميزانية التنفيذ، وارفع طلبات الشراء على هيكل تجزئة العمل، وتابع القيمة المكتسبة.'],
    tasks: [['Review WBS budgets and approved revisions', 'مراجعة ميزانيات هيكل تجزئة العمل والتعديلات المعتمدة'], ['Compare physical, certified and billed progress', 'مقارنة التقدم الفعلي والمعتمد والمفوتر'], ['Set up a project step by step: project, BOQ, budget, team, review', 'إعداد المشروع خطوة بخطوة: المشروع، جدول الكميات، الميزانية، الفريق، المراجعة', true]] },
  { id: 'site', icon: HardHatIcon, workflow: 'procurement-site-operations',
    titles: ['Site Engineer', 'Quality & HSE Officer', 'Document Controller'], titlesAr: ['مهندس الموقع', 'مسؤول الجودة والسلامة', 'مراقب الوثائق'],
    heading: ['Site and quality', 'الموقع والجودة'],
    body: ['Record what happens on site where it happens: daily diaries, material requests and quality records, linked to the project and WBS.', 'سجّل ما يحدث في الموقع في مكانه: اليوميات وطلبات المواد وسجلات الجودة، مرتبطة بالمشروع وهيكل تجزئة العمل.'],
    tasks: [['Daily site diaries', 'يوميات الموقع'], ['Phone entry for site receipts with a photo of the delivery note', 'إدخال استلامات الموقع من الهاتف مع صورة إشعار التسليم', true], ['Snag lists with photos', 'قوائم الملاحظات مع الصور', true], ['Drawing register: current, superseded and issued for construction', 'سجل المخططات: الحالي والملغى والصادر للتنفيذ', true]] },
  { id: 'supply', icon: PackageIcon, image: shot('product-materials-20261115.webp', 800, 598), workflow: 'procurement-site-operations',
    titles: ['Procurement Officer', 'Purchasing Manager', 'Storekeeper', 'Inventory Manager', 'Plant & Equipment Manager', 'Workshop Supervisor', 'Maintenance Technician', 'Fleet Coordinator'], titlesAr: ['مسؤول المشتريات', 'مدير المشتريات', 'أمين المخزن', 'مدير المخزون', 'مدير الآليات والمعدات', 'مشرف الورشة', 'فني صيانة', 'منسق الأسطول'],
    heading: ['Procurement, stores and plant', 'المشتريات والمخازن والآليات'],
    body: ['Follow material from approved demand to purchase order, partial receipt, site issue and return, with every movement allocated to its project.', 'تابع المواد من الطلب المعتمد إلى أمر الشراء والاستلام الجزئي والصرف للموقع والإرجاع، مع تخصيص كل حركة لمشروعها.'],
    tasks: [['Raise and approve requisitions against budget', 'رفع طلبات الشراء واعتمادها مقابل الميزانية'], ['Record receipts, issues and returns', 'تسجيل الاستلامات والصرف والإرجاع'], ['Match supplier bills to linked receipts', 'مطابقة فواتير الموردين مع الاستلامات المرتبطة'], ['Book plant to projects and follow maintenance and vehicles', 'حجز المعدات للمشاريع ومتابعة الصيانة والمركبات'], ['Run the workshop: servicing by hour meter, repairs and the parts issued to them', 'إدارة الورشة: الصيانة حسب عداد الساعات والإصلاحات وقطع الغيار المصروفة لها']] },
  { id: 'finance', icon: ChartLineUpIcon, image: shot('product-portfolio-health-20261115.webp', 800, 598), workflow: 'cost-control-finance-reporting',
    titles: ['Accountant', 'Project Accountant', 'Accounts Payable Clerk', 'Accounts Receivable Clerk'], titlesAr: ['المحاسب', 'محاسب المشروع', 'موظف الحسابات الدائنة', 'موظف الحسابات المدينة'],
    heading: ['Finance and accounts', 'المالية والحسابات'],
    body: ['Post invoices and bills prepared from approved certificates, record payments and reconcile project cost reports to the ledger.', 'رحّل الفواتير المُعدّة من المستخلصات المعتمدة، وسجّل الدفعات، وطابق تقارير تكلفة المشاريع مع الأستاذ العام.'],
    tasks: [['Review draft invoices and supplier bills before posting', 'مراجعة مسودات الفواتير وفواتير الموردين قبل الترحيل'], ['Record payments and retention releases', 'تسجيل الدفعات والإفراج عن المحتجزات'], ['Reconcile cost-to-complete reports', 'مطابقة تقارير التكلفة حتى الإنجاز']] },
  { id: 'people', icon: UserCircleIcon,
    titles: ['HR Manager', 'Timekeeper', 'Every employee'], titlesAr: ['مدير الموارد البشرية', 'مراقب الدوام', 'كل موظف'],
    heading: ['People and self-service', 'الموظفون والخدمة الذاتية'],
    body: ['Every user, whatever their role, can request leave, record attendance and follow their own tasks and approvals.', 'يستطيع كل مستخدم، أياً كان دوره، طلب الإجازة وتسجيل الحضور ومتابعة مهامه واعتماداته.'],
    tasks: [['Leave requests and attendance', 'طلبات الإجازة والحضور'], ['Personal task and approval list', 'قائمة المهام والاعتمادات الشخصية'], ['Timesheets by project and WBS item, charged to project cost', 'سجلات الوقت حسب المشروع وبند هيكل تجزئة العمل، وتُحمّل على تكلفة المشروع'], ['JAKH does not run payroll; your payroll stays in its current system', 'لا يتولى JAKH معالجة الرواتب؛ تبقى الرواتب في نظامها الحالي']] },
];

const OUTSIDE = [
  [EyeIcon, ['Consultant (the Engineer)', 'الاستشاري (المهندس)'], ['The consultant answers RFIs, codes submittals and inspects material deliveries and installations, approving, approving with conditions or asking for resubmission.', 'يرد الاستشاري على طلبات الاستيضاح، ويصنّف المستندات المقدَّمة، ويفحص توريد المواد وتركيبها، فيعتمد أو يعتمد بشروط أو يطلب إعادة التقديم.']],
  [PackageIcon, ['Supplier portal', 'بوابة الموردين'], ['Suppliers answer requests for quotation, confirm availability and submit draft bills for your team to review before anything is posted.', 'يرد الموردون على طلبات عروض الأسعار، ويؤكدون التوفر، ويقدّمون مسودات الفواتير لمراجعة فريقك قبل أي ترحيل.']],
  [HardHatIcon, ['Subcontractor portal', 'بوابة مقاولي الباطن'], ['Subcontractors apply for payment online against their agreement and follow the status of each application.', 'يتقدم مقاولو الباطن بطلبات الدفع إلكترونياً وفق اتفاقياتهم ويتابعون حالة كل طلب.']],
  [HandshakeIcon, ['Client portal', 'بوابة العميل'], ['Clients review the certificates and variations you send them, respond online and see site photos from their project.', 'يراجع العملاء المستخلصات وأوامر التغيير التي ترسلها إليهم، ويردّون عليها إلكترونياً، ويطّلعون على صور الموقع الخاصة بمشروعهم.']],
];

function RoleGroup({ group, locale }) {
  const Icon = group.icon, ar = locale === 'ar', names = ar ? group.titlesAr : group.titles;
  return <article className="role-group" id={group.id}>
    <div className="role-copy"><Icon size={30} aria-hidden="true"/><h2>{group.heading[ar ? 1 : 0]}</h2>
      <ul className="role-titles" aria-label={word(locale, 'Job titles', 'المسميات الوظيفية')}>{names.map(name => <li key={name}>{name}</li>)}</ul>
      <p>{group.body[ar ? 1 : 0]}</p>
      <ul className="role-tasks">{group.tasks.map(([en, arabic, next]) => <li key={en}><span>{ar ? arabic : en}</span>{next && <Soon locale={locale}/>}</li>)}</ul>
      {group.workflow && <a className="text-link" href={url(locale, `workflow.${group.workflow}`)}>{word(locale, 'See the workflow', 'شاهد مسار العمل')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a>}
    </div>
    {group.image && <figure className="product-figure"><img src={`/assets/${(localizedScreen(group.image.file, locale) || group.image).file}`} width={(localizedScreen(group.image.file, locale) || group.image).width} height={(localizedScreen(group.image.file, locale) || group.image).height} loading="lazy" decoding="async" alt={word(locale, `Actual JAKH screen used by ${group.titles[0]}s, with fictional records`, `شاشة JAKH فعلية يستخدمها ${group.titlesAr[0]}، ببيانات تجريبية`)}/><figcaption><span>{word(locale, 'Illustrative demo data', 'بيانات تجريبية توضيحية')}</span></figcaption></figure>}
  </article>;
}

export function RolesContent({ locale }) {
  return <>
    <section className="container roles-access">
      <div><p className="eyebrow">{word(locale, 'HOW ACCESS WORKS', 'كيف تعمل الصلاحيات')}</p><h2>{word(locale, 'Give each person a job title, not a list of permissions.', 'امنح كل شخص مسمى وظيفياً، لا قائمة صلاحيات.')}</h2></div>
      <ol>
        <li><strong>{word(locale, 'Pick a designation.', 'اختر المسمى الوظيفي.')}</strong> {word(locale, `${DESIGNATION_PRESET_COUNT} ready-to-use job titles cover the usual contracting roles.`, `${DESIGNATION_PRESET_COUNT} مسمى وظيفياً جاهزاً للاستخدام تغطي أدوار المقاولات المعتادة.`)}</li>
        <li><strong>{word(locale, 'Access follows the role.', 'الصلاحيات تتبع الدور.')}</strong> {word(locale, 'Records stay within the user’s company and projects. Your administrator can adjust any preset.', 'تبقى السجلات ضمن شركة المستخدم ومشاريعه، ويمكن للمسؤول تعديل أي إعداد.')}</li>
        <li><strong>{word(locale, 'A workspace for each role.', 'مساحة عمل لكل دور.')}</strong> {word(locale, 'Each role sees the menus it needs. Hiding a menu removes clutter, not access controls.', 'يرى كل دور القوائم التي يحتاجها. إخفاء القائمة يقلل التشتت ولا يغيّر ضوابط الصلاحيات.')} <Soon locale={locale}/></li>
      </ol>
    </section>
    <nav className="container role-index" aria-label={word(locale, 'Roles on this page', 'الأدوار في هذه الصفحة')}>{ROLE_GROUPS.map(group => <a key={group.id} href={`#${group.id}`}>{group.heading[locale === 'ar' ? 1 : 0]}</a>)}<a href="#outside">{word(locale, 'Outside your company', 'خارج شركتك')}</a></nav>
    <section className="container role-groups">{ROLE_GROUPS.map(group => <RoleGroup key={group.id} group={group} locale={locale}/>)}</section>
    <section className="container role-outside" id="outside">
      <div className="section-heading"><div><p className="eyebrow">{word(locale, 'OUTSIDE YOUR COMPANY', 'خارج شركتك')}</p><h2>{word(locale, 'Share the right records with the consultant, suppliers, subcontractors and clients.', 'شارك السجلات المناسبة مع الاستشاري والموردين ومقاولي الباطن والعملاء.')}</h2><p>{word(locale, 'Each outside party sees only the projects and records you grant.', 'لا يرى كل طرف خارجي إلا المشاريع والسجلات التي تمنحه إياها.')}</p></div><a className="text-link" href={url(locale, 'portals')}>{word(locale, 'See the portals', 'تعرّف على البوابات')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div>
      <div className="role-outside-grid">{OUTSIDE.map(([Icon, title, body]) => <article key={title[0]}><Icon size={28} aria-hidden="true"/><h3>{title[locale === 'ar' ? 1 : 0]} <Soon locale={locale}/></h3><p>{body[locale === 'ar' ? 1 : 0]}</p></article>)}</div>
    </section>
  </>;
}
