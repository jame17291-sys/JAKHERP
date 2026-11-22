import { ArrowRightIcon, CalendarCheckIcon, CoinsIcon, GaugeIcon, TruckIcon, WrenchIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;

// Maintained product capability: r14 foundation plus reviewed current hire-in workflow.
// Screenshots are identified as product preview; this website does not deploy the ERP.
// Foundation: jakh.resource.assignment (booking, capacity
// and breakdown checks, actual-cost entry accepted before posting), the native Maintenance and
// Fleet apps with jakh_resources' hour meters, repair parts and fixed asset register, and the Plant &
// Equipment Manager role centre. No figures, so nothing needs a demo label.
const PLANT_AREAS = [
  { icon: CalendarCheckIcon, title: ['Plant on projects', 'المعدات في المشاريع'],
    body: ['Book a machine or crew to a project and a released WBS item for set dates and a share of its time.', 'احجز معدة أو فريق عمل لمشروع ولبند معتمد في هيكل تجزئة العمل، لفترة محددة وبنسبة من وقته.'],
    points: [
      ['Approval stops a booking that would take a machine past 100% of its time across the company’s projects. Other projects’ details stay hidden.', 'يمنع الاعتماد أي حجز يتجاوز 100% من وقت المعدة عبر مشاريع الشركة، دون كشف تفاصيل المشاريع الأخرى.'],
      ['Approval also stops a booking for a machine with an open breakdown, or one that is archived or scrapped. Reporting a breakdown flags the machine’s current and future bookings.', 'ويمنع الاعتماد كذلك حجز معدة عليها عطل مفتوح أو مؤرشفة أو مُخرجة من الخدمة، وعند الإبلاغ عن عطل تُنبَّه الحجوزات الحالية والقادمة لتلك المعدة.'],
      ['An approved booking cannot be edited. Cancel it and book again, so the record shows what changed.', 'لا يمكن تعديل الحجز بعد اعتماده؛ ألغِه واحجز من جديد ليبقى السجل موضحاً ما تغيّر.'],
      ['When the work ends, enter the actual hours, cost and source reference. JAKH prepares a cost entry for the same WBS item.', 'عند انتهاء العمل، أدخل الساعات والتكلفة الفعلية ومرجع المصدر، فيُعدّ JAKH قيد تكلفة للبند نفسه في هيكل تجزئة العمل.'],
      ['A manager or finance user accepts it before it is posted to the plant’s own cost and clearing accounts. Mistakes are corrected with a new entry, not an edit.', 'يقبله المدير أو المستخدم المالي قبل ترحيله إلى حسابي التكلفة والتسوية الخاصين بالمعدة، وتُصحَّح الأخطاء بقيد جديد لا بالتعديل.'],
    ] },
  { icon: WrenchIcon, title: ['Maintenance', 'الصيانة'],
    body: ['Keep an equipment register and record planned servicing and breakdowns against each machine.', 'احتفظ بسجل للمعدات، وسجّل الصيانة المخطط لها والأعطال لكل معدة.'],
    points: [
      ['Equipment by category, with serial number and cost. Load your current list from the implementation workbook.', 'المعدات حسب الفئة مع الرقم التسلسلي والتكلفة، ويمكنك تحميل قائمتك الحالية من مصنف مركز التهيئة والبيانات.'],
      ['Preventive and breakdown requests, each with a scheduled date and the date the problem was reported.', 'طلبات صيانة وقائية وطلبات أعطال، لكل منها موعد مجدول وتاريخ الإبلاغ عن المشكلة.'],
      ['Hour-meter readings, also taken from the hours of completed bookings. A reading cannot be changed; a correction needs a reason.', 'قراءات عداد الساعات، وتؤخذ أيضاً من ساعات الحجوزات المكتملة. لا تُعدَّل القراءة، والتصحيح يتطلب ذكر السبب.'],
      ['Servicing every set number of hours: when a machine is due, JAKH raises the preventive request itself.', 'صيانة كل عدد محدد من الساعات: عند استحقاق الصيانة يُنشئ JAKH طلب الصيانة الوقائية تلقائياً.'],
      ['Spare parts listed on a repair are issued by stores from a warehouse at stock value, and unused parts are returned. Parts cost shows per request and per machine.', 'تُدرج قطع الغيار على طلب الإصلاح وتصرفها المخازن من المستودع بقيمة المخزون، وتُعاد القطع غير المستخدمة. وتظهر تكلفة القطع لكل طلب ولكل معدة.'],
      ['Lists of overdue maintenance and open breakdowns to follow up, and a maintenance analysis report.', 'قوائم بالصيانة المتأخرة والأعطال المفتوحة للمتابعة، وتقرير تحليل الصيانة.'],
    ] },
  { icon: TruckIcon, title: ['Vehicles', 'المركبات'],
    body: ['Keep each vehicle with its contracts, service history and what it really costs.', 'احتفظ بكل مركبة مع عقودها وسجل خدماتها وتكلفتها الحقيقية.'],
    points: [
      ['Record services and their cost against each vehicle.', 'سجّل الخدمات وتكلفتها لكل مركبة.'],
      ['See contracts that have expired or end within 30 days.', 'اعرض العقود المنتهية أو التي تنتهي خلال 30 يوماً.'],
      ['Follow services that are still to be completed.', 'تابع الخدمات التي لم تكتمل بعد.'],
      ['Traffic fines and Salik and Darb tolls, matched to the driver at the time.', 'المخالفات المرورية ورسوم سالك ودرب، مع ربطها بالسائق وقت وقوعها.'],
      ['Accidents with the police report, repair cost, insurance claim and the net cost to the company.', 'الحوادث مع تقرير الشرطة وتكلفة الإصلاح ومطالبة التأمين وصافي التكلفة على الشركة.'],
      ['Fuel fills with km per litre.', 'تعبئات الوقود مع الكيلومترات لكل لتر.'],
      ['Cost of ownership per vehicle, the running cost per km and a fleet cost report.', 'تكلفة امتلاك كل مركبة وتكلفة التشغيل لكل كيلومتر وتقرير تكاليف الأسطول.'],
    ] },
  { icon: GaugeIcon, title: ['Hire, tools and charging', 'الاستئجار والعدد والتحميل'],
    body: ['Charge projects for the plant they use, and know where every tool is.', 'حمّل المشاريع تكلفة المعدات التي تستخدمها، واعرف مكان كل عدّة.'],
    points: [
      ['Internal hire charged to projects from rate cards, with idle time shown and recovery compared with ownership cost.', 'تأجير داخلي يُحمَّل على المشاريع من بطاقات الأسعار، مع إظهار وقت التوقف ومقارنة الاسترداد بتكلفة الملكية.'],
      ['Hired-in equipment from receipt to off-hire, with a list of rentals you could avoid.', 'المعدات المستأجرة من الاستلام إلى إنهاء الاستئجار، مع قائمة بالإيجارات التي يمكن تجنبها.'],
      ['Returnable tools signed out to a person or site, transfers between yard and sites, and damage charged or written down.', 'العدد المرتجعة تُسلَّم لشخص أو موقع، مع التحويل بين الساحة والمواقع، وتحميل التلف أو شطبه.'],
      ['Site requests for equipment matched to machines by what they can do.', 'طلبات الموقع للمعدات تُطابَق مع الآليات بحسب قدراتها.'],
    ] },
  { icon: CoinsIcon, title: ['Asset value', 'قيمة الأصول'],
    body: ['Keep a fixed asset register for finance, linked to the machines it covers.', 'احتفظ بسجل للأصول الثابتة لدى المالية، مرتبط بالمعدات التي يشملها.'],
    points: [
      ['Straight-line depreciation by month, prepared as draft entries that finance reviews and posts.', 'إهلاك بطريقة القسط الثابت شهرياً، يُعدّ كقيود مسودة تراجعها المالية وترحّلها.'],
      ['Net book value shown on the machine itself.', 'يظهر صافي القيمة الدفترية على المعدة نفسها.'],
      ['Disposal records the gain or loss and takes the machine out of service.', 'يسجّل الاستبعاد الربح أو الخسارة ويُخرج المعدة من الخدمة.'],
    ] },
];

const WORKSPACE = [
  ['Plant available: the share of equipment with no open breakdown', 'جاهزية المعدات: نسبة المعدات التي ليس لها عطل مفتوح'],
  ['The planned share of maintenance completed in the last 90 days', 'نسبة الصيانة المخطط لها من الصيانة المنجزة خلال آخر 90 يوماً'],
  ['Maintenance completed each month, planned against breakdowns', 'الصيانة المنجزة شهرياً: المخطط لها مقابل الأعطال'],
  ['Breakdowns reported, open requests, vehicles and fleet service costs', 'الأعطال المُبلغ عنها والطلبات المفتوحة والمركبات وتكاليف خدمات الأسطول'],
  ['Reminders for services due by hours, booked plant with an open breakdown and repair parts waiting for stores', 'تنبيهات بالصيانات المستحقة حسب الساعات والآليات المحجوزة عليها عطل مفتوح وقطع الإصلاح بانتظار المخازن'],
];

export const PLANT_SECTION_ID = 'plant';

export function PlantSection({ locale }) {
  const ar = locale === 'ar';
  return <section className="container plant-section" id={PLANT_SECTION_ID}>
    <div className="plant-heading"><p className="eyebrow">{word(locale, 'FROM BOOKING TO COST', 'من الحجز إلى التكلفة')}</p>
      <h2>{word(locale, 'Book plant to the job, keep it working and see what it costs.', 'احجز المعدات للمشروع، وحافظ على جاهزيتها، واعرف تكلفتها.')}</h2>
      <p>{word(locale, 'Machines, crews and vehicles sit in the same system as your projects and budgets. Plant time reaches project cost only after review, and the plant team follows breakdowns, servicing and vehicle contracts in one place.', 'تُدار المعدات وفرق العمل والمركبات في النظام نفسه الذي يضم مشاريعك وميزانياتك. لا يدخل وقت المعدات في تكلفة المشروع إلا بعد المراجعة، ويتابع فريق المعدات الأعطال والصيانة وعقود المركبات في مكان واحد.')}</p></div>
    <div className="plant-grid">{PLANT_AREAS.map(({ icon: Icon, title, body, points }) => <article key={title[0]}><Icon size={28} aria-hidden="true"/><h3>{title[ar ? 1 : 0]}</h3><p>{body[ar ? 1 : 0]}</p>
      <ul className="plant-points">{points.map(([en, arabic]) => <li key={en}>{ar ? arabic : en}</li>)}</ul></article>)}</div>
    <div className="plant-workspace"><div><GaugeIcon size={28} aria-hidden="true"/><h3>{word(locale, 'The Plant & Equipment Manager’s workspace', 'مساحة عمل مدير الآليات والمعدات')}</h3>
      <p>{word(locale, 'This job title gives access to plant, maintenance and fleet without purchasing, stores or finance approvals. Workshop supervisors, maintenance technicians and fleet coordinators have job titles of their own. The manager’s workspace shows:', 'يمنح هذا المسمى الوظيفي صلاحية المعدات والصيانة والأسطول دون اعتمادات المشتريات أو المخازن أو المالية. ولمشرف الورشة وفني الصيانة ومنسق الأسطول مسميات وظيفية خاصة بهم. وتعرض مساحة عمل المدير:')}</p>
      <a className="text-link" href={`${url(locale, 'roles')}#supply`}>{word(locale, 'See job titles and access', 'اطّلع على المسميات الوظيفية والصلاحيات')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div>
      <ul className="plant-points">{WORKSPACE.map(([en, arabic]) => <li key={en}>{ar ? arabic : en}</li>)}</ul></div>
    <p className="plant-note">{word(locale, 'Hired-in plant has on-hire and off-hire records, due dates and supplier-bill checks. Keep supplier hire, internal recharge and ownership cost separate.', 'تتوفر للمعدات المستأجرة سجلات بدء الاستئجار وإنهائه وتواريخ الاستحقاق وفحوص فواتير الموردين. افصل الاستئجار من المورد عن التأجير الداخلي وتكلفة الملكية.')}</p>
  </section>;
}
