import { useState } from 'react';
import { ArrowRightIcon, CheckCircleIcon, XCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { LOWEST_PACK_RATE_USD, PACK_MAX_USERS, SOFTWARE_PRICE_USD, USER_PACKS, packQuote } from '../scripts/commercial-offer.mjs';
import { FOUNDER } from './about-founder.js';
import { ScreenPicture } from './screen-picture.jsx';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;
// Arabic counted noun: 3-10 دولارات, 11-99 دولاراً, otherwise دولار.
const arDollars = n => n >= 3 && n <= 10 ? 'دولارات أمريكية' : n >= 11 && n <= 99 ? 'دولاراً أمريكياً' : 'دولار أمريكي';
// Arabic counted noun by the last two digits: 3-10 plural, 11-99 accusative singular, otherwise
// singular (10 مستخدمين, 25 مستخدماً, 100 مستخدم, 250 مستخدماً).
const arCounted = (n, plural, accusative, singular) => { const r = n % 100; return r >= 3 && r <= 10 ? plural : r >= 11 ? accusative : singular; };
export const arUsers = n => arCounted(n, 'مستخدمين', 'مستخدماً', 'مستخدم');
const arDollarWord = n => arCounted(n, 'دولارات', 'دولاراً', 'دولار');
const money = (locale, value) => new Intl.NumberFormat(locale === 'ar' ? 'ar-AE' : 'en-US', { maximumFractionDigits: 0 }).format(value);


// The pack range in one line (footer, R15): from the list price down to the largest pack's rate.
export function PriceRange({ locale }) {
  return <span>{word(locale, `From $${SOFTWARE_PRICE_USD} down to $${LOWEST_PACK_RATE_USD} per user per month`, `من ${money(locale, SOFTWARE_PRICE_USD)} إلى ${money(locale, LOWEST_PACK_RATE_USD)} دولارات للمستخدم شهرياً`)}</span>;
}


// One price line for the demo and contact pages, built from commercial-offer.mjs (western digits).
export function PriceLine({ locale }) {
  return <>{word(locale, `$${SOFTWARE_PRICE_USD} per user per month, down to $${LOWEST_PACK_RATE_USD} with user packs. All apps included.`, `${SOFTWARE_PRICE_USD} ${arDollars(SOFTWARE_PRICE_USD)} لكل مستخدم شهرياً، وينخفض إلى ${LOWEST_PACK_RATE_USD} ${arDollarWord(LOWEST_PACK_RATE_USD)} مع الباقات. جميع التطبيقات مشمولة.`)}</>;
}

// Homepage pricing teaser (R15): the four pack rates straight from commercial-offer.mjs, which OPS
// mirrors. Never type a figure here; the full grid, calculator and FAQ stay on the pricing page.
export function PricingTeaser({ locale }) {
  const ar = locale === 'ar', i = ar ? 1 : 0, dollars = value => `$${money(locale, value)}`;
  return <section className="container pricing-teaser" aria-labelledby="pricing-teaser-title">
    <div className="pricing-teaser-copy"><p className="eyebrow">{word(locale, 'PRICING', 'الأسعار')}</p><h2 id="pricing-teaser-title">{word(locale, `Every app. From $${SOFTWARE_PRICE_USD} down to $${LOWEST_PACK_RATE_USD} per user.`, `كل التطبيقات. من ${money(locale, SOFTWARE_PRICE_USD)} إلى ${money(locale, LOWEST_PACK_RATE_USD)} ${arDollarWord(LOWEST_PACK_RATE_USD)} للمستخدم.`)}</h2><p>{word(locale, 'One product with no modules to buy. The bigger your team, the less each user costs. Hosting is separate, billed to your company by Google.', 'منتج واحد دون وحدات إضافية للشراء. كلما كبر فريقك، قلّت تكلفة كل مستخدم. الاستضافة منفصلة وتُصدر Google فاتورتها لشركتك مباشرة.')}</p><a className="text-link" href={url(locale, 'pricing')}>{word(locale, 'See pricing and find your pack', 'اطّلع على الأسعار واعرف باقتك')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div>
    <ol className="pricing-ladder">{USER_PACKS.map(pack => <li key={pack.id}><span className="ladder-name">{pack.name[i]}</span><span className="ladder-users">{word(locale, `Up to ${pack.users} users`, `حتى ${money(locale, pack.users)} ${arUsers(pack.users)}`)}</span><strong><bdi>{dollars(pack.rate)}</bdi><small>{word(locale, 'per user / month', 'لكل مستخدم شهرياً')}</small></strong><span className="ladder-total">{pack.price === null ? word(locale, 'Pay per user', 'ادفع لكل مستخدم') : word(locale, `${dollars(pack.price)} a month`, `${dollars(pack.price)} شهرياً`)}</span></li>)}</ol>
  </section>;
}

export function PricingContent({ locale }) {
  const ar = locale === 'ar', i = ar ? 1 : 0;
  const [users, setUsers] = useState('10');
  const count = users.trim() === '' ? NaN : Number(users), quote = packQuote(count);
  const dollars = value => `$${money(locale, value)}`;
  const faq = ar ? [
    ['ما سعر JAKH؟', `${money(locale, SOFTWARE_PRICE_USD)} ${arDollars(SOFTWARE_PRICE_USD)} لكل مستخدم شهرياً حتى 10 مستخدمين، ويقل سعر المستخدم مع الباقات الأكبر: 25 مستخدماً بـ 250 دولاراً، و100 بـ 800، و250 بـ 1,500 دولار شهرياً.`],
    ['ما التطبيقات المشمولة؟', 'كل تطبيقات JAKH مشمولة في كل باقة. تختلف الباقات بعدد المستخدمين فقط، لا بالميزات.'],
    ['ماذا لو زاد عدد مستخدمينا عن الباقة؟', 'يُحتسب كل مستخدم إضافي بسعر المستخدم في باقتك، ونُصدر الفاتورة دائماً بالإجمالي الأقل بين الباقات.'],
    ['أكثر من 250 مستخدماً؟', 'تحدث معنا لنتفق على سعر يناسب حجم مجموعتك.'],
    ['كيف تُحسب الاستضافة؟', 'تفتح شركتك حساب فوترة في Google Cloud باسمها، وتُصدر Google فاتورة الخادم لشركتك مباشرة، وليس إلى JAKH. تُنشئ JAKH الخادم على هذا الحساب وتشغّله، والمتطلبات المرجعية مذكورة في هذه الصفحة.'],
    ['وماذا عن تنفيذ النظام؟', 'خطط لنحو ثلاثة أشهر بحسب النطاق. يُتفق في العرض التجاري على التنفيذ والترحيل والتدريب والدعم وأي رسوم.'],
  ] : [
    ['How much does JAKH cost?', `$${SOFTWARE_PRICE_USD} per user per month for up to 10 users, and less per user in bigger packs: 25 users for $250, 100 for $800 and 250 for $1,500 a month.`],
    ['Which apps are included?', 'Every JAKH app is included in every pack. Packs differ only by the number of users, never by features.'],
    ['What if we have more users than our pack?', 'Each extra user costs your pack’s per-user rate, and we always bill whichever pack total is cheaper.'],
    ['More than 250 users?', 'Talk to us and we will agree a price for your group.'],
    ['How is hosting charged?', 'Your company opens a Google Cloud billing account in its own name, and Google bills you directly for the server, not JAKH. JAKH creates the server on that billing account and runs it; the reference requirements are on this page.'],
    ['What about implementation?', 'Plan for about three months, depending on scope. Implementation, migration, training, support and any charges are agreed in your proposal.'],
  ];
  return <>
    <section className="container user-packs" aria-labelledby="packs-title">
      <div className="section-heading"><div><p className="eyebrow">{word(locale, 'USER PACKS', 'باقات المستخدمين')}</p><h2 id="packs-title">{word(locale, 'The more users, the less each one costs.', 'كلما زاد المستخدمون، قلّت تكلفة كل مستخدم.')}</h2></div><p className="section-description">{word(locale, 'Every pack includes every app. Extra users cost the pack’s per-user rate, and we always bill the cheaper total.', 'كل باقة تشمل جميع التطبيقات. يُحتسب المستخدم الإضافي بسعر المستخدم في الباقة، ونُصدر الفاتورة دائماً بالإجمالي الأقل.')}</p></div>
      <ol className="pack-grid">{USER_PACKS.map(pack => <li key={pack.id} className={quote && !quote.contact && quote.pack.id === pack.id ? 'is-current' : undefined}>
        <p className="pack-name">{pack.name[i]}</p>
        <p className="pack-users">{word(locale, `Up to ${pack.users} users`, `حتى ${money(locale, pack.users)} ${arUsers(pack.users)}`)}</p>
        <p className="pack-price"><bdi>{pack.price === null ? dollars(pack.rate) : dollars(pack.price)}</bdi><span>{pack.price === null ? word(locale, 'per user / month', 'لكل مستخدم شهرياً') : word(locale, 'per month', 'شهرياً')}</span></p>
        <p className="pack-rate">{pack.price === null ? word(locale, 'Pay only for the users you have', 'ادفع فقط مقابل مستخدميك') : word(locale, `= ${dollars(pack.rate)} per user`, `= ${dollars(pack.rate)} لكل مستخدم`)}</p>
      </li>)}
        <li className="pack-contact"><p className="pack-name">{word(locale, 'Larger groups', 'المجموعات الأكبر')}</p><p className="pack-users">{word(locale, `More than ${PACK_MAX_USERS} users`, `أكثر من ${money(locale, PACK_MAX_USERS)} ${arUsers(PACK_MAX_USERS)}`)}</p><p className="pack-price"><bdi>{word(locale, 'Talk to us', 'تحدث معنا')}</bdi></p><a className="text-link" href={url(locale, 'contact')}>{word(locale, 'Ask for a price', 'اطلب السعر')}<ArrowRightIcon className="direction-arrow" size={16} aria-hidden="true"/></a></li>
      </ol>
    </section>
    <section className="container subscription-layout"><div className="subscription-plan"><p className="eyebrow">{word(locale, 'EVERY APP INCLUDED', 'كل التطبيقات مشمولة')}</p><h2>{word(locale, 'No modules to buy. No feature tiers.', 'لا وحدات إضافية للشراء ولا مستويات ميزات.')}</h2><p>{word(locale, 'Estimating, projects, procurement, stores, plant, certificates, finance, portals, documentation and the Data Centre are in every pack. A 10-user team and a 250-user group use the same product.', 'التقدير والمشاريع والمشتريات والمخازن والآليات والمستخلصات والمالية والبوابات والوثائق ومركز البيانات موجودة في كل باقة. فريق من 10 مستخدمين ومجموعة من 250 مستخدماً يستخدمان المنتج نفسه.')}</p><a className="text-link" href={url(locale, 'platform')}>{word(locale, 'Explore the included apps', 'استكشف التطبيقات المشمولة')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div>
      <div className="subscription-calculator"><h2>{word(locale, 'Find your pack.', 'اعرف باقتك.')}</h2><label htmlFor="pricing-users">{word(locale, 'Number of users', 'عدد المستخدمين')}<input id="pricing-users" name="users" type="number" min="1" step="1" inputMode="numeric" value={users} onChange={e => setUsers(e.target.value)} aria-invalid={quote === null || undefined} aria-describedby={quote === null ? 'subscription-estimate-note pricing-users-error' : 'subscription-estimate-note'}/></label>
        <div className="subscription-total" role="status" aria-live="polite">{quote === null ? <><span>{word(locale, 'Monthly software subscription', 'اشتراك البرنامج الشهري')}</span><strong>—</strong></> : quote.contact ? <><span>{word(locale, `More than ${PACK_MAX_USERS} users`, `أكثر من ${money(locale, PACK_MAX_USERS)} ${arUsers(PACK_MAX_USERS)}`)}</span><strong>{word(locale, 'Talk to us', 'تحدث معنا')}</strong></> : <><span>{word(locale, `${quote.pack.name[0]} pack · monthly software subscription`, `باقة ${quote.pack.name[1]} · اشتراك البرنامج الشهري`)}</span><strong><bdi>{dollars(quote.total)}</bdi>{word(locale, <> <small>USD</small></>, null)}</strong><span className="pack-per-user">{word(locale, `${dollars(quote.perUser)} per user`, `${dollars(quote.perUser)} لكل مستخدم`)}</span></>}</div>
        {quote === null && <p id="pricing-users-error" className="calculator-error" role="alert">{word(locale, 'Enter a positive whole number of users.', 'أدخل عدداً صحيحاً موجباً من المستخدمين.')}</p>}
        <p id="subscription-estimate-note">{word(locale, 'This calculates the software subscription only. Hosting is separate: Google bills your company directly for the server, and JAKH runs it.', 'يحسب هذا المبلغ اشتراك البرنامج فقط. الاستضافة منفصلة: تُصدر Google فاتورة الخادم لشركتك مباشرة، وتتولى JAKH تشغيله.')}</p>
        <a className="button" href={url(locale, 'demo')}>{word(locale, 'Request a demo', 'اطلب عرضاً توضيحياً')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></section>
    <section className="container hosting-explanation" id="hosting"><p className="eyebrow">{word(locale, 'HOSTING', 'الاستضافة')}</p><h2>{word(locale, 'You pay Google. JAKH runs your server.', 'تدفع لـ Google، وتشغّل JAKH خادم شركتك.')}</h2><p>{word(locale, 'Your company opens a Google Cloud billing account in its own name and pays Google directly, separately from the JAKH software subscription. JAKH creates your server on that billing account, installs JAKH, sets up the backups and runs it. You see every hosting charge in your own Google billing account. Your data stays yours: your team works with it in JAKH, can export it at any time, and receives a copy if you leave. Access to the server itself stays with JAKH.', 'تفتح شركتك حساب فوترة في Google Cloud باسمها وتدفع لـ Google مباشرة، بصورة منفصلة عن اشتراك برنامج JAKH. تُنشئ JAKH خادم شركتك على حساب الفوترة هذا، وتثبّت JAKH، وتُعد النسخ الاحتياطية، وتتولى تشغيله. وترى كل رسوم الاستضافة في حساب الفوترة الخاص بشركتك لدى Google. بياناتك ملك لك: يعمل عليها فريقك في JAKH، ويمكنه تصديرها في أي وقت، وتحصل على نسخة منها إذا غادرت. ويبقى الدخول إلى الخادم نفسه لدى JAKH.')}</p><h3>{word(locale, 'Reference requirements', 'المتطلبات المرجعية')}</h3><dl className="hosting-requirements">{hostingRequirements(locale).map(([term, detail]) => <div key={term}><dt>{term}</dt><dd>{detail}</dd></div>)}</dl><p>{word(locale, 'These are starting points. We confirm the size for your number of users in your proposal.', 'هذه نقاط بداية. نؤكد الحجم المناسب لعدد مستخدميك في العرض التجاري.')}</p><a className="text-link" href={url(locale, 'implementation')}>{word(locale, 'Review the implementation process', 'راجع إجراءات تنفيذ النظام')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></section>
    <section className="container pricing-faq faq-list"><h2>{word(locale, 'Questions about the offer', 'أسئلة حول الاشتراك')}</h2>{faq.map(([question, answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</section>
  </>;
}

function hostingRequirements(locale) {
  return locale === 'ar' ? [
    ['الخادم', 'معالجان افتراضيان (2 vCPU) وذاكرة 8 GB للبدء، وهو حجم خادم العرض التجريبي. تبدأ الفرق الأكبر بحجم أعلى.'],
    ['التخزين', 'قرص SSD بسعة 50 GB للبدء. تزيد المخططات والصور والمستندات المرفوعة من الحاجة إلى المساحة مع الوقت.'],
    ['السرعة', 'قرص SSD وموقع قريب من مستخدميك. نتحقق من سرعة الاستجابة عند التشغيل، ويمكن تكبير الخادم لاحقاً.'],
    ['الموقع', 'منطقة قريبة من مكاتبك أو المنطقة التي تفرضها قواعد إقامة البيانات لديك. في الخليج تتوفر لدى Google Cloud منطقتا الدوحة (قطر) والدمام (السعودية، وفق قواعد الوصول لدى Google).'],
    ['النظام', 'Ubuntu 24.04 LTS وDocker وقاعدة PostgreSQL 16 في حاوية مستقلة.'],
    ['النسخ الاحتياطية', 'نسخة يومية إلى مخزن في منطقة أخرى، تُحفظ 35 يوماً، مع اختبار استعادة شهري.'],
    ['الوصول', 'عنوان ويب لنظامك عبر نفق Cloudflare، فلا يحتاج الخادم إلى منفذ ويب مفتوح.'],
    ['التكلفة', 'تُصدر Google فاتورتها لشركتك كل شهر، وتختلف بحسب الحجم والمنطقة. نناقشها معك قبل الاشتراك.'],
  ] : [
    ['Server', '2 vCPU and 8 GB memory to start, the size the JAKH demo runs on. Larger teams start bigger.'],
    ['Storage', '50 GB SSD to start. Drawings, photos and documents you upload add to it over time.'],
    ['Speed', 'An SSD disk and a region close to your users. We check response times at go-live, and the server can be resized later.'],
    ['Location', 'A region close to your offices, or the one your data-residency rules require. In the Gulf, Google Cloud offers Doha (Qatar) and Dammam (Saudi Arabia, under Google’s access rules).'],
    ['System', 'Ubuntu 24.04 LTS, Docker and a PostgreSQL 16 database in its own container.'],
    ['Backups', 'A daily copy to a storage bucket in another region, kept 35 days, with a restore test every month.'],
    ['Access', 'A web address for your system through a Cloudflare tunnel, so the server needs no open web port.'],
    ['Cost', 'Google bills your company each month; it depends on size and region. We go through it with you before you sign up.'],
  ];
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
    ['مصمم للمقاولين في الإمارات والسعودية.', 'العربية والإنجليزية، مع شاشات من اليمين إلى اليسار، في أنحاء المنتج، من جدول الكميات إلى الرواتب. نرحب بالفرق في بقية دول الخليج، وتُراجع متطلبات كل دولة لكل مشروع.']
  ] : [
    ['The product is live.', 'Explore actual screens, the product tour and sample reports built on a fictional demo company.'],
    ['We are choosing our first contracting teams.', 'Early teams work directly with the people who build JAKH, and their feedback shapes the next releases.'],
    ['Built for contractors in the UAE and Saudi Arabia.', 'English and Arabic, with right-to-left screens, across the product, from the BOQ to payroll. Teams elsewhere in the GCC are welcome; each country’s requirements are reviewed per project.']
  ];
  const promises = locale === 'ar' ? [
    [true, 'نعرض شاشات فعلية', 'كل لقطة على هذا الموقع من JAKH نفسه، ببيانات تجريبية موضّحة.'],
    [true, 'نفصل الخطوات المالية', 'اعتماد المستخلص والفوترة والترحيل والدفع خطوات منفصلة دائماً.'],
    [true, 'سعر واضح', 'كل التطبيقات في كل باقة، والسعر بحسب عدد المستخدمين فقط، وتُصدر Google فاتورة الاستضافة لشركتك مباشرة.'],
    [false, 'لا عملاء أو شهادات مختلقة', 'لن نعرض شعارات أو آراء أو شهادات امتثال لا نملكها.'],
    [false, 'لا وعود امتثال قبل التحقق', 'متطلبات كل دولة تُراجع وتُقبل أثناء التنفيذ، لا في صفحة تسويقية.'],
  ] : [
    [true, 'We show actual screens', 'Every screenshot on this site is JAKH itself, with clearly labelled demo data.'],
    [true, 'We keep finance steps separate', 'Certificate approval, invoicing, posting and payment are always distinct steps.'],
    [true, 'We keep pricing plain', 'Every app in every pack, priced only by the number of users; Google bills your company directly for hosting.'],
    [false, 'No invented customers or badges', 'We will not show logos, testimonials or compliance certificates we do not have.'],
    [false, 'No compliance promises before checking', 'Each country’s requirements are reviewed and accepted during implementation, not on a marketing page.'],
  ];
  return <>
    <FounderNote locale={locale}/>
    <section className="container about-today"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'WHERE JAKH IS TODAY', 'أين يقف JAKH اليوم')}</p><h2>{word(locale, 'A new product you can inspect for yourself.', 'منتج جديد يمكنك تقييمه بنفسك.')}</h2><p>{word(locale, 'JAKH ERP is built and offered by JAKH Enterprises.', 'تطوّر JAKH Enterprises نظام JAKH ERP وتقدّمه.')}</p></div></div>
      <div className="about-principles">{today.map(([title, body]) => <article key={title}><CheckCircleIcon size={27} aria-hidden="true"/><h3>{title}</h3><p>{body}</p></article>)}</div></section>
    <section className="container about-story"><div><p className="eyebrow">{word(locale, 'WHY JAKH', 'لماذا JAKH')}</p><h2>{word(locale, 'Keep the project story connected.', 'حافظ على ترابط معلومات المشروع.')}</h2><p>{word(locale, 'A priced BOQ, a project budget and a certificate each explain a different part of a contracting project. JAKH brings those records into a connected process so your team can review the source and understand the next decision.', 'يشرح جدول الكميات المسعّر وميزانية التنفيذ والمستخلص جوانب مختلفة من مشروع المقاولات. يربط JAKH هذه السجلات ضمن إجراءات مترابطة لتتمكن فرقك من مراجعة المصدر وفهم القرار التالي.')}</p><a className="text-link" href={url(locale, 'roles')}>{word(locale, 'See what each role does in JAKH', 'اطّلع على ما يقوم به كل دور في JAKH')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div><figure className="product-figure"><ScreenPicture name="project-control" locale={locale} sizes={'(max-width: 900px) 100vw, 50vw'} loading="lazy" decoding="async" alt={word(locale, 'Actual JAKH dashboard with fictional project data', 'لوحة JAKH الفعلية ببيانات مشروع تجريبية')}/><figcaption>{word(locale, 'Illustrative demonstration data', 'بيانات تجريبية توضيحية')}</figcaption></figure></section>
    <section className="container about-promises"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'HOW WE WORK', 'كيف نعمل')}</p><h2>{word(locale, 'What we will and will not do.', 'ما سنفعله وما لن نفعله.')}</h2></div></div>
      <ul>{promises.map(([yes, title, body]) => <li key={title} className={yes ? 'is-yes' : 'is-no'}>{yes ? <CheckCircleIcon size={24} aria-hidden="true"/> : <XCircleIcon size={24} aria-hidden="true"/>}<div><h3>{title}</h3><p>{body}</p></div></li>)}</ul></section>
  </>;
}
