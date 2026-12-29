import { useState } from 'react';
import { ArrowRightIcon, ChartBarIcon, CheckCircleIcon, ClipboardTextIcon, FileXlsIcon, HandshakeIcon, SealCheckIcon, TruckIcon, WrenchIcon } from '@phosphor-icons/react';
import { DESIGNATION_PRESET_COUNT } from './release-status.js';
import { pageById } from '../scripts/site-routes.mjs';
import { PricingTeaser } from './commercial-experience.jsx';
import { PeopleTeaser } from './capability-pages.jsx';
import { fullScreen } from './screens.js';
import { ScreenPicture } from './screen-picture.jsx';
import { VideoPlayer } from './product-video.jsx';

const path = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;

export function RebuiltHome({page,t,components}) {
  const locale=page.locale, ar=locale==='ar';
  const {ButtonLink,TextLink}=components;
  const demo=path(locale,'demo')+'#enquiry-form';
  return <>
    <section className="new-hero" aria-labelledby="hero-title"><div className="container new-hero-layout">
      <div className="new-hero-copy"><p className="eyebrow">{ar?'نظام ERP للمقاولين في الإمارات والسعودية':'ERP FOR CONTRACTORS IN THE UAE AND SAUDI ARABIA'}</p><h1 id="hero-title">{ar?'من جدول الكميات إلى الحساب الختامي.':'From BOQ to final account.'}{' '}<span>{ar?'بالعربية والإنجليزية.':'In English and Arabic.'}</span></h1><p className="new-hero-intro">{ar?'يجمع JAKH ERP التقدير والموقع والآليات والمستخلصات والمالية في نظام واحد، مع بوابات للاستشاري والموردين ومقاولي الباطن والعملاء.':'JAKH ERP brings estimating, site, plant, certificates and finance into one system, with portals for your consultant, suppliers, subcontractors and clients.'}</p><div className="hero-actions"><ButtonLink href={demo}>{t.demo}</ButtonLink><TextLink href={path(locale,'tour')}>{ar?'ابدأ جولة المنتج':'Take the product tour'}</TextLink></div></div>
      <figure className="new-hero-figure"><div className="preview-caption"><span>{ar?'داخل JAKH':'INSIDE JAKH'}</span><span>{ar?'المشاريع · التكلفة · التوقعات':'Projects · Cost · Forecast'}</span></div><a href={path(locale,'tour')}><ScreenPicture name="portfolio" locale={locale} sizes={'(max-width: 900px) 100vw, 55vw'} alt={ar?'لوحة محفظة المشاريع الحالية في JAKH ببيانات توضيحية':'Current JAKH executive portfolio dashboard with fictional project records'} fetchPriority="high" decoding="async"/></a><figcaption>{ar?'معاينة المنتج · سجلات توضيحية':'Product preview · Illustrative records'}</figcaption></figure>
    </div></section>
    <FactTiles locale={locale}/>
    <WhyJakh locale={locale}/>
    <HomePillars locale={locale}/>
    <PeopleTeaser locale={locale} href={path(locale,'people')}/>
    <PricingTeaser locale={locale}/>
    <section className="home-closing" aria-labelledby="home-closing-title"><div className="container home-closing-inner"><div><p className="eyebrow">{ar?'لنتحدث عن شركتك':'LET’S TALK ABOUT YOUR COMPANY'}</p><h2 id="home-closing-title">{ar?'شاهد JAKH على طريقة عمل شركتك.':'See JAKH the way your company works.'}</h2><p>{ar?'أخبرنا بما يهمك، وسنرد خلال يوم واحد.':'Tell us what matters to your team. We reply within one day.'}</p></div><div className="home-closing-actions"><ButtonLink href={demo} light>{t.demo}</ButtonLink><a className="home-closing-link" href={path(locale,'contact')}>{ar?'لديك استفسار مختلف؟':'Have a different question?'}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></div></section>
  </>;
}

// Four outcome pillars (R15). Each opens its capability page; the rest of the product stays one click
// away in the "also included" line, so no page loses its homepage link.
const PILLARS = [
  [ClipboardTextIcon,'workflow.tendering-estimating',['Win the right work','اربح المشاريع المناسبة'],['Price BOQs with resource build-ups and estimate versions, then hand the award over to the project budget.','سعّر جداول الكميات بتحليل الموارد ونسخ التقدير، ثم سلّم الترسية إلى ميزانية المشروع.']],
  [ChartBarIcon,'workflow.cost-control-finance-reporting',['Know your final cost early','اعرف تكلفتك النهائية مبكراً'],['Budget, commitments, actuals and forecast on one record, with CVR, earned value and the documents behind each total.','الميزانية والالتزامات والتكاليف الفعلية والتوقعات على سجل واحد، مع مطابقة التكلفة والقيمة والقيمة المكتسبة والمستندات وراء كل إجمالي.']],
  [TruckIcon,'workflow.procurement-site-operations',['Run site, stores and plant','أدر الموقع والمخازن والآليات'],['Requisitions, deliveries released by quality, materials traced to the BOQ, and plant booked to the job.','طلبات الشراء والتوريدات المُفرج عنها من الجودة، والمواد المرتبطة بجدول الكميات، والآليات المحجوزة للمشروع.']],
  [CheckCircleIcon,'workflow.commercial-certificates-variations',['Get certified and paid','احصل على الاعتماد والدفع'],['Measurement, certificates, variations and retention, with the consultant answering in their own portal.','القياس والمستخلصات وأوامر التغيير والمحتجزات، مع رد الاستشاري عبر بوابته الخاصة.']],
];
const ALSO = [['platform',['Multi-company','تعدد الشركات'],'#companies'],['plant-equipment',['Plant & fleet','الآليات والأسطول']],['quality-documents',['Document Management & Control','إدارة المستندات وضبطها'],'#document-management'],['portals',['Portals','البوابات']],['data-migration',['Move from Excel','الانتقال من Excel']],['solutions',['All workflows','جميع مسارات العمل']]];

function HomePillars({locale}) {
  const i=locale==='ar'?1:0;
  return <section className="container home-pillars" aria-labelledby="pillars-title"><div className="section-heading"><div><p className="eyebrow">{word(locale,'ONE CONNECTED ERP','نظام ERP واحد مترابط')}</p><h2 id="pillars-title">{word(locale,'Every stage connected to the next.','كل مرحلة متصلة بما يليها.')}</h2></div></div>
    <ul className="pillar-grid">{PILLARS.map(([Icon,key,title,body])=><li key={key}><a href={path(locale,key)}><Icon size={30} aria-hidden="true"/><h3>{title[i]}</h3><p>{body[i]}</p><span className="pillar-more">{word(locale,'Explore','استكشف')}<ArrowRightIcon className="direction-arrow" size={17} aria-hidden="true"/></span></a></li>)}</ul>
    <p className="pillar-also"><span>{word(locale,'Also included:','مشمول أيضاً:')}</span>{ALSO.map(([key,label,hash=''])=><a key={key} href={path(locale,key)+hash}>{label[i]}</a>)}</p>
  </section>;
}

// Documentation section (moved from the homepage to the Platform page in R15).
export function KnowledgeSection({locale}) {
  const ar=locale==='ar';
  return <section className="new-knowledge" id="documentation"><div className="container new-knowledge-inner"><div><p className="eyebrow">{ar?'المعرفة حيث يجري العمل':'KNOWLEDGE WHERE THE WORK HAPPENS'}</p><h2>{ar?'فهم النظام جزء من استخدامه.':'Knowing how is part of the product.'}</h2><p>{ar?'وثائق ثنائية اللغة تشرح مسارات العمل والحسابات والصلاحيات واستكشاف المشكلات، مع مرجع للشاشات والتبويبات والحقول المتاحة لوظيفتك.':'Bilingual documentation explains workflows, calculations, permissions and troubleshooting, with a reference to the screens, tabs and fields available to your role.'}</p></div><ScreenPicture name="documentation" locale={locale} sizes={'(max-width: 900px) 100vw, 60vw'} loading="lazy" decoding="async" alt={ar?'مكتبة وثائق JAKH ومقالات مسارات العمل':'JAKH documentation library and workflow articles'}/></div></section>;
}
const screens = [
  { key:'portfolio', file:'portfolio', title:['Project visibility','رؤية المشاريع'], body:['Compare budgets, actual cost and forecast across the portfolio. Open the records behind a figure when you need the detail.','قارن الميزانيات والتكاليف الفعلية والتوقعات عبر محفظة المشاريع، وافتح السجلات وراء الأرقام عند الحاجة للتفاصيل.'] },
  { key:'plant', file:'plant', title:['Plant & equipment','الآليات والمعدات'], body:['Bring utilisation, idle time, equipment movements and project allocations into the same conversation as cost.','اجمع الاستخدام والتوقف وحركات المعدات وتخصيصات المشاريع مع مناقشة التكلفة.'] },
  { key:'knowledge', file:'documentation', title:['Knowledge built in','المعرفة ضمن النظام'], body:['Find workflow explanations, permissions, calculations and references for the screens and tabs available to your role.','اعثر على شرح مسارات العمل والصلاحيات والحسابات ومرجع الشاشات والتبويبات المتاحة لوظيفتك.'] },
];

export function ProductPreview({locale}) {
  const [selected,setSelected]=useState(0), screen=screens[selected], i=locale==='ar'?1:0;
  function selectWithKeyboard(event) {
    const direction = locale==='ar' ? -1 : 1;
    let next;
    if(event.key==='ArrowRight') next=(selected+direction+screens.length)%screens.length;
    if(event.key==='ArrowLeft') next=(selected-direction+screens.length)%screens.length;
    if(event.key==='Home') next=0;
    if(event.key==='End') next=screens.length-1;
    if(next!==undefined) {event.preventDefault();setSelected(next);event.currentTarget.parentElement.children[next]?.focus();}
  }
  return <section className="product-preview container" aria-labelledby="preview-title">
    <div className="section-heading"><div><p className="eyebrow">{word(locale,'A CLOSER LOOK','نظرة أقرب')}</p><h2 id="preview-title">{word(locale,'See the screens behind the numbers.','شاهد الشاشات وراء الأرقام.')}</h2></div><p className="section-description">{word(locale,'Actual screens from the current JAKH product preview. Fictional records, real workflows.','شاشات فعلية من المعاينة الحالية لمنتج JAKH. بيانات توضيحية وإجراءات عمل حقيقية.')}</p></div>
    <div className="preview-tabs" role="tablist" aria-label={word(locale,'Explore JAKH screens','استكشف شاشات JAKH')}>
      {screens.map((s,n)=><button key={s.key} id={`preview-tab-${s.key}`} role="tab" aria-selected={selected===n} aria-controls={`preview-panel-${s.key}`} tabIndex={selected===n?0:-1} onKeyDown={selectWithKeyboard} onClick={()=>setSelected(n)}>{s.title[i]}</button>)}
    </div>
    <div className="preview-panel" id={`preview-panel-${screen.key}`} role="tabpanel" aria-labelledby={`preview-tab-${screen.key}`} tabIndex={0}>
      <figure><ScreenPicture key={`${screen.file}-${locale}`} name={screen.file} locale={locale} loading="lazy" decoding="async" alt={`${screen.title[i]} — ${word(locale,'JAKH product preview with fictional records','معاينة منتج JAKH بسجلات توضيحية')}`}/><figcaption><span>{screen.body[i]}</span><a href={fullScreen(screen.file, locale)} target="_blank" rel="noopener noreferrer">{word(locale,'View full size','عرض بالحجم الكامل')}<ArrowRightIcon size={16} aria-hidden="true"/></a></figcaption></figure>
    </div>
  </section>;
}

const capabilities = [
  [ClipboardTextIcon,'workflow.tendering-estimating','Tender to award','من المناقصة إلى الترسية','BOQ imports, resource build-ups, estimate versions and a linked handover into the project budget.','استيراد جداول الكميات وتحليل الموارد ونسخ التقدير وتسليم مترابط إلى ميزانية المشروع.'],
  [ChartBarIcon,'workflow.cost-control-finance-reporting','Project cost & forecast','تكلفة المشروع والتوقعات','Budgets, commitments, actuals, cost-to-complete, CVR, earned value, WIP and the records behind each total.','الميزانيات والالتزامات والتكاليف الفعلية والتكلفة المتبقية للإكمال ومطابقة التكلفة والقيمة والقيمة المكتسبة والأعمال تحت التنفيذ والسجلات وراء كل إجمالي.'],
  [TruckIcon,'workflow.procurement-site-operations','Procurement & site','المشتريات والموقع','Requisitions, receipts with quality release, issues, returns and lot or serial installation, traced to the BOQ.','طلبات الشراء والاستلام مع الإفراج من الجودة والصرف والمرتجعات والتركيب برقم الدفعة أو الرقم التسلسلي، مع ربطها بجدول الكميات.'],
  [WrenchIcon,'plant-equipment','Plant, equipment & fleet','الآليات والمعدات والأسطول','Bookings to the WBS, servicing by hour meter, repair parts, vehicles, hired-in plant and fixed-asset depreciation.','الحجز على هيكل تجزئة العمل والصيانة حسب عداد الساعات وقطع الإصلاح والمركبات والآليات المستأجرة واستهلاك الأصول الثابتة.'],
  [CheckCircleIcon,'workflow.commercial-certificates-variations','Certificates & variations','المستخلصات وأوامر التغيير','Measurement, certificates, variations, claims, retention, advance recovery and subcontract payments.','القياس والمستخلصات وأوامر التغيير والمطالبات والمحتجزات واسترداد الدفعات المقدمة ودفعات مقاولي الباطن.'],
  [SealCheckIcon,'quality-documents','Document Management, Quality & HSE','إدارة المستندات والجودة والسلامة','A built-in DMS for revisions, email capture, approvals and portal transmittals. Keep RFIs, submittals, inspections and safety records on the same project.','نظام مدمج لإدارة الإصدارات والتقاط البريد والاعتمادات وإرسال المستندات عبر البوابة. احتفظ بطلبات الاستيضاح والمستندات المقدَّمة والفحوصات وسجلات السلامة ضمن المشروع نفسه.'],
  [HandshakeIcon,'portals','Portals','البوابات','The consultant, suppliers, subcontractors and clients respond in their own portal, limited to what you grant.','يرد الاستشاري والموردون ومقاولو الباطن والعملاء عبر بوابات خاصة بهم، ضمن ما تمنحه لهم فقط.'],
  [FileXlsIcon,'data-migration','Move from Excel','الانتقال من Excel','Bilingual workbooks, row checks, review and all-or-nothing import, with permissions and history.','مصنفات ثنائية اللغة وفحص للصفوف ومراجعة واستيراد كامل أو لا شيء، مع الصلاحيات والسجل.'],
];

export function Ecosystem({locale}) {
  return <section className="ecosystem container" aria-labelledby="ecosystem-title"><div className="section-heading"><div><p className="eyebrow">{word(locale,'ONE CONNECTED ERP','نظام ERP واحد مترابط')}</p><h2 id="ecosystem-title">{word(locale,'Built around the work of contracting.','مصمم حول أعمال المقاولات.')}</h2></div><p className="section-description">{word(locale,'From the first estimate to the final account, give site and office teams a shared project context.','من أول تقدير إلى الحساب الختامي، امنح فرق الموقع والمكتب سياقاً موحداً للمشروع.')}</p></div><div className="ecosystem-grid">{capabilities.map(([Icon,key,en,ar,body,arBody])=><article key={en}><Icon size={28} weight="regular" aria-hidden="true"/><h3>{word(locale,en,ar)}</h3><p>{word(locale,body,arBody)}</p><a href={path(locale,key)} aria-label={word(locale,`Explore ${en}`,`استكشف ${ar}`)}>{word(locale,'Explore','استكشف')}<ArrowRightIcon className="direction-arrow" size={17} aria-hidden="true"/></a></article>)}</div></section>;
}

export function FormInvitation({locale,home=false}) {
  return <section className="form-invitation" aria-labelledby={home?'home-form-title':undefined}><div className="container invitation-inner"><div><p className="eyebrow">{word(locale,'LET’S TALK ABOUT YOUR WORK','لنتحدث عن أعمالك')}</p><h2 id={home?'home-form-title':undefined}>{word(locale,'Your next step is a simple form.','خطوتك التالية نموذج بسيط.')}</h2><p>{word(locale,'Tell us about your company and what you want to improve. We’ll help you explore the right workflow.','أخبرنا عن شركتك وما تريد تحسينه، لنساعدك على استكشاف مسار العمل المناسب.')}</p></div><a className="button" href={path(locale,'demo')+'#enquiry-form'}>{word(locale,'Fill in the form','عبّئ النموذج')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></section>;
}

// Checkable product facts (website R14, owner feedback 15 November 2026: make them stand out and
// use plain words; R15: compact strip, owner wording). Numbers: selectable designation presets; report
// catalogue entries opened live in the R30 audit; the four portal parties; Data Centre import; AI
// connections (MCP, read-only as the signed-in person) and AI review (checks-only, R38).
// Owner, 27 November 2026: four equal tiles, each led by a fact a buyer can check.
const FACTS = [
  ['roles', `${DESIGNATION_PRESET_COUNT}`, ['job roles ready to use, each with the right access', 'دوراً وظيفياً جاهزاً، لكلٍّ منها صلاحياته']],
  ['workflow.cost-control-finance-reporting', '80+', ['ready-made reports', 'تقريراً جاهزاً']],
  ['portals', '4', ['portals: consultant, suppliers, subcontractors and clients', 'بوابات: للاستشاري والموردين ومقاولي الباطن والعملاء']],
  ['platform', '2', ['languages on every screen, Arabic and English', 'لغتان على كل شاشة: العربية والإنجليزية']],
];

// Owner, 27 November 2026: "has a good pitch". Four honest reasons in one place; no customers or results claimed.
const WHY = [
  ['Built for contractors', 'مصمم للمقاولين', 'BOQs, certificates, variations, retention and the final account are the core of JAKH, not add-ons to a general ERP.', 'جداول الكميات والمستخلصات وأوامر التغيير والمحتجزات والحساب الختامي هي جوهر JAKH، لا إضافات على نظام ERP عام.'],
  ['Arabic and English, fully', 'بالعربية والإنجليزية بالكامل', 'Every screen, document and report in both languages, with proper right-to-left layout.', 'كل شاشة ومستند وتقرير باللغتين، مع تخطيط صحيح من اليمين إلى اليسار.'],
  ['Everyone on the same records', 'الجميع على السجلات نفسها', 'Your consultant, suppliers, subcontractors and clients work in their own portals, on the same records as your team.', 'يعمل الاستشاري والموردون ومقاولو الباطن والعملاء في بواباتهم، على السجلات نفسها التي يعمل عليها فريقك.'],
  ['AI within your permissions', 'ذكاء اصطناعي ضمن صلاحياتك', 'Ask your AI assistant about your projects. It sees only what each person is allowed to see, and every question is recorded.', 'اسأل مساعد الذكاء الاصطناعي عن مشاريعك. لا يرى إلا ما يحق لكل شخص رؤيته، ويُسجَّل كل سؤال.'],
  ['One price, every app', 'سعر واحد، كل التطبيقات', 'No modules to buy. Payroll, plant, quality, portals and the AI review are in every pack.', 'لا وحدات إضافية للشراء. الرواتب والآليات والجودة والبوابات ومراجعة الذكاء الاصطناعي مشمولة في كل باقة.'],
];

function WhyJakh({ locale }) {
  const ar = locale === 'ar';
  return <section className="why-jakh container" aria-labelledby="why-jakh-title">
    <p className="eyebrow">{ar ? 'لماذا JAKH' : 'WHY JAKH'}</p>
    <h2 id="why-jakh-title">{ar ? 'نظام ERP بُني حول طريقة عمل المقاولين.' : 'An ERP built around how contractors work.'}</h2>
    <div className="why-layout"><VideoPlayer name="meet-jakh" locale={locale}/><ul>{WHY.map(([en, arTitle, body, arBody]) => <li key={en}><CheckCircleIcon size={22} aria-hidden="true"/><div><h3>{ar ? arTitle : en}</h3><p>{ar ? arBody : body}</p></div></li>)}</ul></div>
  </section>;
}

function FactTiles({ locale }) {
  const ar = locale === 'ar';
  return <section className="fact-tiles container" aria-label={ar ? 'مشمول في كل اشتراك' : 'Included in every subscription'}>
    <p className="eyebrow">{ar ? 'مشمول في كل اشتراك' : 'INCLUDED IN EVERY SUBSCRIPTION'}</p>
    <ul>{FACTS.map(([target, figure, label, hash = '']) => <li key={target} className={hash === 'wide' ? 'fact-wide' : undefined}><a href={path(locale, target) + (hash === 'wide' ? '' : hash)}><strong dir={Array.isArray(figure) ? undefined : 'ltr'}>{Array.isArray(figure) ? figure[ar ? 1 : 0] : figure}</strong><span className="fact-label">{label[ar ? 1 : 0]}</span></a></li>)}</ul>
  </section>;
}
