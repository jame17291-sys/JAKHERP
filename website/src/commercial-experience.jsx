import { useState } from 'react';
import { ArrowRightIcon, CheckCircleIcon, XCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { SOFTWARE_PRICE_USD, monthlySoftwareEstimate } from '../scripts/commercial-offer.mjs';
import { FOUNDER } from './about-founder.js';
import { localizedScreen } from './screens.js';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;
const money = (locale, value) => new Intl.NumberFormat(locale === 'ar' ? 'ar-AE' : 'en-US', { maximumFractionDigits: 0 }).format(value);

export function SoftwarePrice({ locale }) {
  return <span>{word(locale, `$${SOFTWARE_PRICE_USD} USD per user per month`, `${money(locale, SOFTWARE_PRICE_USD)} دولارات أمريكية لكل مستخدم شهرياً`)}</span>;
}

export function SubscriptionSummary({ locale }) {
  return <section className="subscription-summary container" aria-label={word(locale, 'Software subscription and hosting', 'اشتراك البرنامج والاستضافة')}><div><p className="eyebrow">{word(locale, 'ALL APPS INCLUDED', 'جميع التطبيقات مشمولة')}</p><h2><SoftwarePrice locale={locale}/></h2><p>{word(locale, 'Google Cloud hosting is separate, sized to your project and paid directly to Google.', 'استضافة Google Cloud منفصلة، وتُحدّد بحسب متطلبات مشروعك وتُدفع تكلفتها مباشرة إلى Google.')}</p></div><a className="text-link" href={url(locale, 'pricing')}>{word(locale, 'See pricing and hosting', 'اطّلع على الأسعار والاستضافة')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></section>;
}

export function HeroOffer({ locale }) {
  return <p className="hero-offer"><a href={url(locale, 'pricing')}><strong><SoftwarePrice locale={locale}/></strong><span>{word(locale, 'All apps included · Hosting separate', 'جميع التطبيقات مشمولة · الاستضافة منفصلة')}</span></a></p>;
}

export function PricingContent({ locale }) {
  const [users, setUsers] = useState('10');
  const count = users.trim() === '' ? NaN : Number(users), total = monthlySoftwareEstimate(count);
  const faq = locale === 'ar' ? [
    ['ما سعر JAKH؟', 'قيمة اشتراك البرنامج ١٠ دولارات أمريكية لكل مستخدم شهرياً.'],
    ['ما التطبيقات المشمولة؟', 'يشمل الاشتراك جميع تطبيقات JAKH. لا تحتاج إلى اختيار باقة تطبيقات منفصلة.'],
    ['كيف تُحسب الاستضافة؟', 'تكون الاستضافة على Google Cloud. تُناقش المتطلبات والتكلفة بحسب المشروع، وتُدفع رسوم الاستضافة مباشرة إلى Google، وليس إلى JAKH.'],
    ['كيف أخطّط لتنفيذ النظام؟', 'راجع معنا إجراءات العمل وترحيل البيانات والإعداد والتدريب والتكاملات المطلوبة لتحديد نطاق التنفيذ.']
  ] : [
    ['How much does JAKH cost?', 'The software subscription is $10 USD per user per month.'],
    ['Which apps are included?', 'All JAKH apps are included in the subscription. You do not need to select a separate app bundle.'],
    ['How is hosting charged?', 'Hosting is on Google Cloud. Requirements and cost are discussed for your project, and hosting is paid directly to Google, not to JAKH.'],
    ['How do I plan implementation?', 'Review your workflows, migration, configuration, training and integration requirements with us to define the implementation scope.']
  ];
  return <><section className="container subscription-layout"><div className="subscription-plan"><p className="eyebrow">{word(locale, 'SOFTWARE SUBSCRIPTION', 'اشتراك البرنامج')}</p><p className="subscription-amount"><bdi>${SOFTWARE_PRICE_USD}</bdi><span>USD</span></p><p className="subscription-unit">{word(locale, 'per user per month', 'لكل مستخدم شهرياً')}</p><h2>{word(locale, 'Every app included.', 'كل التطبيقات مشمولة.')}</h2><p>{word(locale, 'Estimating, projects, procurement, stores, plant, certificates, finance, portals, documentation and the Data Centre are all included. There are no modules to buy, no feature tiers and no app bundles.', 'التقدير والمشاريع والمشتريات والمخازن والآليات والمستخلصات والمالية والبوابات والوثائق ومركز البيانات كلها مشمولة. لا وحدات إضافية للشراء ولا مستويات ميزات ولا باقات تطبيقات.')}</p><ul className="offer-examples" aria-label={word(locale, 'Examples', 'أمثلة')}>{[25, 60].map(n => <li key={n}><span>{word(locale, `${n} office and site users`, `${money(locale, n)} مستخدماً في المكتب والموقع`)}</span><strong><bdi>${money(locale, monthlySoftwareEstimate(n))}</bdi> {word(locale, 'USD per month', 'دولار أمريكي شهرياً')}</strong></li>)}</ul><a className="text-link" href={url(locale, 'platform')}>{word(locale, 'Explore the included apps', 'استكشف التطبيقات المشمولة')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div><div className="subscription-calculator"><h2>{word(locale, 'Estimate your software subscription.', 'قدّر قيمة اشتراك البرنامج.')}</h2><label htmlFor="pricing-users">{word(locale, 'Number of users', 'عدد المستخدمين')}<input id="pricing-users" name="users" type="number" min="1" step="1" inputMode="numeric" value={users} onChange={e => setUsers(e.target.value)} aria-invalid={total === null || undefined} aria-describedby={total === null ? "subscription-estimate-note pricing-users-error" : "subscription-estimate-note"}/></label><div className="subscription-total" role="status" aria-live="polite"><span>{word(locale, 'Monthly software subscription', 'اشتراك البرنامج الشهري')}</span><strong>{total === null ? '—' : <><bdi>${money(locale, total)}</bdi> <small>USD</small></>}</strong></div>{total === null && <p id="pricing-users-error" className="calculator-error" role="alert">{word(locale, 'Enter a positive whole number of users.', 'أدخل عدداً صحيحاً موجباً من المستخدمين.')}</p>}<p id="subscription-estimate-note">{word(locale, 'This calculates the software subscription only. Google Cloud hosting is separate and paid directly to Google.', 'هذا التقدير لاشتراك البرنامج فقط. استضافة Google Cloud منفصلة وتُدفع تكلفتها مباشرة إلى Google.')}</p><a className="button" href={url(locale, 'demo')}>{word(locale, 'Request a demo', 'اطلب عرضاً توضيحياً')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></section><section className="container hosting-explanation"><p className="eyebrow">{word(locale, 'HOSTING', 'الاستضافة')}</p><h2>{word(locale, 'Google Cloud, sized to your project.', 'Google Cloud بحسب متطلبات مشروعك.')}</h2><p>{word(locale, 'We discuss your project requirements and hosting cost with you. Hosting is paid directly to Google, separately from the JAKH software subscription.', 'نناقش معك متطلبات مشروعك وتكلفة الاستضافة. تُدفع رسوم الاستضافة مباشرة إلى Google، بصورة منفصلة عن اشتراك برنامج JAKH.')}</p><a className="text-link" href={url(locale, 'implementation')}>{word(locale, 'Review the implementation process', 'راجع إجراءات تنفيذ النظام')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></section><section className="container pricing-faq"><h2>{word(locale, 'Questions about the offer', 'أسئلة حول الاشتراك')}</h2>{faq.map(([question, answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</section></>;
}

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
    ['مصمم للمقاولين في الإمارات.', 'العربية والإنجليزية، مع شاشات من اليمين إلى اليسار، في أنحاء المنتج. نرحب بالفرق العربية في أنحاء الخليج، وتُحدد متطلبات السعودية لكل مشروع. لا يتولى JAKH معالجة الرواتب.']
  ] : [
    ['The product is live.', 'Explore actual screens, the product tour and sample reports built on a fictional demo company.'],
    ['We are choosing our first contracting teams.', 'Early teams work directly with the people who build JAKH, and their feedback shapes the next releases.'],
    ['Built for UAE contractors.', 'English and Arabic, with right-to-left screens, across the product. Arabic-first teams across the GCC are welcome; Saudi requirements are scoped per project. JAKH does not run payroll.']
  ];
  const promises = locale === 'ar' ? [
    [true, 'نعرض شاشات فعلية', 'كل لقطة على هذا الموقع من JAKH نفسه، ببيانات تجريبية موضّحة.'],
    [true, 'نفصل الخطوات المالية', 'اعتماد المستخلص والفوترة والترحيل والدفع خطوات منفصلة دائماً.'],
    [true, 'سعر واضح', 'جميع التطبيقات بسعر واحد لكل مستخدم، والاستضافة تُدفع مباشرة إلى Google.'],
    [false, 'لا عملاء أو شهادات مختلقة', 'لن نعرض شعارات أو آراء أو شهادات امتثال لا نملكها.'],
    [false, 'لا وعود امتثال قبل التحقق', 'متطلبات كل دولة تُراجع وتُقبل أثناء التنفيذ، لا في صفحة تسويقية.'],
  ] : [
    [true, 'We show actual screens', 'Every screenshot on this site is JAKH itself, with clearly labelled demo data.'],
    [true, 'We keep finance steps separate', 'Certificate approval, invoicing, posting and payment are always distinct steps.'],
    [true, 'We keep pricing plain', 'All apps at one per-user price; hosting is paid directly to Google.'],
    [false, 'No invented customers or badges', 'We will not show logos, testimonials or compliance certificates we do not have.'],
    [false, 'No compliance promises before checking', 'Each country’s requirements are reviewed and accepted during implementation, not on a marketing page.'],
  ];
  return <>
    <FounderNote locale={locale}/>
    <section className="container about-today"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'WHERE JAKH IS TODAY', 'أين يقف JAKH اليوم')}</p><h2>{word(locale, 'A new product you can inspect for yourself.', 'منتج جديد يمكنك تقييمه بنفسك.')}</h2></div></div>
      <div className="about-principles">{today.map(([title, body]) => <article key={title}><CheckCircleIcon size={27} aria-hidden="true"/><h2>{title}</h2><p>{body}</p></article>)}</div></section>
    <section className="container about-story"><div><p className="eyebrow">{word(locale, 'WHY JAKH', 'لماذا JAKH')}</p><h2>{word(locale, 'Keep the project story connected.', 'حافظ على ترابط معلومات المشروع.')}</h2><p>{word(locale, 'A priced BOQ, a delivery budget and a certificate each explain a different part of a contracting project. JAKH brings those records into a connected process so your team can review the source and understand the next decision.', 'يشرح جدول الكميات المسعّر وميزانية التنفيذ والمستخلص جوانب مختلفة من مشروع المقاولات. يربط JAKH هذه السجلات ضمن إجراءات مترابطة لتتمكن فرقك من مراجعة المصدر وفهم القرار التالي.')}</p><a className="text-link" href={url(locale, 'roles')}>{word(locale, 'See what each role does in JAKH', 'اطّلع على ما يقوم به كل دور في JAKH')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div><figure className="product-figure"><img src={`/assets/${localizedScreen('product-project-control-20261115.webp', locale).file}`} width="800" height="598" loading="lazy" alt={word(locale, 'Actual JAKH dashboard with fictional project data', 'لوحة JAKH الفعلية ببيانات مشروع تجريبية')}/><figcaption>{word(locale, 'Illustrative demonstration data', 'بيانات تجريبية توضيحية')}</figcaption></figure></section>
    <section className="container about-promises"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'HOW WE WORK', 'كيف نعمل')}</p><h2>{word(locale, 'What we will and will not do.', 'ما سنفعله وما لن نفعله.')}</h2></div></div>
      <ul>{promises.map(([yes, title, body]) => <li key={title} className={yes ? 'is-yes' : 'is-no'}>{yes ? <CheckCircleIcon size={24} aria-hidden="true"/> : <XCircleIcon size={24} aria-hidden="true"/>}<div><h3>{title}</h3><p>{body}</p></div></li>)}</ul></section>
  </>;
}
