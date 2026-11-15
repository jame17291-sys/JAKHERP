import { useState } from 'react';
import { ArrowRightIcon, ChartBarIcon, CheckCircleIcon, ClipboardTextIcon, FileXlsIcon, HandshakeIcon, SealCheckIcon, TruckIcon, WrenchIcon } from '@phosphor-icons/react';
import { DESIGNATION_PRESET_COUNT } from './release-status.js';
import { pageById } from '../scripts/site-routes.mjs';
import { EnquiryExperience } from './buyer-experience.jsx';
import { HeroOffer } from './commercial-experience.jsx';
import { AiSection } from './capability-pages.jsx';

const path = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;

export function RebuiltHome({page,t,components}) {
  const locale=page.locale, ar=locale==='ar';
  const {ButtonLink,TextLink,WorkflowLinks,ResourceCards}=components;
  return <>
    <section className="new-hero" aria-labelledby="hero-title"><div className="container new-hero-layout">
      <div className="new-hero-copy"><p className="eyebrow">{ar?'نظام ERP للمقاولين في الإمارات':'ERP FOR UAE CONTRACTORS'}</p><h1 id="hero-title">{ar?'من جدول الكميات إلى الحساب الختامي.':'From BOQ to final account.'}<span>{ar?'بالعربية والإنجليزية.':'In English and Arabic.'}</span></h1><p className="new-hero-intro">{ar?'نظام ERP واحد للمقاولات يجمع التقدير والموقع والآليات والمستخلصات والمالية، مع بوابات للاستشاري والموردين والعملاء. جميع التطبيقات مشمولة بسعر واحد لكل مستخدم.':'One contracting ERP for estimating, site, plant, certificates and finance, with portals for the consultant, suppliers and clients. Every app is included for one price per user.'}</p><div className="hero-actions"><ButtonLink href="#enquiry-form">{ar?'عبّئ النموذج':'Fill in the form'}</ButtonLink><TextLink href={path(locale,'tour')}>{ar?'استكشف المنتج':'Explore the product'}</TextLink></div><HeroOffer locale={locale}/></div>
      <figure className="new-hero-figure"><div className="preview-caption"><span>{ar?'داخل JAKH':'INSIDE JAKH'}</span><span>{ar?'المشاريع · التكلفة · التوقعات':'Projects · Cost · Forecast'}</span></div><a href={path(locale,'tour')}><img src={ar?'/assets/product-portfolio-ar-20261104.webp':'/assets/product-portfolio-20261104.webp'} width="1280" height="720" alt={ar?'لوحة محفظة المشاريع الحالية في JAKH ببيانات توضيحية':'Current JAKH executive portfolio dashboard with fictional project records'} fetchPriority="high" decoding="async"/></a><figcaption>{ar?'معاينة المنتج · سجلات توضيحية':'Product preview · Illustrative records'}</figcaption></figure>
    </div></section>
    <FactTiles locale={locale}/>
    <section className="container new-workflows"><div className="section-heading"><div><p className="eyebrow">{ar?'دورة المقاولات كاملة':'THE CONTRACTING LIFECYCLE'}</p><h2>{ar?'كل مرحلة متصلة بما يليها.':'Every stage connected to the next.'}</h2></div><TextLink href={path(locale,'solutions')}>{ar?'جميع إجراءات العمل':'All workflows'}</TextLink></div><WorkflowLinks locale={locale} compact/></section>
    <ProductPreview locale={locale}/><Ecosystem locale={locale} compact/><AiSection locale={locale} home/>
    <section className="new-knowledge"><div className="container new-knowledge-inner"><div><p className="eyebrow">{ar?'المعرفة حيث يجري العمل':'KNOWLEDGE WHERE THE WORK HAPPENS'}</p><h2>{ar?'فهم النظام جزء من استخدامه.':'Knowing how is part of the product.'}</h2><p>{ar?'وثائق ثنائية اللغة تشرح إجراءات العمل والحسابات والصلاحيات واستكشاف المشكلات، مع مرجع للشاشات والتبويبات والحقول المتاحة لوظيفتك.':'Bilingual documentation explains workflows, calculations, permissions and troubleshooting, with a reference to the screens, tabs and fields available to your role.'}</p><TextLink href={path(locale,'platform')}>{ar?'تعرّف على المنصة':'Get to know the platform'}</TextLink></div><img src="/assets/product-documentation-20261104.webp" width="1280" height="720" loading="lazy" decoding="async" alt={ar?'مكتبة وثائق JAKH ومقالات إجراءات العمل':'JAKH documentation library and workflow articles'}/></div></section>
    <section className="container home-resources"><div className="section-heading"><div><p className="eyebrow">{t.resources}</p><h2>{ar?'معرفة عملية، قبل أن تبدأ.':'Practical knowledge. Before you start.'}</h2></div><TextLink href={path(locale,'resources')}>{t.allResources}</TextLink></div><ResourceCards locale={locale} slugs={['tender-to-project-handover','construction-budget-commitment-actual-forecast']}/></section>
    <section className="home-enquiry" aria-labelledby="home-enquiry-title"><div className="container section-heading"><div><p className="eyebrow">{ar?'لنتحدث عن شركتك':'LET’S TALK ABOUT YOUR COMPANY'}</p><h2 id="home-enquiry-title">{ar?'ابدأ بتعبئة النموذج.':'Start with a simple form.'}</h2><p>{ar?'أخبرنا بما يهمك، وسنرد خلال يوم واحد.':'Tell us what matters to your team. We reply within one day.'}</p></div><a className="text-link" href={path(locale,'contact')}>{ar?'لديك استفسار مختلف؟':'Have a different question?'}<ArrowRightIcon size={18} aria-hidden="true"/></a></div><EnquiryExperience page={pageById(`${locale}.demo`)}/></section>
  </>;
}
const screens = [
  { key:'portfolio', file:'product-portfolio-20261104.webp', arFile:'product-portfolio-ar-20261104.webp', title:['Project visibility','رؤية المشاريع'], body:['Compare budgets, actual cost and forecast across the portfolio. Open the records behind a figure when you need the detail.','قارن الميزانيات والتكاليف الفعلية والتوقعات عبر محفظة المشاريع، وافتح السجلات وراء الأرقام عند الحاجة للتفاصيل.'] },
  { key:'plant', file:'product-plant-20261104.webp', title:['Plant & equipment','الآليات والمعدات'], body:['Bring utilisation, idle time, equipment movements and project allocations into the same conversation as cost.','اجمع الاستخدام والتوقف وحركات المعدات وتخصيصات المشاريع مع مناقشة التكلفة.'] },
  { key:'knowledge', file:'product-documentation-20261104.webp', title:['Knowledge built in','المعرفة ضمن النظام'], body:['Find workflow explanations, permissions, calculations and references for the screens and tabs available to your role.','اعثر على شرح إجراءات العمل والصلاحيات والحسابات ومرجع الشاشات والتبويبات المتاحة لوظيفتك.'] },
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
    <div className="section-heading"><div><p className="eyebrow">{word(locale,'A CLOSER LOOK','نظرة أقرب')}</p><h2 id="preview-title">{word(locale,'A clearer way to work.','طريقة أوضح للعمل.')}</h2></div><p className="section-description">{word(locale,'Actual screens from the current JAKH product preview. Fictional records, real workflows.','شاشات فعلية من المعاينة الحالية لمنتج JAKH. بيانات توضيحية وإجراءات عمل حقيقية.')}</p></div>
    <div className="preview-tabs" role="tablist" aria-label={word(locale,'Explore JAKH screens','استكشف شاشات JAKH')}>
      {screens.map((s,n)=><button key={s.key} id={`preview-tab-${s.key}`} role="tab" aria-selected={selected===n} aria-controls={`preview-panel-${s.key}`} tabIndex={selected===n?0:-1} onKeyDown={selectWithKeyboard} onClick={()=>setSelected(n)}>{s.title[i]}</button>)}
    </div>
    <div className="preview-panel" id={`preview-panel-${screen.key}`} role="tabpanel" aria-labelledby={`preview-tab-${screen.key}`} tabIndex={0}>
      <figure><img src={`/assets/${locale==='ar'&&screen.arFile?screen.arFile:screen.file}`} width="1280" height="720" loading="lazy" decoding="async" alt={`${screen.title[i]} — ${word(locale,'JAKH product preview with fictional records','معاينة منتج JAKH بسجلات توضيحية')}`}/><figcaption><span>{screen.body[i]}</span><a href={`/assets/${locale==='ar'&&screen.arFile?screen.arFile:screen.file}`} target="_blank" rel="noopener noreferrer">{word(locale,'View full size','عرض بالحجم الكامل')}<ArrowRightIcon size={16} aria-hidden="true"/></a></figcaption></figure>
    </div>
  </section>;
}

const capabilities = [
  [ClipboardTextIcon,'workflow.tendering-estimating','Tender to award','من المناقصة إلى الترسية','BOQ imports, resource build-ups, estimate versions and a linked handover into the project budget.','استيراد جداول الكميات وتحليل الموارد ونسخ التقدير وتسليم مترابط إلى ميزانية المشروع.'],
  [ChartBarIcon,'workflow.cost-control-finance-reporting','Project cost & forecast','تكلفة المشروع والتوقعات','Budgets, commitments, actuals, cost-to-complete, CVR, earned value, WIP and the records behind each total.','الميزانيات والالتزامات والفعليات وتكلفة الإكمال ومطابقة التكلفة والقيمة والقيمة المكتسبة والأعمال تحت التنفيذ والسجلات وراء كل إجمالي.'],
  [TruckIcon,'workflow.procurement-site-operations','Purchasing, stores & materials','الشراء والمخازن والمواد','Requisitions, receipts with quality release, issues, returns and lot or serial installation, traced to the BOQ.','طلبات الشراء والاستلام مع الإفراج من الجودة والصرف والمرتجعات والتركيب برقم الدفعة أو الرقم التسلسلي، مع ربطها بجدول الكميات.'],
  [WrenchIcon,'plant-equipment','Plant, equipment & fleet','الآليات والمعدات والأسطول','Bookings to the WBS, servicing by hour meter, repair parts, vehicles, hired-in plant and fixed-asset depreciation.','الحجز على هيكل تجزئة العمل والصيانة حسب عداد الساعات وقطع الإصلاح والمركبات والآليات المستأجرة واستهلاك الأصول الثابتة.'],
  [CheckCircleIcon,'workflow.commercial-certificates-variations','Commercial & cash','الشؤون التجارية والنقدية','Measurement, certificates, variations, claims, retention, advance recovery and subcontract payments.','القياس والمستخلصات والتغييرات والمطالبات والمحتجزات واسترداد الدفعات المقدمة ودفعات مقاولي الباطن.'],
  [SealCheckIcon,'quality-documents','Quality, HSE & documents','الجودة والسلامة والمستندات','Drawings, RFIs, submittals, inspections, NCRs, permits, site diaries and snags on the project record.','المخططات وطلبات الاستيضاح والمستندات المقدَّمة والفحوصات وتقارير عدم المطابقة والتصاريح ويوميات الموقع والملاحظات على سجل المشروع.'],
  [HandshakeIcon,'portals','Portals','البوابات','The consultant, suppliers, subcontractors and clients respond in their own portal, limited to what you grant.','يرد الاستشاري والموردون ومقاولو الباطن والعملاء عبر بوابات خاصة بهم، ضمن ما تمنحه لهم فقط.'],
  [FileXlsIcon,'data-migration','Move from Excel','الانتقال من Excel','Bilingual workbooks, row checks, review and all-or-nothing import, with permissions and history.','مصنفات ثنائية اللغة وفحص للصفوف ومراجعة واستيراد كامل أو لا شيء، مع الصلاحيات والسجل.'],
];

export function Ecosystem({locale,compact=false}) {
  return <section className={`ecosystem container${compact?' ecosystem-compact':''}`} aria-labelledby="ecosystem-title"><div className="section-heading"><div><p className="eyebrow">{word(locale,'ONE CONNECTED ERP','نظام ERP واحد مترابط')}</p><h2 id="ecosystem-title">{word(locale,'Built around the work of contracting.','مصمم حول أعمال المقاولات.')}</h2></div><p className="section-description">{word(locale,'From the first estimate to the final account, give site and office teams a shared project context.','من أول تقدير إلى الحساب الختامي، امنح فرق الموقع والمكتب سياقاً موحداً للمشروع.')}</p></div><div className="ecosystem-grid">{capabilities.map(([Icon,key,en,ar,body,arBody])=><article key={en}><Icon size={28} weight="regular" aria-hidden="true"/><h3>{word(locale,en,ar)}</h3><p>{word(locale,body,arBody)}</p><a href={path(locale,key)} aria-label={word(locale,`Explore ${en}`,`استكشف ${ar}`)}>{word(locale,'Explore','استكشف')}<ArrowRightIcon className="direction-arrow" size={17} aria-hidden="true"/></a></article>)}</div></section>;
}

export function FormInvitation({locale,home=false}) {
  return <section className="form-invitation" aria-labelledby={home?'home-form-title':undefined}><div className="container invitation-inner"><div><p className="eyebrow">{word(locale,'LET’S TALK ABOUT YOUR WORK','لنتحدث عن أعمالك')}</p><h2 id={home?'home-form-title':undefined}>{word(locale,'Your next step is a simple form.','خطوتك التالية نموذج بسيط.')}</h2><p>{word(locale,'Tell us about your company and what you want to improve. We’ll help you explore the right workflow.','أخبرنا عن شركتك وما تريد تحسينه، لنساعدك على استكشاف إجراء العمل المناسب.')}</p></div><a className="button" href={path(locale,'demo')+'#enquiry-form'}>{word(locale,'Fill in the form','عبّئ النموذج')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></section>;
}

// Checkable product facts (website R14, owner feedback 15 November 2026: make them stand out and
// use plain words). Numbers: selectable designation presets; report catalogue entries opened live
// in the R30 audit; the four portal parties; Data Centre; EN/AR; AI connections (MCP).
const FACTS = [
  ['roles', `${DESIGNATION_PRESET_COUNT}`, ['pre-made user access rights', 'مجموعة صلاحيات جاهزة للمستخدمين'], ['One for each job title, from estimator to CFO.', 'واحدة لكل مسمى وظيفي، من المقدّر إلى المدير المالي.']],
  ['workflow.cost-control-finance-reporting', '70+', ['ready-made reports', 'تقريراً جاهزاً'], ['Cost, forecast, earned value, cash and more.', 'التكلفة والتوقعات والقيمة المكتسبة والنقد وغيرها.']],
  ['portals', '4', ['outside portals', 'بوابات للأطراف الخارجية'], ['Consultant, suppliers, subcontractors and clients.', 'الاستشاري والموردون ومقاولو الباطن والعملاء.']],
  ['data-migration', 'Excel', ['import, checked row by row', 'استيراد مع فحص كل صف'], ['Preview, fix, review, then import.', 'عاين وصحّح وراجع ثم استورد.']],
  ['gcc', '2', ['languages, Arabic and English', 'لغتان: العربية والإنجليزية'], ['Right-to-left Arabic screens; each user picks.', 'شاشات عربية من اليمين إلى اليسار، ويختار كل مستخدم لغته.']],
  ['platform', 'AI', ['connections through MCP', 'اتصالات الذكاء الاصطناعي عبر MCP'], ['Read-only, within each user’s permissions.', 'للقراءة فقط، ضمن صلاحيات كل مستخدم.']],
];

function FactTiles({ locale }) {
  const ar = locale === 'ar';
  return <section className="fact-tiles container" aria-label={ar ? 'مشمول في كل اشتراك' : 'Included in every subscription'}>
    <p className="eyebrow">{ar ? 'مشمول في كل اشتراك' : 'INCLUDED IN EVERY SUBSCRIPTION'}</p>
    <ul>{FACTS.map(([target, figure, label, note]) => <li key={target}><a href={path(locale, target) + (figure === 'AI' ? '#ai' : '')}><strong dir="ltr">{figure}</strong><span className="fact-label">{label[ar ? 1 : 0]}</span><span className="fact-note">{note[ar ? 1 : 0]}</span></a></li>)}</ul>
  </section>;
}
