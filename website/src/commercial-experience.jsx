import { ArrowRightIcon, CheckCircleIcon, XCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { FOUNDER } from './about-founder.js';
import { screenImage } from './screens.js';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;
// Arabic counted noun by the last two digits: 3-10 plural, 11-99 accusative singular, otherwise
// singular (10 مستخدمين, 25 مستخدماً, 100 مستخدم, 250 مستخدماً).
const arCounted = (n, plural, accusative, singular) => { const r = n % 100; return r >= 3 && r <= 10 ? plural : r >= 11 ? accusative : singular; };
export const arUsers = n => arCounted(n, 'مستخدمين', 'مستخدماً', 'مستخدم');

function OwnerInput({ locale, label }) {
  return <p className="owner-input" data-owner-input="true">{word(locale, `Owner to provide: ${label}`, `يزوّده المالك: ${label}`)}</p>;
}

function FounderNote({ locale }) {
  const text = field => FOUNDER[field]?.[locale];
  return <section className="container founder-note" aria-labelledby="founder-heading">
    <div className="founder-person">
      {FOUNDER.photo ? <img src={FOUNDER.photo.src} width={FOUNDER.photo.width} height={FOUNDER.photo.height} loading="lazy" alt={text('name') || ''}/> : <div className="founder-photo-placeholder" aria-hidden="true">JAKH</div>}
      {text('name') ? <p className="founder-name">{text('name')}</p> : <OwnerInput locale={locale} label={word(locale, 'name', 'الاسم')}/>}
      {text('role') ? <p className="founder-role">{text('role')}</p> : <OwnerInput locale={locale} label={word(locale, 'title', 'المسمى')}/>}
    </div>
    <div className="founder-story">
      <p className="eyebrow">{word(locale, 'FROM THE FOUNDER', 'من المؤسس')}</p>
      <h2 id="founder-heading">{word(locale, 'Why we built JAKH.', 'لماذا بنينا JAKH.')}</h2>
      {text('why') ? <p>{text('why')}</p> : <OwnerInput locale={locale} label={word(locale, 'why JAKH was built, in your own words', 'سبب بناء JAKH بكلماتك')}/>}
      {text('background') ? <p>{text('background')}</p> : <OwnerInput locale={locale} label={word(locale, 'your construction or ERP background', 'خبرتك في المقاولات أو أنظمة ERP')}/>}
    </div>
  </section>;
}

export function AboutContent({ locale }) {
  const today = locale === 'ar' ? [
    ['المنتج متاح الآن.', 'يمكنك استكشاف شاشات فعلية وجولة المنتج وتقارير نموذجية ببيانات شركة تجريبية خيالية.'],
    ['نختار أوائل فرق المقاولات.', 'تعمل الفرق الأولى مباشرة مع من يبنون JAKH، وتؤثر ملاحظاتها في الإصدارات القادمة.'],
    ['مصمم للمقاولين في الإمارات.', 'العربية والإنجليزية، مع شاشات من اليمين إلى اليسار، في أنحاء المنتج. نرحب بالفرق في بقية دول الخليج، وتُراجع متطلبات كل دولة لكل مشروع.']
  ] : [
    ['The product is live.', 'Explore actual screens, the product tour and sample reports built on a fictional demo company.'],
    ['We are choosing our first contracting teams.', 'Early teams work directly with the people who build JAKH, and their feedback shapes the next releases.'],
    ['Built for UAE contractors.', 'English and Arabic, with right-to-left screens, across the product. Teams elsewhere in the GCC are welcome; each country’s requirements are reviewed per project.']
  ];
  const promises = locale === 'ar' ? [
    [true, 'نعرض شاشات فعلية', 'كل لقطة على هذا الموقع من JAKH نفسه، ببيانات تجريبية موضّحة.'],
    [true, 'نفصل الخطوات المالية', 'اعتماد المستخلص والفوترة والترحيل والدفع خطوات منفصلة دائماً.'],
    [true, 'منتج واحد كامل', 'يستخدم كل فريق المنتج نفسه بجميع تطبيقاته، دون مستويات للميزات.'],
    [false, 'لا عملاء أو شهادات مختلقة', 'لن نعرض شعارات أو آراء أو شهادات امتثال لا نملكها.'],
    [false, 'لا وعود امتثال قبل التحقق', 'متطلبات كل دولة تُراجع وتُقبل أثناء التنفيذ، لا في صفحة تسويقية.'],
  ] : [
    [true, 'We show actual screens', 'Every screenshot on this site is JAKH itself, with clearly labelled demo data.'],
    [true, 'We keep finance steps separate', 'Certificate approval, invoicing, posting and payment are always distinct steps.'],
    [true, 'One complete product', 'Every team uses the same product with every app. There are no feature tiers.'],
    [false, 'No invented customers or badges', 'We will not show logos, testimonials or compliance certificates we do not have.'],
    [false, 'No compliance promises before checking', 'Each country’s requirements are reviewed and accepted during implementation, not on a marketing page.'],
  ];
  return <>
    <FounderNote locale={locale}/>
    <section className="container about-today"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'WHERE JAKH IS TODAY', 'أين يقف JAKH اليوم')}</p><h2>{word(locale, 'A new product you can inspect for yourself.', 'منتج جديد يمكنك تقييمه بنفسك.')}</h2></div></div>
      <div className="about-principles">{today.map(([title, body]) => <article key={title}><CheckCircleIcon size={27} aria-hidden="true"/><h3>{title}</h3><p>{body}</p></article>)}</div></section>
    <section className="container about-story"><div><p className="eyebrow">{word(locale, 'WHY JAKH', 'لماذا JAKH')}</p><h2>{word(locale, 'Keep the project story connected.', 'حافظ على ترابط معلومات المشروع.')}</h2><p>{word(locale, 'A priced BOQ, a project budget and a certificate each explain a different part of a contracting project. JAKH brings those records into a connected process so your team can review the source and understand the next decision.', 'يشرح جدول الكميات المسعّر وميزانية التنفيذ والمستخلص جوانب مختلفة من مشروع المقاولات. يربط JAKH هذه السجلات ضمن إجراءات مترابطة لتتمكن فرقك من مراجعة المصدر وفهم القرار التالي.')}</p><a className="text-link" href={url(locale, 'roles')}>{word(locale, 'See what each role does in JAKH', 'اطّلع على ما يقوم به كل دور في JAKH')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div><figure className="product-figure"><img {...screenImage('project-control', locale, '(max-width: 900px) 100vw, 50vw')} loading="lazy" decoding="async" alt={word(locale, 'Actual JAKH dashboard with fictional project data', 'لوحة JAKH الفعلية ببيانات مشروع تجريبية')}/><figcaption>{word(locale, 'Illustrative demonstration data', 'بيانات تجريبية توضيحية')}</figcaption></figure></section>
    <section className="container about-promises"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'HOW WE WORK', 'كيف نعمل')}</p><h2>{word(locale, 'What we will and will not do.', 'ما سنفعله وما لن نفعله.')}</h2></div></div>
      <ul>{promises.map(([yes, title, body]) => <li key={title} className={yes ? 'is-yes' : 'is-no'}>{yes ? <CheckCircleIcon size={24} aria-hidden="true"/> : <XCircleIcon size={24} aria-hidden="true"/>}<div><h3>{title}</h3><p>{body}</p></div></li>)}</ul></section>
  </>;
}
