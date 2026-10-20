import { useState } from 'react';
import { ArrowRightIcon, CheckCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { SOFTWARE_PRICE_USD, monthlySoftwareEstimate } from '../scripts/commercial-offer.mjs';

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
    ['ما سعر JAKH؟', 'قيمة اشتراك البرنامج ٧ دولارات أمريكية لكل مستخدم شهرياً.'],
    ['ما التطبيقات المشمولة؟', 'يشمل الاشتراك جميع تطبيقات JAKH. لا تحتاج إلى اختيار باقة تطبيقات منفصلة.'],
    ['كيف تُحسب الاستضافة؟', 'تكون الاستضافة على Google Cloud. تُناقش المتطلبات والتكلفة بحسب المشروع، وتُدفع رسوم الاستضافة مباشرة إلى Google، وليس إلى JAKH.'],
    ['كيف أخطّط لتنفيذ النظام؟', 'راجع معنا إجراءات العمل وترحيل البيانات والإعداد والتدريب والتكاملات المطلوبة لتحديد نطاق التنفيذ.']
  ] : [
    ['How much does JAKH cost?', 'The software subscription is $7 USD per user per month.'],
    ['Which apps are included?', 'All JAKH apps are included in the subscription. You do not need to select a separate app bundle.'],
    ['How is hosting charged?', 'Hosting is on Google Cloud. Requirements and cost are discussed for your project, and hosting is paid directly to Google, not to JAKH.'],
    ['How do I plan implementation?', 'Review your workflows, migration, configuration, training and integration requirements with us to define the implementation scope.']
  ];
  return <><section className="container subscription-layout"><div className="subscription-plan"><p className="eyebrow">{word(locale, 'SOFTWARE SUBSCRIPTION', 'اشتراك البرنامج')}</p><p className="subscription-amount"><bdi>${SOFTWARE_PRICE_USD}</bdi><span>USD</span></p><p className="subscription-unit">{word(locale, 'per user per month', 'لكل مستخدم شهرياً')}</p><h2>{word(locale, 'All apps included.', 'جميع التطبيقات مشمولة.')}</h2><p>{word(locale, 'Use the connected estimating, project, procurement, certificate and cost-control workflows with one software subscription.', 'استخدم إجراءات التقدير والمشاريع والمشتريات والمستخلصات ورقابة التكلفة المترابطة ضمن اشتراك برنامج واحد.')}</p><a className="text-link" href={url(locale, 'platform')}>{word(locale, 'Explore the included apps', 'استكشف التطبيقات المشمولة')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div><div className="subscription-calculator"><h2>{word(locale, 'Estimate your software subscription.', 'قدّر قيمة اشتراك البرنامج.')}</h2><label htmlFor="pricing-users">{word(locale, 'Number of users', 'عدد المستخدمين')}<input id="pricing-users" name="users" type="number" min="1" step="1" inputMode="numeric" value={users} onChange={e => setUsers(e.target.value)} aria-invalid={total === null || undefined} aria-describedby={total === null ? "subscription-estimate-note pricing-users-error" : "subscription-estimate-note"}/></label><div className="subscription-total" role="status" aria-live="polite"><span>{word(locale, 'Monthly software subscription', 'اشتراك البرنامج الشهري')}</span><strong>{total === null ? '—' : <><bdi>${money(locale, total)}</bdi> <small>USD</small></>}</strong></div>{total === null && <p id="pricing-users-error" className="calculator-error" role="alert">{word(locale, 'Enter a positive whole number of users.', 'أدخل عدداً صحيحاً موجباً من المستخدمين.')}</p>}<p id="subscription-estimate-note">{word(locale, 'This calculates the software subscription only. Google Cloud hosting is separate and paid directly to Google.', 'هذا التقدير لاشتراك البرنامج فقط. استضافة Google Cloud منفصلة وتُدفع تكلفتها مباشرة إلى Google.')}</p><a className="button" href={url(locale, 'demo')}>{word(locale, 'Request a demo', 'اطلب عرضاً توضيحياً')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div></section><section className="container hosting-explanation"><p className="eyebrow">{word(locale, 'HOSTING', 'الاستضافة')}</p><h2>{word(locale, 'Google Cloud, sized to your project.', 'Google Cloud بحسب متطلبات مشروعك.')}</h2><p>{word(locale, 'We discuss your project requirements and hosting cost with you. Hosting is paid directly to Google, separately from the JAKH software subscription.', 'نناقش معك متطلبات مشروعك وتكلفة الاستضافة. تُدفع رسوم الاستضافة مباشرة إلى Google، بصورة منفصلة عن اشتراك برنامج JAKH.')}</p><a className="text-link" href={url(locale, 'implementation')}>{word(locale, 'Review the implementation process', 'راجع إجراءات تنفيذ النظام')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></section><section className="container pricing-faq"><h2>{word(locale, 'Questions about the offer', 'أسئلة حول الاشتراك')}</h2>{faq.map(([question, answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</section></>;
}

export function AboutContent({ locale }) {
  const points = locale === 'ar' ? [
    ['سجلات تدعم قراراتك.', 'يركّز JAKH على الكميات والسجلات وافتراضات التكلفة التي تقف وراء المراجعة التجارية للمشروع.'],
    ['منتج يمكنك استكشافه.', 'اطّلع على شاشات فعلية للمنتج بسجلات تجريبية موضّحة، وتابع إجراء العمل الذي يهم فريقك.'],
    ['اشتراك واضح.', 'جميع التطبيقات مشمولة مقابل ٧ دولارات أمريكية لكل مستخدم شهرياً، مع استضافة Google Cloud منفصلة تُدفع مباشرة إلى Google.']
  ] : [
    ['Records behind the decision.', 'JAKH focuses on the quantities, source records and cost assumptions behind a project’s commercial review.'],
    ['A product you can inspect.', 'Explore actual product screens with clearly labelled demonstration records and follow the workflow that matters to your team.'],
    ['A clear software subscription.', 'All apps are included at $7 USD per user per month, with separate Google Cloud hosting paid directly to Google.']
  ];
  return <><section className="container about-story"><div><p className="eyebrow">{word(locale, 'WHY JAKH', 'لماذا JAKH')}</p><h2>{word(locale, 'Keep the project story connected.', 'حافظ على ترابط معلومات المشروع.')}</h2><p>{word(locale, 'A priced BOQ, a delivery budget and a certificate each explain a different part of a contracting project. JAKH brings those records into a connected process so your team can review the source and understand the next decision.', 'يشرح جدول الكميات المسعّر وميزانية التنفيذ والمستخلص جوانب مختلفة من مشروع المقاولات. يربط JAKH هذه السجلات ضمن إجراءات مترابطة لتتمكن فرقك من مراجعة المصدر وفهم القرار التالي.')}</p><a className="text-link" href={url(locale, 'tour')}>{word(locale, 'Inspect the product tour', 'استكشف جولة المنتج')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a></div><figure className="product-figure"><img src={locale === 'ar' ? '/assets/product-dashboard-ar.webp' : '/assets/product-dashboard.webp'} width="1600" height="856" loading="lazy" alt={word(locale, 'Actual JAKH dashboard with fictional project data', 'لوحة JAKH الفعلية ببيانات مشروع تجريبية')}/><figcaption>{word(locale, 'Illustrative demonstration data', 'بيانات تجريبية توضيحية')}</figcaption></figure></section><section className="container about-principles">{points.map(([title, body]) => <article key={title}><CheckCircleIcon size={27} aria-hidden="true"/><h2>{title}</h2><p>{body}</p></article>)}</section></>;
}
