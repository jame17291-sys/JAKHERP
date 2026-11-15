import { useState } from 'react';
import { ArrowRightIcon, CheckCircleIcon, XCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { LOWEST_PACK_RATE_USD, PACK_MAX_USERS, SOFTWARE_PRICE_USD, USER_PACKS, packQuote } from '../scripts/commercial-offer.mjs';
import { FOUNDER } from './about-founder.js';
import { localizedScreen } from './screens.js';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;
// Arabic counted noun: 3-10 دولارات, 11-99 دولاراً, otherwise دولار.
const arDollars = n => n >= 3 && n <= 10 ? 'دولارات أمريكية' : n >= 11 && n <= 99 ? 'دولاراً أمريكياً' : 'دولار أمريكي';
const money = (locale, value) => new Intl.NumberFormat(locale === 'ar' ? 'ar-AE' : 'en-US', { maximumFractionDigits: 0 }).format(value);

export function SoftwarePrice({ locale }) {
  return <span>{word(locale, `$${SOFTWARE_PRICE_USD} USD per user per month`, `${money(locale, SOFTWARE_PRICE_USD)} ${arDollars(SOFTWARE_PRICE_USD)} لكل مستخدم شهرياً`)}</span>;
}

export function SubscriptionSummary({ locale }) {
  return <section className="subscription-summary container" aria-label={word(locale, 'Software subscription and hosting', 'اشتراك البرنامج والاستضافة')}><div><p className="eyebrow">{word(locale, 'ALL APPS INCLUDED', 'جميع التطبيقات مشمولة')}</p><h2><SoftwarePrice locale={locale}/></h2><p>{word(locale, `Down to $${LOWEST_PACK_RATE_USD} per user with user packs for bigger teams. Google Cloud hosting is separate and paid directly to Google.`, `حتى ${money(locale, LOWEST_PACK_RATE_USD)} دولارات للمستخدم مع باقات الفرق الأكبر. استضافة Google Cloud منفصلة وتُدفع مباشرة إلى Google.`)}</p></div><a className="text-link" href={url(locale, 'pricing')}>{word(locale, 'See pricing and hosting', 'اطّلع على الأسعار والاستضافة')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></section>;
}

export function HeroOffer({ locale }) {
  return <p className="hero-offer"><a href={url(locale, 'pricing')}><strong><SoftwarePrice locale={locale}/></strong><span>{word(locale, `Down to $${LOWEST_PACK_RATE_USD} per user with user packs · All apps included`, `حتى ${money(locale, LOWEST_PACK_RATE_USD)} دولارات للمستخدم مع الباقات · جميع التطبيقات مشمولة`)}</span></a></p>;
}

export function PricingContent({ locale }) {
  const ar = locale === 'ar', i = ar ? 1 : 0;
  const [users, setUsers] = useState('10');
  const count = users.trim() === '' ? NaN : Number(users), quote = packQuote(count);
  const dollars = value => `$${money(locale, value)}`;
  const faq = ar ? [
    ['ما سعر JAKH؟', `${money(locale, SOFTWARE_PRICE_USD)} ${arDollars(SOFTWARE_PRICE_USD)} لكل مستخدم شهرياً حتى 10 مستخدمين، ويقل سعر المستخدم مع الباقات الأكبر: 25 مستخدماً بـ 250 دولاراً، و50 بـ 450، و100 بـ 800، و250 بـ 1,500 دولار شهرياً.`],
    ['ما التطبيقات المشمولة؟', 'كل تطبيقات JAKH مشمولة في كل باقة. تختلف الباقات بعدد المستخدمين فقط، لا بالميزات.'],
    ['ماذا لو زاد عدد مستخدمينا عن الباقة؟', 'يُحتسب كل مستخدم إضافي بسعر المستخدم في باقتك، ونُصدر الفاتورة دائماً بالإجمالي الأقل بين الباقات.'],
    ['أكثر من 250 مستخدماً؟', 'تحدث معنا لنتفق على سعر يناسب حجم مجموعتك.'],
    ['كيف تُحسب الاستضافة؟', 'تكون الاستضافة على Google Cloud. تُناقش المتطلبات والتكلفة بحسب المشروع، وتُدفع رسوم الاستضافة مباشرة إلى Google، وليس إلى JAKH.'],
    ['كيف أخطّط لتنفيذ النظام؟', 'راجع معنا إجراءات العمل وترحيل البيانات والإعداد والتدريب والتكاملات المطلوبة لتحديد نطاق التنفيذ.'],
  ] : [
    ['How much does JAKH cost?', `$${SOFTWARE_PRICE_USD} USD per user per month for up to 10 users, and less per user in bigger packs: 25 users for $250, 50 for $450, 100 for $800 and 250 for $1,500 a month.`],
    ['Which apps are included?', 'Every JAKH app is included in every pack. Packs differ only by the number of users, never by features.'],
    ['What if we have more users than our pack?', 'Each extra user costs your pack’s per-user rate, and we always bill whichever pack total is cheaper.'],
    ['More than 250 users?', 'Talk to us and we will agree a price for your group.'],
    ['How is hosting charged?', 'Hosting is on Google Cloud. Requirements and cost are discussed for your project, and hosting is paid directly to Google, not to JAKH.'],
    ['How do I plan implementation?', 'Review your workflows, migration, configuration, training and integration requirements with us to define the implementation scope.'],
  ];
  return <>
    <section className="container user-packs" aria-labelledby="packs-title">
      <div className="section-heading"><div><p className="eyebrow">{word(locale, 'USER PACKS', 'باقات المستخدمين')}</p><h2 id="packs-title">{word(locale, 'The more users, the less each one costs.', 'كلما زاد المستخدمون، قلّت تكلفة كل مستخدم.')}</h2></div><p className="section-description">{word(locale, 'Every pack includes every app. Extra users cost the pack’s per-user rate, and we always bill the cheaper option.', 'كل باقة تشمل جميع التطبيقات. يُحتسب المستخدم الإضافي بسعر المستخدم في الباقة، ونُصدر الفاتورة دائماً بالخيار الأقل.')}</p></div>
      <ol className="pack-grid">{USER_PACKS.map(pack => <li key={pack.id} className={quote && !quote.contact && quote.pack.id === pack.id ? 'is-current' : undefined}>
        <p className="pack-name">{pack.name[i]}</p>
        <p className="pack-users">{word(locale, `Up to ${pack.users} users`, `حتى ${money(locale, pack.users)} مستخدم`)}</p>
        <p className="pack-price"><bdi>{pack.price === null ? dollars(pack.rate) : dollars(pack.price)}</bdi><span>{pack.price === null ? word(locale, 'per user / month', 'لكل مستخدم شهرياً') : word(locale, 'per month', 'شهرياً')}</span></p>
        <p className="pack-rate">{pack.price === null ? word(locale, 'Pay only for the users you have', 'ادفع فقط مقابل مستخدميك') : word(locale, `= ${dollars(pack.rate)} per user`, `= ${dollars(pack.rate)} لكل مستخدم`)}</p>
      </li>)}
        <li className="pack-contact"><p className="pack-name">{word(locale, 'Larger groups', 'المجموعات الأكبر')}</p><p className="pack-users">{word(locale, `More than ${PACK_MAX_USERS} users`, `أكثر من ${money(locale, PACK_MAX_USERS)} مستخدم`)}</p><p className="pack-price"><bdi>{word(locale, 'Talk to us', 'تحدث معنا')}</bdi></p><a className="text-link" href={url(locale, 'contact')}>{word(locale, 'Ask for a price', 'اطلب السعر')}<ArrowRightIcon className="direction-arrow" size={16} aria-hidden="true"/></a></li>
      </ol>
    </section>
    <section className="container subscription-layout"><div className="subscription-plan"><p className="eyebrow">{word(locale, 'EVERY APP INCLUDED', 'كل التطبيقات مشمولة')}</p><h2>{word(locale, 'No modules to buy. No feature tiers.', 'لا وحدات إضافية للشراء ولا مستويات ميزات.')}</h2><p>{word(locale, 'Estimating, projects, procurement, stores, plant, certificates, finance, portals, documentation and the Data Centre are in every pack. A 10-user team and a 250-user group use the same product.', 'التقدير والمشاريع والمشتريات والمخازن والآليات والمستخلصات والمالية والبوابات والوثائق ومركز البيانات موجودة في كل باقة. فريق من 10 مستخدمين ومجموعة من 250 مستخدماً يستخدمان المنتج نفسه.')}</p><a className="text-link" href={url(locale, 'platform')}>{word(locale, 'Explore the included apps', 'استكشف التطبيقات المشمولة')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div>
      <div className="subscription-calculator"><h2>{word(locale, 'Find your pack.', 'اعرف باقتك.')}</h2><label htmlFor="pricing-users">{word(locale, 'Number of users', 'عدد المستخدمين')}<input id="pricing-users" name="users" type="number" min="1" step="1" inputMode="numeric" value={users} onChange={e => setUsers(e.target.value)} aria-invalid={quote === null || undefined} aria-describedby={quote === null ? 'subscription-estimate-note pricing-users-error' : 'subscription-estimate-note'}/></label>
        <div className="subscription-total" role="status" aria-live="polite">{quote === null ? <><span>{word(locale, 'Monthly software subscription', 'اشتراك البرنامج الشهري')}</span><strong>—</strong></> : quote.contact ? <><span>{word(locale, `More than ${PACK_MAX_USERS} users`, `أكثر من ${money(locale, PACK_MAX_USERS)} مستخدم`)}</span><strong>{word(locale, 'Talk to us', 'تحدث معنا')}</strong></> : <><span>{word(locale, `${quote.pack.name[0]} pack · monthly software subscription`, `باقة ${quote.pack.name[1]} · اشتراك البرنامج الشهري`)}</span><strong><bdi>{dollars(quote.total)}</bdi> <small>USD</small></strong><span className="pack-per-user">{word(locale, `${dollars(quote.perUser)} per user`, `${dollars(quote.perUser)} لكل مستخدم`)}</span></>}</div>
        {quote === null && <p id="pricing-users-error" className="calculator-error" role="alert">{word(locale, 'Enter a positive whole number of users.', 'أدخل عدداً صحيحاً موجباً من المستخدمين.')}</p>}
        <p id="subscription-estimate-note">{word(locale, 'This calculates the software subscription only. Google Cloud hosting is separate and paid directly to Google.', 'هذا التقدير لاشتراك البرنامج فقط. استضافة Google Cloud منفصلة وتُدفع تكلفتها مباشرة إلى Google.')}</p>
        <a className="button" href={url(locale, 'demo')}>{word(locale, 'Request a demo', 'اطلب عرضاً توضيحياً')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></section>
    <section className="container hosting-explanation"><p className="eyebrow">{word(locale, 'HOSTING', 'الاستضافة')}</p><h2>{word(locale, 'Google Cloud, sized to your project.', 'Google Cloud بحسب متطلبات مشروعك.')}</h2><p>{word(locale, 'We discuss your project requirements and hosting cost with you. Hosting is paid directly to Google, separately from the JAKH software subscription.', 'نناقش معك متطلبات مشروعك وتكلفة الاستضافة. تُدفع رسوم الاستضافة مباشرة إلى Google، بصورة منفصلة عن اشتراك برنامج JAKH.')}</p><a className="text-link" href={url(locale, 'implementation')}>{word(locale, 'Review the implementation process', 'راجع إجراءات تنفيذ النظام')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></section>
    <section className="container pricing-faq"><h2>{word(locale, 'Questions about the offer', 'أسئلة حول الاشتراك')}</h2>{faq.map(([question, answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</section>
  </>;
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
    [true, 'سعر واضح', 'كل التطبيقات في كل باقة، والسعر بحسب عدد المستخدمين فقط، والاستضافة تُدفع مباشرة إلى Google.'],
    [false, 'لا عملاء أو شهادات مختلقة', 'لن نعرض شعارات أو آراء أو شهادات امتثال لا نملكها.'],
    [false, 'لا وعود امتثال قبل التحقق', 'متطلبات كل دولة تُراجع وتُقبل أثناء التنفيذ، لا في صفحة تسويقية.'],
  ] : [
    [true, 'We show actual screens', 'Every screenshot on this site is JAKH itself, with clearly labelled demo data.'],
    [true, 'We keep finance steps separate', 'Certificate approval, invoicing, posting and payment are always distinct steps.'],
    [true, 'We keep pricing plain', 'Every app in every pack, priced only by the number of users; hosting is paid directly to Google.'],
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
