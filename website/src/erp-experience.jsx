import { ArrowRightIcon, ChartBarIcon, CheckCircleIcon, ClipboardTextIcon, TruckIcon } from '@phosphor-icons/react';
import { DESIGNATION_PRESET_COUNT } from './release-status.js';
import { pageById } from '../scripts/site-routes.mjs';
import { PricingTeaser } from './commercial-experience.jsx';
import { PeopleTeaser } from './capability-pages.jsx';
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
      <div className="new-hero-copy"><p className="eyebrow">{ar?'نظام ERP للمقاولين في الإمارات والسعودية':'ERP FOR CONTRACTORS IN THE UAE AND SAUDI ARABIA'}</p><h1 id="hero-title">{ar?'من جدول الكميات إلى الحساب الختامي.':'From BOQ to final account.'}{' '}<span>{ar?'بالعربية والإنجليزية.':'In English and Arabic.'}</span></h1><p className="new-hero-intro">{ar?'اكتشف أوامر التغيير غير المفوترة وتجاوزات التكلفة وما زال أمامك وقت للتصرف. يجمع JAKH ERP التقدير والموقع والآليات والمستخلصات والمالية في نظام واحد، ويمنح الاستشاري والموردين ومقاولي الباطن والعملاء بوابات خاصة بهم.':'Catch unbilled variations and cost overruns while you can still do something about them. JAKH ERP keeps estimating, site, plant, certificates and finance in one system, and gives your consultant, suppliers, subcontractors and clients their own portals.'}</p><div className="hero-actions"><ButtonLink href={demo}>{t.demo}</ButtonLink><TextLink href={path(locale,'tour')}>{ar?'ابدأ جولة المنتج':'Take the product tour'}</TextLink></div></div>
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
  [ClipboardTextIcon,'workflow.tendering-estimating',['Win the right work','اربح المشاريع المناسبة'],['See what every BOQ rate is made of before you submit, so a thin margin is a choice and not a surprise.','اعرف ممّ يتكوّن كل سعر في جدول الكميات قبل تقديم العطاء، ليكون الهامش الضيق قراراً لا مفاجأة.']],
  [ChartBarIcon,'workflow.cost-control-finance-reporting',['Know your final cost early','اعرف تكلفتك النهائية مبكراً'],['See what you have spent, what you have ordered and what is still to come, while there is time to act on an overrun.','اعرف ما صرفته وما طلبته وما هو قادم، وما زال أمامك وقت لمعالجة أي تجاوز.']],
  [TruckIcon,'workflow.procurement-site-operations',['Run site, stores and plant','أدر الموقع والمخازن والآليات'],['Know what was ordered, what arrived, what was used, what is left in the store and which job each machine is on.','اعرف ما طُلب وما وصل وما استُخدم وما تبقى في المخزن، وفي أي مشروع تعمل كل آلية.']],
  [CheckCircleIcon,'workflow.commercial-certificates-variations',['Get certified and paid','احصل على الاعتماد والدفع'],['Follow measured work, variations and retention until the money arrives, and see approved work nobody has invoiced yet.','تابع الأعمال المقاسة وأوامر التغيير والمحتجزات حتى تصل الدفعة، واكتشف الأعمال المعتمدة التي لم تصدر لها فاتورة.']],
];
const ALSO = [['platform',['Multi-company','تعدد الشركات'],'#companies'],['plant-equipment',['Plant & fleet','الآليات والأسطول']],['quality-documents',['Document Management & Control','إدارة المستندات وضبطها'],'#document-management'],['portals',['Portals','البوابات']],['data-migration',['Move from Excel','الانتقال من Excel']],['platform',['All workflows','جميع مسارات العمل'],'#workflows']];

function HomePillars({locale}) {
  const i=locale==='ar'?1:0;
  return <section className="container home-pillars" aria-labelledby="pillars-title"><div className="section-heading"><div><p className="eyebrow">{word(locale,'WHERE IT HELPS','أين يساعدك')}</p><h2 id="pillars-title">{word(locale,'Four places a contractor can lose money.','أربعة مواضع قد يخسر فيها المقاول المال.')}</h2></div></div>
    <ul className="pillar-grid">{PILLARS.map(([Icon,key,title,body])=><li key={key}><a href={path(locale,key)}><Icon size={30} aria-hidden="true"/><h3>{title[i]}</h3><p>{body[i]}</p><span className="pillar-more">{word(locale,'Explore','استكشف')}<ArrowRightIcon className="direction-arrow" size={17} aria-hidden="true"/></span></a></li>)}</ul>
    <p className="pillar-also"><span>{word(locale,'Also included:','مشمول أيضاً:')}</span>{ALSO.map(([key,label,hash=''])=><a key={key+hash} href={path(locale,key)+hash}>{label[i]}</a>)}</p>
  </section>;
}

// Documentation section (moved from the homepage to the Platform page in R15).
export function KnowledgeSection({locale}) {
  const ar=locale==='ar';
  return <section className="new-knowledge" id="documentation"><div className="container new-knowledge-inner"><div><p className="eyebrow">{ar?'المعرفة حيث يجري العمل':'KNOWLEDGE WHERE THE WORK HAPPENS'}</p><h2>{ar?'فهم النظام جزء من استخدامه.':'Knowing how is part of the product.'}</h2><p>{ar?'تشرح المساعدة داخل JAKH كل مهمة وحساب وصلاحية بالعربية والإنجليزية، للشاشات التي يفتحها دورك.':'Help inside JAKH explains each task, calculation and permission in English and Arabic, for the screens your role can open.'}</p></div><ScreenPicture name="documentation" locale={locale} sizes={'(max-width: 900px) 100vw, 60vw'} loading="lazy" decoding="async" alt={ar?'مكتبة وثائق JAKH ومقالات مسارات العمل':'JAKH documentation library and workflow articles'}/></div></section>;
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
  ['No retyping from emails', 'لا إعادة كتابة من البريد', 'Your consultant, suppliers, subcontractors and clients answer in their own portals, and their answers land on the project your team is working on.', 'يرد الاستشاري والموردون ومقاولو الباطن والعملاء في بواباتهم، وتصل ردودهم إلى المشروع الذي يعمل عليه فريقك.'],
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
