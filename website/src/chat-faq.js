// The free part of "Ask JAKH" (owner, 3 December 2026: "like a menu, topic, questions related to it (free version),
// once user start typing AI should revert to that free question suggestion ... can we stay free basically?").
// Topics -> questions -> ready answers, written from the website's own pages. They cost nothing: they never leave the
// browser. Prices come from scripts/commercial-offer.mjs, never typed. Answers use the assistant's small Markdown subset
// (paragraphs, "- " lists, **bold**, [links](/en/...)); English links switch to /ar/ in Arabic automatically.
import { USER_PACKS, SOFTWARE_PRICE_USD, LOWEST_PACK_RATE_USD, PACK_MAX_USERS } from '../scripts/commercial-offer.mjs';
import { WORKFLOW_TOPICS } from './chat-workflows.js';

const pack = id => USER_PACKS.find(item => item.id === id);
const usd = value => `$${value.toLocaleString('en-US')}`;
const team = pack('team'), company = pack('company'), group = pack('group'), starter = pack('starter');

const PRICE_EN = `JAKH is priced per user, and **every app is included** in every pack:
- Starter, up to ${starter.users} users: ${usd(SOFTWARE_PRICE_USD)} per user per month
- Team, up to ${team.users} users: ${usd(team.price)} a month (${usd(team.rate)} per user)
- Company, up to ${company.users} users: ${usd(company.price)} a month (${usd(company.rate)} per user)
- Group, up to ${group.users} users: ${usd(group.price)} a month (${usd(group.rate)} per user)
Extra users cost the pack's per-user rate, and you are always billed the cheaper total. Hosting is separate: Google bills your company directly for the server, and JAKH runs it.
[Pricing and calculator](/en/pricing/) · [DEMO request](/en/demo/)`;
const PRICE_AR = `تُسعَّر JAKH لكل مستخدم، و**جميع التطبيقات مشمولة** في كل باقة:
- البداية، حتى ${starter.users} مستخدمين: ${SOFTWARE_PRICE_USD} دولاراً للمستخدم شهرياً
- الفريق، حتى ${team.users} مستخدماً: ${team.price} دولار شهرياً (${team.rate} دولارات للمستخدم)
- الشركة، حتى ${company.users} مستخدم: ${company.price} دولار شهرياً (${company.rate} دولارات للمستخدم)
- المجموعة، حتى ${group.users} مستخدم: ${group.price.toLocaleString('en-US')} دولار شهرياً (${group.rate} دولارات للمستخدم)
يُحتسب كل مستخدم إضافي بسعر المستخدم في الباقة، ونُصدر الفاتورة دائماً بالإجمالي الأقل. الاستضافة منفصلة: تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله.
[الأسعار والحاسبة](/en/pricing/) · [طلب عرض توضيحي](/en/demo/)`;

/** Each topic: id, title [en, ar], questions: { id, q: [en, ar], a: [en, ar], k: search words (both languages) }. */
export const FAQ_TOPICS = Object.freeze([
  { id: 'pricing', title: ['Prices and hosting', 'الأسعار والاستضافة'], questions: [
    { id: 'cost', q: ['What does JAKH cost?', 'كم تكلفة JAKH؟'], a: [PRICE_EN, PRICE_AR],
      k: 'price prices pricing cost costs how much fee subscription monthly pack packs users per user dollar usd budget cheap expensive سعر أسعار تكلفة كم اشتراك باقة باقات مستخدم دولار شهري رسوم' },
    { id: 'included', q: ['Which apps are included?', 'ما التطبيقات المشمولة؟'],
      a: [`**Every app is in every pack.** Packs differ only by the number of users, never by features: estimating, projects, procurement, stores, plant, certificates, finance, HR and payroll, portals, documents and the Data Centre.
[Explore the apps](/en/platform/) · [Pricing](/en/pricing/)`,
      `**كل التطبيقات مشمولة في كل باقة.** تختلف الباقات بعدد المستخدمين فقط، لا بالميزات: التقدير والمشاريع والمشتريات والمخازن والمعدات والمستخلصات والمالية والموارد البشرية والرواتب والبوابات والمستندات ومركز البيانات.
[استكشف التطبيقات](/en/platform/) · [الأسعار](/en/pricing/)`],
      k: 'apps modules included features tiers edition all what is included module تطبيقات وحدات مشمول ميزات كل' },
    { id: 'hosting', q: ['How is hosting charged?', 'كيف تُحسب الاستضافة؟'],
      a: [`Your company opens a **Google Cloud billing account** in its own name and Google bills you **directly**, separately from the JAKH subscription. JAKH creates the server on that billing account, installs JAKH, sets up the backups and runs it. Your data stays yours, and access to the server stays with JAKH. The pricing page lists the reference server, storage, location and backup requirements. The current website and demo run in the United States.
[Hosting requirements](/en/pricing/#hosting) · [Implementation](/en/implementation/)`,
      `تفتح شركتك **حساب فوترة في Google Cloud** باسمها وتُصدر Google فاتورتها لك **مباشرة** بشكل منفصل عن اشتراك JAKH. تُنشئ JAKH الخادم على حساب الفوترة هذا، وتثبّت JAKH، وتُعد النسخ الاحتياطية، وتتولى تشغيله. بياناتك ملك لك، ويبقى الدخول إلى الخادم لدى JAKH. تعرض صفحة الأسعار المتطلبات المرجعية للخادم والتخزين والموقع والنسخ الاحتياطية. يعمل الموقع والعرض التجريبي الحاليان في الولايات المتحدة.
[متطلبات الاستضافة](/en/pricing/#hosting) · [التنفيذ](/en/implementation/)`],
      k: 'hosting host cloud google server servers data location where hosted backup backups استضافة سحابة خادم خوادم جوجل نسخ احتياطي موقع البيانات' },
    { id: 'large', q: [`More than ${PACK_MAX_USERS} users?`, `أكثر من ${PACK_MAX_USERS} مستخدماً؟`],
      a: [`For more than ${PACK_MAX_USERS} users, we agree a price for your group. The published packs go down to ${usd(LOWEST_PACK_RATE_USD)} per user per month at ${PACK_MAX_USERS} users.
[Ask for a price](/en/contact/)`,
      `لأكثر من ${PACK_MAX_USERS} مستخدماً نتفق معك على سعر يناسب مجموعتك. تنخفض الباقات المنشورة إلى ${LOWEST_PACK_RATE_USD} دولارات للمستخدم شهرياً عند ${PACK_MAX_USERS} مستخدماً.
[اطلب سعراً](/en/contact/)`],
      k: 'large group enterprise more than 250 big company discount 300 500 1000 كبيرة مجموعة أكثر خصم شركة كبيرة' },
  ] },
  { id: 'start', title: ['Demo and getting started', 'العرض التوضيحي والبدء'], questions: [
    { id: 'demo', q: ['How do I get a demo?', 'كيف أحصل على عرض توضيحي؟'],
      a: [`Send the DEMO request form and we reply **within one day** to agree a time. The call is a **45-minute** walk through the workflow you choose: an estimate handover, a purchase, a certificate or a cost review.
[DEMO request](/en/demo/) · [Product tour](/en/product-tour/)`,
      `أرسل نموذج طلب العرض التوضيحي وسنرد **خلال يوم واحد** للاتفاق على موعد. المكالمة عرض لمدة **45 دقيقة** لمسار العمل الذي تختاره: تسليم دراسة أو عملية شراء أو مستخلص أو مراجعة تكلفة.
[طلب عرض توضيحي](/en/demo/) · [جولة المنتج](/en/product-tour/)`],
      k: 'demo demonstration presentation meeting call see show trial book appointment عرض توضيحي تجربة موعد مكالمة اجتماع شاهد' },
    { id: 'try', q: ['Can I try it myself?', 'هل يمكنني تجربته بنفسي؟'],
      a: [`Yes. After the demo call you get **your own sign-in** to a sample contracting company in Dubai, with about a year of connected project history, for up to two weeks. You can switch between job titles, or see what a supplier or the consultant sees. The sample data is shared and reset every night, so please don't enter real business information.
[DEMO request](/en/demo/)`,
      `نعم. بعد مكالمة العرض تحصل على **تسجيل دخول خاص بك** إلى شركة مقاولات تجريبية في دبي، مع سجل مشاريع مترابط لنحو عام، لمدة تصل إلى أسبوعين. يمكنك التنقل بين المسميات الوظيفية أو رؤية ما يراه المورد أو الاستشاري. البيانات التجريبية مشتركة ويُعاد ضبطها كل ليلة، لذا يرجى عدم إدخال معلومات أعمال حقيقية.
[طلب عرض توضيحي](/en/demo/)`],
      k: 'try trial test free trial login sign in account sandbox explore myself تجربة جرب حساب تسجيل دخول بنفسي مجاني' },
    { id: 'implementation', q: ['How long does implementation take?', 'كم يستغرق تنفيذ النظام؟'],
      a: [`Plan for **about three months**, depending on scope, data readiness and your team. We agree the workflows and acceptance checks, rehearse the data migration, train each role, then approve go-live and support together. Implementation, migration, training, support and any charges are agreed in your proposal.
[Implementation](/en/implementation/) · [Move from Excel](/en/data-migration/)`,
      `خطط لنحو **ثلاثة أشهر** بحسب النطاق وجاهزية البيانات وفريقك. نتفق على مسارات العمل واختبارات القبول، ونجرّب ترحيل البيانات، وندرّب كل دور، ثم نعتمد التشغيل والدعم معاً. يُتفق في العرض التجاري على التنفيذ والترحيل والتدريب والدعم وأي رسوم.
[التنفيذ](/en/implementation/) · [الانتقال من Excel](/en/data-migration/)`],
      k: 'implementation implement go live golive time how long months setup set up onboarding training support timeline تنفيذ تطبيق تشغيل مدة كم شهر أشهر إعداد تدريب دعم' },
    { id: 'excel', q: ['Can we move our data from Excel?', 'هل يمكن نقل بياناتنا من Excel؟'],
      a: [`Yes, through the **Implementation & Data Centre**: download a bilingual workbook, fill it in, let JAKH check every row, review the batch, then import it **all or nothing**. Imports need the same permissions as entering records by hand, and approvals, posting and payments are never bulk-loaded.
[Move from Excel](/en/data-migration/)`,
      `نعم، عبر **مركز التنفيذ والبيانات**: نزّل ملف Excel ثنائي اللغة، واملأه، ودع JAKH يفحص كل صف، وراجع الدفعة، ثم استوردها **كاملة أو لا شيء**. يتطلب الاستيراد الصلاحيات نفسها المطلوبة للإدخال اليدوي، ولا تُحمَّل الاعتمادات والترحيل والمدفوعات دفعة واحدة أبداً.
[الانتقال من Excel](/en/data-migration/)`],
      k: 'excel import migration migrate data spreadsheet upload transfer existing data centre move اكسل استيراد ترحيل نقل بيانات جدول رفع' },
  ] },
  { id: 'commercial', title: ['Estimating, cost and certificates', 'التقدير والتكلفة والمستخلصات'], questions: [
    { id: 'estimating', q: ['How does BOQ estimating work?', 'كيف يعمل تسعير جداول الكميات؟'],
      a: [`Import the BOQ from Excel, price items with **resource build-ups**, keep estimate versions, then hand the award over into the **project budget** with a link back to the estimate.
[Tendering and estimating](/en/solutions/tendering-estimating/)`,
      `استورد جدول الكميات من Excel، وسعّر البنود **بتحليل الموارد**، واحتفظ بنسخ الدراسة، ثم سلّم الترسية إلى **ميزانية المشروع** مع ربطها بالدراسة.
[المناقصات والتقدير](/en/solutions/tendering-estimating/)`],
      k: 'boq estimate estimating tender tendering pricing bid quantities rates build up resource handover award جدول كميات تقدير تسعير مناقصة عطاء دراسة ترسية' },
    { id: 'certificates', q: ['How do certificates, variations and retention work?', 'كيف تعمل المستخلصات والتغييرات والمحتجزات؟'],
      a: [`JAKH keeps measured work, **certificates**, **variations**, **retention** and advance recovery separate and traceable, from measurement to payment:
- Client and subcontract retention are kept apart.
- Approved variations that are not yet billed stay visible.
- Subcontractors apply for payment, and clients respond, in their own portals.
- Bank guarantees and bonds are tracked with their expiry dates.
[Certificates and variations](/en/solutions/commercial-certificates-variations/)`,
      `يحتفظ JAKH بالأعمال المقاسة و**المستخلصات** و**التغييرات** و**المحتجزات** واسترداد الدفعات المقدمة منفصلة وقابلة للتتبع، من القياس حتى الدفع:
- تبقى محتجزات العميل ومحتجزات مقاولي الباطن منفصلة.
- تبقى التغييرات المعتمدة غير المفوترة ظاهرة.
- يقدّم مقاولو الباطن طلبات الدفع ويرد العملاء عبر بواباتهم.
- تُتابع خطابات الضمان والكفالات مع تواريخ انتهائها.
[المستخلصات والتغييرات](/en/solutions/commercial-certificates-variations/)`],
      k: 'certificate certificates ipc interim payment progress billing variation variations vo retention advance subcontract final account claim مستخلص مستخلصات شهادة دفعة تغيير تغييرات أوامر تغيير محتجزات دفعة مقدمة مقاول باطن حساب ختامي' },
    { id: 'cost', q: ['Can I see budget, actual and forecast cost?', 'هل أرى الميزانية والتكلفة الفعلية والمتوقعة؟'],
      a: [`Yes. Budget, commitments, actuals and **cost-to-complete** sit on one record, with the documents behind each total. There are **more than 80 reports**, including CVR, earned value and S-curve, WIP and a 13-week cash forecast, exportable to Excel or PDF.
[Cost control and reporting](/en/solutions/cost-control-finance-reporting/)`,
      `نعم. الميزانية والالتزامات والتكاليف الفعلية و**التكلفة حتى الإنجاز** في سجل واحد، مع المستندات وراء كل إجمالي. وتتوفر **أكثر من 80 تقريراً** منها CVR والقيمة المكتسبة ومنحنى S والأعمال قيد التنفيذ وتوقع نقدي لـ 13 أسبوعاً، مع التصدير إلى Excel أو PDF.
[ضبط التكاليف والتقارير](/en/solutions/cost-control-finance-reporting/)`],
      k: 'cost control budget actual forecast cvr earned value report reports reporting overrun margin cash flow wip dashboard تكلفة ميزانية فعلي متوقع تقرير تقارير قيمة مكتسبة تدفق نقدي هامش لوحة' },
  ] },
  { id: 'site', title: ['Site, procurement and plant', 'الموقع والمشتريات والمعدات'], questions: [
    { id: 'procurement', q: ['How do procurement and stores work?', 'كيف تعمل المشتريات والمخازن؟'],
      a: [`Requisitions, purchases, receipts released by quality, issues and returns are all **traced to the BOQ**, with lot or serial installation records. Suppliers can answer quotations and submit draft bills in their own portal.
[Procurement and site](/en/solutions/procurement-site-operations/) · [Portals](/en/portals/)`,
      `طلبات الشراء والمشتريات والاستلام بعد فحص الجودة والصرف والمرتجعات كلها **مرتبطة بجدول الكميات**، مع سجلات التركيب بالدفعة أو الرقم التسلسلي. ويمكن للموردين الرد على طلبات الأسعار وتقديم مسودات الفواتير عبر بوابتهم.
[المشتريات والموقع](/en/solutions/procurement-site-operations/) · [البوابات](/en/portals/)`],
      k: 'procurement purchase purchasing po requisition supplier suppliers stores stock inventory warehouse material materials delivery مشتريات شراء طلب شراء مورد موردين مخزن مخازن مواد توريد مستودع' },
    { id: 'plant', q: ['Does it manage plant and equipment?', 'هل يدير المعدات والآليات؟'],
      a: [`Yes. Book machines and crews to projects and WBS items, follow **hour-meter servicing**, breakdowns, repair parts, vehicles, hired-in plant and fixed-asset depreciation, and see what each machine costs.
[Plant and equipment](/en/plant-equipment/)`,
      `نعم. احجز الآليات والطواقم للمشاريع وبنود هيكل العمل، وتابع **الصيانة حسب عداد الساعات** والأعطال وقطع الغيار والمركبات والمعدات المستأجرة واستهلاك الأصول الثابتة، واعرف تكلفة كل آلية.
[المعدات والآليات](/en/plant-equipment/)`],
      k: 'plant equipment fleet vehicle vehicles machine machinery maintenance servicing breakdown hire depreciation asset معدات آليات مركبات أسطول صيانة أعطال استئجار استهلاك أصول' },
    { id: 'documents', q: ['Does it handle documents, quality and HSE?', 'هل يدير المستندات والجودة والسلامة؟'],
      a: [`Yes. JAKH includes a built-in **document management system** for drawings, revisions and correspondence, plus RFIs, submittals, inspections and safety records on the same project. The consultant answers in their own portal.
[Documents, quality and HSE](/en/quality-documents/)`,
      `نعم. يتضمن JAKH **نظاماً مدمجاً لإدارة المستندات** للمخططات والإصدارات والمراسلات، إلى جانب طلبات الاستيضاح والاعتمادات الفنية والفحوصات وسجلات السلامة على المشروع نفسه. ويرد الاستشاري عبر بوابته.
[المستندات والجودة والسلامة](/en/quality-documents/)`],
      k: 'document documents dms drawing drawings revision quality qa qc hse safety rfi submittal inspection ncr مستند مستندات مخطط مخططات جودة سلامة فحص استيضاح اعتماد فني' },
  ] },
  { id: 'people', title: ['HR and payroll', 'الموارد البشرية والرواتب'], questions: [
    { id: 'payroll', q: ['Does it handle payroll and WPS?', 'هل يشمل الرواتب ونظام حماية الأجور؟'],
      a: [`Yes. Monthly payroll comes from each employee's contract, with **English and Arabic payslips**, end-of-service gratuity and the **WPS salary file** for your bank or exchange house. HR approves and Finance posts as two separate steps. JAKH does not pay salaries itself; your WPS agent and payroll policies are confirmed during setup.
[People and payroll](/en/people-payroll/)`,
      `نعم. تُحتسب الرواتب الشهرية من عقد كل موظف، مع **قسائم راتب بالعربية والإنجليزية** ومكافأة نهاية الخدمة و**ملف الرواتب لنظام حماية الأجور** لمصرفك أو شركة الصرافة. تعتمد الموارد البشرية وترحّل المالية في خطوتين منفصلتين. لا يدفع JAKH الرواتب بنفسه، ويُتفق على وكيل حماية الأجور وسياسات الرواتب أثناء الإعداد.
[الموظفون والرواتب](/en/people-payroll/)`],
      k: 'payroll salary salaries wps wage payslip gratuity end of service pay hr human resources رواتب راتب حماية الأجور قسيمة مكافأة نهاية الخدمة موارد بشرية أجور' },
    { id: 'leave', q: ['Does it follow UAE leave and HR rules?', 'هل يتبع قواعد الإجازات في الإمارات؟'],
      a: [`Yes. UAE leave types come with their rules (annual, sick, maternity, parental, bereavement, study, Hajj and unpaid), along with UAE employment contracts and visa, work permit and Emirates ID expiry dates shown in red when due. Managers see their team in **My team**, and pay details stay with HR.
[People and payroll](/en/people-payroll/)`,
      `نعم. أنواع الإجازات في الإمارات مع قواعدها (السنوية والمرضية والوضع والوالدية والحداد والدراسية والحج وغير المدفوعة)، مع عقود العمل الإماراتية وتواريخ انتهاء التأشيرة وتصريح العمل والهوية الإماراتية بالأحمر عند اقترابها. يرى المدير فريقه في **«فريقي»**، وتبقى تفاصيل الرواتب لدى الموارد البشرية.
[الموظفون والرواتب](/en/people-payroll/)`],
      k: 'leave vacation holiday sick maternity uae labour law visa emirates id contract employee mohre إجازة إجازات سنوية مرضية تأشيرة هوية عقد موظف قانون العمل' },
  ] },
  { id: 'platform', title: ['Arabic, countries and access', 'العربية والدول والصلاحيات'], questions: [
    { id: 'arabic', q: ['Is it fully in Arabic?', 'هل النظام بالعربية بالكامل؟'],
      a: [`Yes. **Every screen, document and report** is in Arabic and English, with proper right-to-left layout, and the main documents such as client payment certificates and cost reports print in either language.
[The platform](/en/platform/)`,
      `نعم. **كل شاشة ومستند وتقرير** بالعربية والإنجليزية مع تخطيط صحيح من اليمين إلى اليسار، وتُطبع المستندات الرئيسية مثل مستخلصات العملاء وتقارير التكلفة بأي من اللغتين.
[المنصة](/en/platform/)`],
      k: 'arabic english language languages rtl bilingual translation عربي عربية انجليزي إنجليزية لغة لغتين ترجمة' },
    { id: 'saudi', q: ['Does it work in Saudi Arabia?', 'هل يعمل في السعودية؟'],
      a: [`Yes. A Saudi company runs with the **Saudi riyal**, the Saudi chart of accounts and **15% VAT**, plus Saudi employment records. ZATCA e-invoicing (Fatoora) is set up with each registered entity during implementation and accepted separately. UAE and Saudi companies can run side by side.
[Saudi Arabia](/en/saudi-arabia/) · [GCC contractors](/en/gcc-contractors/)`,
      `نعم. تعمل الشركة السعودية **بالريال السعودي** ودليل الحسابات السعودي و**ضريبة القيمة المضافة 15%**، مع سجلات التوظيف السعودية. يُعدّ الربط مع الفوترة الإلكترونية لدى الزكاة والضريبة (فاتورة) لكل منشأة مسجلة أثناء التنفيذ ويُقبل بشكل منفصل. ويمكن تشغيل شركات إماراتية وسعودية جنباً إلى جنب.
[السعودية](/en/saudi-arabia/) · [مقاولو الخليج](/en/gcc-contractors/)`],
      k: 'saudi ksa riyal zatca fatoora e-invoicing vat gcc qiwa country countries multi company السعودية سعودي ريال الزكاة فاتورة فوترة إلكترونية ضريبة الخليج دول' },
    { id: 'access', q: ['How is access controlled?', 'كيف تُدار الصلاحيات؟'],
      a: [`Give each person a **job title**: 28 ready-to-use titles cover the usual contracting roles, and access follows the role, limited to the user's company and projects. Each user can add two-step sign-in, and nobody approves two steps of the same document.
[For every role](/en/roles/)`,
      `امنح كل شخص **مسمى وظيفياً**: 28 مسمى جاهزاً تغطي أدوار المقاولات المعتادة، وتتبع الصلاحيات الدور ضمن شركة المستخدم ومشاريعه. ويمكن لكل مستخدم تفعيل التحقق بخطوتين، ولا يعتمد أحد خطوتين في المستند نفسه.
[لكل دور](/en/roles/)`],
      k: 'access permission permissions role roles security users job title login two factor 2fa صلاحيات صلاحية دور أدوار أمان مسمى وظيفي تحقق' },
    { id: 'portals', q: ['Can consultants and suppliers use it?', 'هل يستخدمه الاستشاري والموردون؟'],
      a: [`Yes, through their own **portals**: the consultant answers RFIs and inspections, suppliers answer quotations and submit draft bills, subcontractors apply for payment, and clients respond to certificates. Nothing is shared by default; you grant access per contact and per project.
[Portals](/en/portals/)`,
      `نعم، عبر **بواباتهم الخاصة**: يرد الاستشاري على طلبات الاستيضاح والفحوصات، ويرد الموردون على طلبات الأسعار ويقدمون مسودات الفواتير، ويقدّم مقاولو الباطن طلبات الدفع، ويرد العملاء على المستخلصات. لا يُشارك أي شيء افتراضياً، وتمنح الصلاحية لكل جهة ولكل مشروع.
[البوابات](/en/portals/)`],
      k: 'portal portals consultant engineer supplier subcontractor client owner external بوابة بوابات استشاري مورد مقاول باطن عميل مالك' },
  ] },
  { id: 'ai', title: ['AI in JAKH', 'الذكاء الاصطناعي في JAKH'], questions: [
    { id: 'ai', q: ['Can I use AI with my JAKH data?', 'هل يمكن استخدام الذكاء الاصطناعي مع بياناتي؟'],
      a: [`Yes. Connect the AI assistant you already use (through MCP) and ask about your projects in English or Arabic. It signs in as you and **sees only what you may see**. It reads and prepares drafts, but never approves, posts, pays or deletes, and every connection and question is recorded. An administrator can switch AI off at any time.
[AI in JAKH](/en/ai/)`,
      `نعم. اربط مساعد الذكاء الاصطناعي الذي تستخدمه (عبر MCP) واسأل عن مشاريعك بالعربية أو الإنجليزية. يسجّل الدخول باسمك و**يرى ما يُسمح لك برؤيته فقط**. يقرأ ويُعدّ المسودات، لكنه لا يعتمد ولا يرحّل ولا يدفع ولا يحذف أبداً، وتُسجَّل كل ربط وكل سؤال. ويمكن للمسؤول إيقاف الذكاء الاصطناعي في أي وقت.
[الذكاء الاصطناعي](/en/ai/)`],
      k: 'ai artificial intelligence mcp chatgpt claude assistant copilot ذكاء اصطناعي مساعد' },
  ] },
  { id: 'partners', title: ['Referral partner programme', 'برنامج الشركاء بالإحالة'], questions: [
    { id: 'how', q: ['How does the referral programme work?', 'كيف يعمل برنامج الإحالة؟'],
      a: [`Introduce a contracting company and **earn 20% commission on its subscription**. Four steps:
- Apply with the short form (no fee to join).
- We confirm you as a partner within one working day.
- Register each referral; we confirm within two working days whether it is accepted.
- When the customer has fully paid its first year, we pay your 20%.
JAKH handles the demos, implementation and support. Anyone can join: individuals, freelancers and companies, in any country.
[Partner programme](/en/partners/) · [Partner agreement](/en/partners/agreement/)`,
      `عرّفنا بشركة مقاولات **واحصل على عمولة 20% من اشتراكها**. أربع خطوات:
- قدّم طلب الانضمام بالنموذج القصير (بلا رسوم).
- نؤكد انضمامك شريكاً خلال يوم عمل واحد.
- سجّل كل إحالة، ونؤكد خلال يومي عمل قبولها من عدمه.
- عندما يسدد العميل سنته الأولى بالكامل ندفع لك 20%.
تتولى JAKH العروض والتنفيذ والدعم. يمكن لأي شخص الانضمام: الأفراد والمستقلون والشركات من أي دولة.
[برنامج الشركاء](/en/partners/) · [اتفاقية الشريك](/en/partners/agreement/)`],
      k: 'partner partners referral refer affiliate agent introduce join programme program شريك شركاء إحالة احالة وكيل موزع انضمام برنامج' },
    { id: 'commission', q: ['How is the commission worked out?', 'كيف تُحتسب العمولة؟'],
      a: [`**20% of first-year subscription fees JAKH actually receives**, after discounts and excluding VAT and other taxes. Commission is payable after the customer pays the full first-year subscription. Renewals and separate service fees are excluded.
[Partner programme](/en/partners/) · [Partner agreement](/en/partners/agreement/)`,
      `**20% من رسوم اشتراك السنة الأولى التي تستلمها JAKH فعلاً**، بعد الخصومات ودون ضريبة القيمة المضافة والضرائب الأخرى. تُدفع العمولة بعد سداد العميل كامل اشتراك السنة الأولى. لا تشمل العمولة التجديدات ورسوم الخدمات المنفصلة.
[برنامج الشركاء](/en/partners/) · [اتفاقية الشريك](/en/partners/agreement/)`],
      k: 'commission percent 20 how much earn earning payout reward vat discount renewal عمولة نسبة كم أربح ربح مكافأة تجديد خصم' },
    { id: 'payment', q: ['When and how are partners paid?', 'متى وكيف يُدفع للشريك؟'],
      a: [`Within **30 days** after the customer has fully paid its first year, by **bank transfer in US dollars** to an account in your name or your company's name. Bank and transfer charges are on the partner's side. If a transfer to your country is not possible, we agree another lawful way.
[Partner programme](/en/partners/)`,
      `خلال **30 يوماً** بعد أن يسدد العميل سنته الأولى بالكامل، **بتحويل بنكي بالدولار الأمريكي** إلى حساب باسمك أو باسم شركتك. رسوم البنك والتحويل على الشريك. وإذا تعذّر التحويل إلى بلدك نتفق معك على طريقة نظامية أخرى.
[برنامج الشركاء](/en/partners/)`],
      k: 'paid payment pay when transfer bank dollars usd fees charges payout دفع يدفع متى تحويل بنكي دولار رسوم' },
    { id: 'resell', q: ['Can I resell JAKH?', 'هل يمكنني إعادة بيع JAKH؟'],
      a: [`Not at the moment. It is a **referral** programme: the customer signs with JAKH directly and we invoice them. We are happy to talk about other ways of working with active partners later. Accepted referrals are protected for six months from registration. JAKH checks eligibility before confirming acceptance; submitting a company name alone does not reserve it.
[Partner programme](/en/partners/) · [Contact us](/en/contact/)`,
      `ليس حالياً. البرنامج **برنامج إحالة**: يتعاقد العميل مع JAKH مباشرة ونصدر له الفواتير. يسعدنا الحديث عن أشكال تعاون أخرى مع الشركاء النشطين لاحقاً. تُحفظ الإحالة المقبولة ستة أشهر من التسجيل. تتحقق JAKH من الأهلية قبل تأكيد القبول؛ ولا يكفي إرسال اسم الشركة لحجزها.
[برنامج الشركاء](/en/partners/) · [تواصل معنا](/en/contact/)`],
      k: 'resell reseller distributor distribution white label exclusive territory إعادة بيع موزع توزيع حصري وكالة' },
  ] },
  { id: 'contact', title: ['Talk to the team', 'تحدث مع الفريق'], questions: [
    { id: 'contact', q: ['How do I contact JAKH?', 'كيف أتواصل مع JAKH؟'],
      a: [`Use the **contact form** for questions about the product, the subscription or your project, or the **DEMO request** for a guided demonstration. We reply within one day.
[Contact us](/en/contact/) · [DEMO request](/en/demo/)`,
      `استخدم **نموذج التواصل** للأسئلة عن المنتج أو الاشتراك أو مشروعك، أو **طلب العرض التوضيحي** لعرض موجّه. نرد خلال يوم واحد.
[تواصل معنا](/en/contact/) · [طلب عرض توضيحي](/en/demo/)`],
      k: 'contact email phone call talk sales support reach help whatsapp number address تواصل اتصال بريد هاتف رقم مبيعات دعم مساعدة واتساب عنوان' },
    { id: 'about', q: ['Who is behind JAKH?', 'من وراء JAKH؟'],
      a: [`JAKH is a new ERP built for contractors in the UAE and Saudi Arabia, by a founder with 16 years in construction software and AI. The product is live, and we are choosing our first contracting teams, who work directly with the people who build JAKH.
[About JAKH](/en/about/)`,
      `JAKH نظام ERP جديد مصمم للمقاولين في الإمارات والسعودية، أسسه شخص يمتلك 16 عاماً من الخبرة في برمجيات البناء والذكاء الاصطناعي. المنتج يعمل الآن، ونختار فرق المقاولات الأولى التي تعمل مباشرة مع من يبنون JAKH.
[عن JAKH](/en/about/)`],
      k: 'about company who founder team history new customers references عن الشركة من المؤسس فريق عملاء جديد' },
  ] },
  ...WORKFLOW_TOPICS,
].map(topic => Object.freeze({ ...topic, questions: Object.freeze(topic.questions.map(item => Object.freeze(item))) })));

// ---- Type-ahead search over the ready questions (runs in the browser; free) ----

const ARABIC_MARKS = /[ً-ٰٟـ]/g;
export function normalise(text) {
  return text.toLowerCase().replace(/اً|ًا/g, '').replace(ARABIC_MARKS, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
    .replace(/ؤ/g, 'و').replace(/ئ/g, 'ي').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}
const STOP = new Set('a an the is are do does can i we you it of to in on for and or how what which when who my our your with me there be this that about any جدا هل ما ماذا كيف كم من في على عن او و مع هو هي هذا هذه ان الى إلى لي لنا'.split(' ').map(normalise));
const words = text => normalise(text).split(' ').filter(word => word && !STOP.has(word));
const stem = word => word.replace(/^(ال|وال|بال|لل)(?=..)/, '').replace(/(?<=...)(ies|es|s|ات|ين|ون)$/, '');

// Words of the question itself count most, then its search words, then the topic's title.
const INDEX = FAQ_TOPICS.flatMap(topic => topic.questions.map(item => {
  const terms = new Map();
  for (const [text, weight] of [[`${topic.title[0]} ${topic.title[1]}`, 1], [item.k, 2], [`${item.q[0]} ${item.q[1]}`, 3]]) {
    for (const term of words(text).map(stem)) terms.set(term, Math.max(weight, terms.get(term) || 0));
  }
  const searchAliases = (item.searchAliases ?? []).map(alias => {
    const text = normalise(alias);
    // Arabic conjunctions and prepositions are often attached to the first word.
    const forms = /^[\u0600-\u06ff].+ /.test(text)
      ? [text, ...['و', 'ب', 'ل'].map(prefix => prefix + text)] : [text];
    return { phrases: forms.map(form => ` ${form} `), score: 6 + 4 * text.split(' ').length };
  });
  return { topic, item, terms, searchAliases };
}));

const vocabulary = new Set([...STOP, ...INDEX.flatMap(({ topic, item }) =>
  [item.k, ...item.q, ...topic.title, ...(item.searchAliases ?? [])].flatMap(text => normalise(text).split(' ')))]);
const vocabularyByLength = new Map();
for (const word of vocabulary) {
  const group = vocabularyByLength.get(word.length) ?? [];
  group.push(word);
  vocabularyByLength.set(word.length, group);
}

function oneEditApart(left, right) {
  if (Math.abs(left.length - right.length) > 1) return false;
  if (left.length > right.length) return oneEditApart(right, left);
  let at = 0;
  while (at < left.length && left[at] === right[at]) at++;
  if (left.length !== right.length) return left.slice(at) === right.slice(at + 1);
  if (at === left.length) return false;
  return left.slice(at + 1) === right.slice(at + 1)
    || (left[at] === right[at + 1] && left[at + 1] === right[at] && left.slice(at + 2) === right.slice(at + 2));
}

function repairSearchWords(text) {
  const tokens = text.split(' ');
  const repaired = [];
  for (let at = 0; at < tokens.length; at++) {
    const token = tokens[at];
    const next = tokens[at + 1];
    if (next && (!vocabulary.has(token) || !vocabulary.has(next)) && vocabulary.has(token + next)) {
      repaired.push(token + next);
      at++;
    } else if (token.length >= 4 && !vocabulary.has(token) && !vocabulary.has(stem(token))) {
      const matches = [token.length - 1, token.length, token.length + 1]
        .flatMap(length => vocabularyByLength.get(length) ?? [])
        .filter(candidate => oneEditApart(token, candidate));
      repaired.push(matches.length === 1 ? matches[0] : token);
    } else {
      repaired.push(token);
    }
  }
  return repaired.join(' ');
}

/** The ready questions that best match what the visitor is typing: up to `limit`, best first. */
export function searchFaq(query, limit = 3) {
  const normalized = normalise(query);
  const intent = /\b(?:commissions?|(?:partner|referral) payouts?)\b|عمول/.test(normalized) ? 'partners/commission'
    : /\b(?:demos?|demonstrations?)\b|عرض (?:توضيحي|تجريبي|موجه)|ديمو/.test(normalized) ? 'start/demo'
      : /^(?:كم السعر|كم سعر النظام|السعر|الاسعار|سعر الاشتراك|pricing)$/.test(normalized) ? 'pricing/cost' : '';
  const repaired = repairSearchWords(normalized);
  const phrases = [` ${normalized} `, ` ${repaired} `];
  const typed = words(repaired).map(stem).filter(word => word.length >= 2);
  if (!typed.length) return [];
  const last = typed.length - 1;
  const intentTopic = intent.split('/')[0];
  const entries = intentTopic ? INDEX.filter(entry => entry.topic.id === intentTopic) : INDEX;
  const scored = entries.map(entry => {
    let score = intent === `${entry.topic.id}/${entry.item.id}` ? 100 : 0;
    // Exact aliases identify a specific workflow even when the query also
    // contains generic words shared by several FAQs.
    const aliasScore = entry.searchAliases.reduce((best, alias) =>
      alias.phrases.some(form => phrases.some(phrase => phrase.includes(form))) ? Math.max(best, alias.score) : best, 0);
    score += aliasScore;
    typed.forEach((word, index) => {
      if (entry.terms.has(word)) score += entry.terms.get(word);
      // The word still being typed may be a prefix; any word of 4+ letters may be part of a longer one.
      else if ((index === last || word.length >= 4) && [...entry.terms.keys()].some(term => term.startsWith(word) || word.length >= 5 && term.length >= 5 && word.startsWith(term))) score += 0.5;
    });
    return { ...entry, score };
  }).filter(entry => entry.score > 0);
  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, limit).map(({ topic, item }) => ({ topic, item }));
}
