// Referral partner programme (owner, 3 December 2026): one page that explains the programme,
// two forms (apply, register a referral) and the partner agreement. The commission rules are the
// owner's: 20% of the first year's subscription fees actually received after discounts and
// excluding VAT, nothing on implementation or set-up, paid by bank transfer once the customer has
// fully paid its first year, bank charges on the partner's side. Anyone may apply.
import { useEffect, useRef, useState } from 'react';
import { ArrowRightIcon, CheckCircleIcon, HandshakeIcon, GlobeIcon, WrenchIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { USER_PACKS } from '../scripts/commercial-offer.mjs';
import { arUsers } from './commercial-experience.jsx';
import { copy } from './site-copy.js';
import { HoneyPot, PrivacyLink, ErrorMessage } from './buyer-experience.jsx';
import { PARTNER_AGREEMENT_VERSION, preparePartnerMessage, prepareReferralMessage, sendEnquiry } from './enquiry-client.mjs';

export const COMMISSION_PERCENT = 20;
const url = (locale, key) => pageById(`${locale}.${key}`).path;
const word = (locale, en, ar) => locale === 'ar' ? ar : en;
const money = (locale, value) => new Intl.NumberFormat(locale === 'ar' ? 'ar-AE' : 'en-US', { maximumFractionDigits: 0 }).format(value);
function Arrow() { return <ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/>; }

// Worked example from the published Team pack (never a typed figure).
function example() {
  const pack = USER_PACKS.find(item => item.id === 'team');
  const yearly = pack.price * 12;
  return { pack, yearly, commission: yearly * COMMISSION_PERCENT / 100 };
}

const STEPS = {
  en: [
    ['Apply', 'Fill in the short form below. It takes about two minutes, and there is no fee to join.'],
    ['We confirm', 'We reply within one working day and confirm you as a JAKH partner by email.'],
    ['Register your referral', 'Tell us about the company before or when you introduce them. We confirm within two working days whether the referral is accepted.'],
    ['Get paid', `When the customer has fully paid its first year, we pay you ${COMMISSION_PERCENT}% by bank transfer.`],
  ],
  ar: [
    ['قدّم طلبك', 'عبّئ النموذج القصير أدناه. يستغرق نحو دقيقتين، والانضمام مجاني.'],
    ['نؤكد انضمامك', 'نرد خلال يوم عمل واحد ونؤكد انضمامك شريكاً لـ JAKH عبر البريد الإلكتروني.'],
    ['سجّل إحالتك', 'أخبرنا عن الشركة قبل تعريفنا بها أو عند ذلك، ونؤكد خلال يومَي عمل قبول الإحالة من عدمه.'],
    ['احصل على عمولتك', `عندما يسدّد العميل قيمة سنته الأولى كاملة، نحوّل لك ${COMMISSION_PERCENT}% بتحويل بنكي.`],
  ],
};

const ROLES = {
  en: {
    you: ['Introduce contracting companies that could use JAKH ERP', 'Register each referral with us', 'Share only what is on our website about prices and features', 'Make sure the company is happy for us to contact them'],
    jakh: ['Product demonstrations and proposals', 'The subscription agreement, pricing and invoicing with the customer', 'Implementation, set-up and data migration', 'Training and technical support', 'Keeping you informed about your referrals'],
  },
  ar: {
    you: ['تعريفنا بشركات مقاولات يمكنها الاستفادة من JAKH ERP', 'تسجيل كل إحالة لدينا', 'مشاركة ما هو منشور على موقعنا فقط عن الأسعار والميزات', 'التأكد من موافقة الشركة على تواصلنا معها'],
    jakh: ['العروض التوضيحية للمنتج والعروض التجارية', 'اتفاقية الاشتراك والتسعير والفوترة مع العميل', 'التنفيذ والتهيئة وترحيل البيانات', 'التدريب والدعم الفني', 'إطلاعك على حالة إحالاتك'],
  },
};

function commissionRules(locale) {
  return locale === 'ar' ? [
    ['النسبة', `${COMMISSION_PERCENT}% من رسوم اشتراك السنة الأولى التي تستلمها JAKH فعلاً.`],
    ['بعد الخصم', 'تُحتسب على المبلغ الذي يدفعه العميل فعلاً بعد أي خصم.'],
    ['دون ضريبة القيمة المضافة', 'لا تشمل ضريبة القيمة المضافة ولا أي ضرائب أخرى.'],
    ['السنة الأولى فقط', 'لا تشمل التجديدات ولا السنوات اللاحقة.'],
    ['الاشتراك فقط', 'لا تشمل رسوم التنفيذ أو التهيئة أو ترحيل البيانات أو التدريب أو أي أعمال مخصّصة، ولا تكاليف الاستضافة.'],
    ['موعد الدفع', 'خلال 30 يوماً من سداد العميل كامل قيمة سنته الأولى.'],
    ['طريقة الدفع', 'تحويل بنكي بالدولار الأمريكي إلى حساب باسمك أو باسم شركتك. يتحمّل الشريك رسوم البنك والتحويل.'],
  ] : [
    ['Rate', `${COMMISSION_PERCENT}% of first-year subscription fees actually received by JAKH.`],
    ['After discounts', 'Worked out on what the customer actually pays, after any discount.'],
    ['Excluding VAT', 'VAT and any other taxes are not included.'],
    ['First year only', 'Renewals and later years are not included.'],
    ['Subscription only', 'Implementation, set-up, data migration, training, custom work and hosting costs are not included.'],
    ['When we pay', 'Within 30 days after the customer has fully paid its first year.'],
    ['How we pay', 'Bank transfer in US dollars to an account in your name or your company’s name. Bank and transfer charges are on the partner’s side.'],
  ];
}

function faq(locale) {
  return locale === 'ar' ? [
    ['هل يمكنني الانضمام من خارج الإمارات؟', 'نعم. نرحّب بالشركاء من أي دولة، ويمكنك العمل عن بُعد بالكامل.'],
    ['هل أحتاج إلى سجل تجاري أو فريق تقني؟', 'لا. يمكن للأفراد والمستقلين والشركات الانضمام. نحن نتولى العروض والتنفيذ والدعم الفني، وأنت مسؤول فقط عن الالتزامات الضريبية والقانونية في بلدك.'],
    ['هل الانضمام مجاني؟', 'نعم. لا توجد رسوم انضمام ولا أهداف مبيعات إلزامية.'],
    ['هل تشمل العمولة تجديد الاشتراكات؟', 'لا. العمولة على قيمة اشتراك السنة الأولى فقط.'],
    ['كيف تُحوَّل العمولة؟', 'بتحويل بنكي بالدولار الأمريكي إلى حساب باسمك أو باسم شركتك. إذا تعذّر التحويل إلى بلدك، نتفق معك على طريقة نظامية أخرى.'],
    ['ماذا لو سجّل شريكان الشركة نفسها؟', 'نراجع كل إحالة قبل قبولها. في الإحالات المؤهلة، تكون الأولوية لأول تسجيل مقبول وتُحفظ الإحالة ستة أشهر من التسجيل. قد لا يتأهل العملاء الحاليون والشركات التي تناقش JAKH بالفعل.'],
    ['هل يمكنني إعادة بيع JAKH بنفسي؟', 'برنامجنا الحالي برنامج إحالة: يتعاقد العميل مع JAKH مباشرة ونصدر له الفواتير. يسعدنا الحديث عن أشكال تعاون أخرى مع الشركاء النشطين لاحقاً.'],
  ] : [
    ['Can I join from outside the UAE?', 'Yes. Partners from any country are welcome, and you can work fully remotely.'],
    ['Do I need a trade licence or a technical team?', 'No. Individuals, freelancers and companies can all join. We handle demos, implementation and technical support; you are only responsible for the tax and legal rules in your own country.'],
    ['Does it cost anything to join?', 'No. There is no joining fee and no sales target.'],
    ['Is commission paid on renewals?', 'No. Commission is on the first year’s subscription only.'],
    ['How is commission paid?', 'By bank transfer in US dollars to an account in your name or your company’s name. If a transfer to your country is not possible, we will agree another lawful way with you.'],
    ['What if two partners register the same company?', 'We review each referral before accepting it. For eligible introductions, the first accepted registration takes priority and is protected for six months from registration. Existing customers and companies already in active discussion with JAKH may not qualify.'],
    ['Can I resell JAKH myself?', 'Our programme is a referral programme: the customer signs with JAKH directly and we invoice them. We are happy to talk about other ways of working with active partners later.'],
  ];
}

export function PartnerHighlights({ locale }) {
  const items = [
    [HandshakeIcon, `${COMMISSION_PERCENT}%`, word(locale, 'commission on subscriptions from your referrals', 'عمولة على اشتراكات العملاء الذين تُحيلهم')],
    [GlobeIcon, word(locale, 'Anyone', 'الجميع'), word(locale, 'Partners anywhere who can introduce contractors in the Middle East and Egypt', 'شركاء من أي دولة يمكنهم إحالة شركات مقاولات في الشرق الأوسط ومصر')],
    [WrenchIcon, word(locale, 'We do the work', 'نتولى العمل'), word(locale, 'Demos, implementation, set-up and support are handled by JAKH', 'العروض والتنفيذ والتهيئة والدعم على JAKH')],
  ];
  return <section className="container partner-highlights" aria-label={word(locale, 'The programme in brief', 'البرنامج باختصار')}>{items.map(([Icon, value, text]) => <div key={text}><Icon size={30} aria-hidden="true"/><strong><bdi>{value}</bdi></strong><p>{text}</p></div>)}</section>;
}

function ApplyForm({ locale, t }) {
  const [state, setState] = useState('idle'), [joiningAs, setJoiningAs] = useState('individual');
  const pending = useRef(false), form = useRef(null), success = useRef(null);
  useEffect(() => { if (state === 'sent') success.current?.focus(); }, [state]);
  async function submit(event) {
    event.preventDefault();if (pending.current || !event.currentTarget.reportValidity()) return;
    pending.current = true;setState('sending');
    const f = Object.fromEntries(new FormData(event.currentTarget));
    const result = await sendEnquiry({ type: 'partner', language: locale, name: f.name, email: f.email, phone: f.phone, company: joiningAs === 'company' ? f.company : '', website: f.website,
      market: f.market, message: preparePartnerMessage({ joiningAs, country: f.country, about: f.about }) });
    pending.current = false;if (result.ok) { setState('sent');form.current?.reset();setJoiningAs('individual'); } else setState(result.reason);
  }
  if (state === 'sent') return <div className="form-success" role="status" ref={success} tabIndex={-1}><CheckCircleIcon size={42}/><h3>{word(locale, 'Thank you. Your application has been sent.', 'شكراً لك. تم إرسال طلبك.')}</h3><p>{word(locale, 'We reply within one working day. Once we confirm you as a partner, register your referrals with the second form on this page.', 'نرد خلال يوم عمل واحد. بعد تأكيد انضمامك، سجّل إحالاتك عبر النموذج الثاني في هذه الصفحة.')}</p><button className="button" onClick={() => setState('idle')}>{word(locale, 'Back to the form', 'العودة إلى النموذج')}</button></div>;
  return <form ref={form} onSubmit={submit} aria-busy={state === 'sending'} aria-labelledby="partner-apply-title">
    <p className="required-fields-note">{word(locale, 'Enter your name, email, home country and referral market. Accept the agreement to apply.', 'أدخل الاسم والبريد الإلكتروني وبلد الإقامة وسوق الإحالة، ووافق على الاتفاقية للتقديم.')}</p>
    <div className="form-row"><label htmlFor="partner-name">{t.formName}<input id="partner-name" name="name" autoComplete="name" required minLength={2} maxLength={100}/></label><label htmlFor="partner-email">{word(locale, 'Email', 'البريد الإلكتروني')}<input id="partner-email" name="email" type="email" autoComplete="email" required maxLength={254} dir="ltr"/></label></div>
    <div className="form-row"><label htmlFor="partner-phone">{word(locale, 'Phone or WhatsApp (optional)', 'الهاتف أو واتساب (اختياري)')}<input id="partner-phone" name="phone" type="tel" autoComplete="tel" maxLength={40} dir="ltr"/></label><label htmlFor="partner-country">{word(locale, 'Country', 'الدولة')}<input id="partner-country" name="country" autoComplete="country-name" required minLength={2} maxLength={60}/></label></div>
    <label htmlFor="partner-market">{word(locale, 'Where can you introduce contractors?', 'في أي سوق يمكنك إحالة شركات مقاولات؟')}
      <select id="partner-market" name="market" required defaultValue="">
        {[['','Choose a market','اختر السوق'],['egypt','Egypt','مصر'],['uae','UAE','الإمارات'],['saudi','Saudi Arabia','السعودية'],
          ['gcc','Other Gulf countries','دول الخليج الأخرى'],['region','Elsewhere in the Middle East','دول أخرى في الشرق الأوسط'],
          ['multiple','Several markets in the Middle East and Egypt','عدة أسواق في الشرق الأوسط ومصر']].map(([key,en,ar]) =>
          <option value={key} key={key}>{word(locale,en,ar)}</option>)}
      </select>
    </label>
    <fieldset className="partner-choice"><legend>{word(locale, 'You are joining as', 'تنضم بصفتك')}</legend>
      {[['individual', word(locale, 'An individual or freelancer', 'فرداً أو مستقلاً')], ['company', word(locale, 'A company', 'شركة')]].map(([value, text]) => <label key={value}><input type="radio" name="joiningAs" value={value} checked={joiningAs === value} onChange={() => setJoiningAs(value)}/>{text}</label>)}</fieldset>
    {joiningAs === 'company' && <label htmlFor="partner-company">{word(locale, 'Company name', 'اسم الشركة')}<input id="partner-company" name="company" required autoComplete="organization" maxLength={120}/></label>}
    <label htmlFor="partner-about">{word(locale, 'Tell us a little about yourself and the companies you know (optional)', 'أخبرنا قليلاً عنك وعن الشركات التي تعرفها (اختياري)')}<textarea id="partner-about" name="about" maxLength={1500} rows={4}/></label>
    <label className="partner-consent"><input type="checkbox" name="agree" required/><span>{word(locale, 'I have read and accept the ', 'قرأت وأوافق على ')}<a href={url(locale, 'partner-agreement')}>{word(locale, 'Referral Partner Agreement', 'اتفاقية شريك الإحالة')}</a> ({PARTNER_AGREEMENT_VERSION.label[locale === 'ar' ? 1 : 0]}).</span></label>
    <HoneyPot/><PrivacyLink locale={locale}/><ErrorMessage locale={locale} state={state}/>
    <button type="submit" className="button" disabled={state === 'sending'}>{state === 'sending' ? t.formSending : word(locale, 'Apply to become a partner', 'قدّم طلب الانضمام')}<Arrow/></button>
  </form>;
}

function ReferralForm({ locale, t }) {
  const [state, setState] = useState('idle');
  const pending = useRef(false), form = useRef(null), success = useRef(null);
  useEffect(() => { if (state === 'sent') success.current?.focus(); }, [state]);
  async function submit(event) {
    event.preventDefault();if (pending.current || !event.currentTarget.reportValidity()) return;
    pending.current = true;setState('sending');
    const f = Object.fromEntries(new FormData(event.currentTarget));
    const result = await sendEnquiry({ type: 'referral', language: locale, name: f.name, email: f.email, phone: f.phone, company: f.company, website: f.website,
      message: prepareReferralMessage({ partnerName: f.partnerName, partnerEmail: f.partnerEmail, country: f.country, users: f.users, notes: f.notes }) });
    pending.current = false;if (result.ok) { setState('sent');form.current?.reset(); } else setState(result.reason);
  }
  if (state === 'sent') return <div className="form-success" role="status" ref={success} tabIndex={-1}><CheckCircleIcon size={42}/><h3>{word(locale, 'Thank you. Your referral has been registered.', 'شكراً لك. تم تسجيل إحالتك.')}</h3><p>{word(locale, 'We record the date and time we received it. We will confirm by email within two working days whether the referral is accepted before contacting the company.', 'سجّلنا تاريخ ووقت استلامها. سنؤكد لك عبر البريد الإلكتروني خلال يومَي عمل قبول الإحالة من عدمه قبل التواصل مع الشركة.')}</p><button className="button" onClick={() => setState('idle')}>{word(locale, 'Register another referral', 'سجّل إحالة أخرى')}</button></div>;
  return <form ref={form} onSubmit={submit} aria-busy={state === 'sending'} aria-labelledby="partner-register-title">
    <p className="required-fields-note">{word(locale, 'Use the email you applied with, so we can match the referral to you.', 'استخدم البريد الإلكتروني الذي قدّمت به طلب الانضمام لنربط الإحالة بك.')}</p>
    <h4 className="partner-form-group">{word(locale, 'You, the partner', 'بياناتك كشريك')}</h4>
    <div className="form-row"><label htmlFor="referral-partner-name">{t.formName}<input id="referral-partner-name" name="partnerName" autoComplete="name" required minLength={2} maxLength={100}/></label><label htmlFor="referral-partner-email">{word(locale, 'Your partner email', 'بريدك الإلكتروني كشريك')}<input id="referral-partner-email" name="partnerEmail" type="email" autoComplete="email" required maxLength={254} dir="ltr"/></label></div>
    <h4 className="partner-form-group">{word(locale, 'The company you are referring', 'الشركة التي تُحيلها')}</h4>
    <div className="form-row"><label htmlFor="referral-company">{word(locale, 'Company name', 'اسم الشركة')}<input id="referral-company" name="company" required maxLength={120} autoComplete="off"/></label><label htmlFor="referral-country">{word(locale, 'Country (optional)', 'الدولة (اختياري)')}<input id="referral-country" name="country" maxLength={60} autoComplete="off"/></label></div>
    <div className="form-row"><label htmlFor="referral-name">{word(locale, 'Contact person', 'الشخص المسؤول')}<input id="referral-name" name="name" required minLength={2} maxLength={100} autoComplete="off"/></label><label htmlFor="referral-email">{word(locale, 'Their work email', 'بريد العمل الخاص به')}<input id="referral-email" name="email" type="email" required maxLength={254} dir="ltr" autoComplete="off"/></label></div>
    <div className="form-row"><label htmlFor="referral-phone">{word(locale, 'Their phone (optional)', 'هاتفه (اختياري)')}<input id="referral-phone" name="phone" type="tel" maxLength={40} dir="ltr" autoComplete="off"/></label><label htmlFor="referral-users">{word(locale, 'Expected number of users (optional)', 'العدد المتوقع للمستخدمين (اختياري)')}<input id="referral-users" name="users" inputMode="numeric" maxLength={10} autoComplete="off"/></label></div>
    <label htmlFor="referral-notes">{word(locale, 'Anything we should know? (optional)', 'هل هناك ما ينبغي أن نعرفه؟ (اختياري)')}<textarea id="referral-notes" name="notes" maxLength={1500} rows={3} placeholder={word(locale, 'For example, what they use today and when they want to decide.', 'مثلاً: ما النظام الذي يستخدمونه اليوم ومتى يريدون اتخاذ القرار.')}/></label>
    <label className="partner-consent"><input type="checkbox" name="permission" required/><span>{word(locale, 'The company knows I am referring them and is happy for JAKH to contact them.', 'الشركة على علم بإحالتي لها وموافقة على تواصل JAKH معها.')}</span></label>
    <HoneyPot/><PrivacyLink locale={locale}/><ErrorMessage locale={locale} state={state}/>
    <button type="submit" className="button" disabled={state === 'sending'}>{state === 'sending' ? t.formSending : word(locale, 'Register the referral', 'سجّل الإحالة')}<Arrow/></button>
  </form>;
}

function PartnerForms({ locale }) {
  const t = copy[locale];
  const [tab, setTab] = useState('apply');
  useEffect(() => {
    const pick = () => { if (window.location.hash === '#register') setTab('register'); else if (window.location.hash === '#apply') setTab('apply'); };
    pick();window.addEventListener('hashchange', pick);return () => window.removeEventListener('hashchange', pick);
  }, []);
  const tabs = [['apply', word(locale, 'Apply to join', 'طلب الانضمام')], ['register', word(locale, 'Register a referral', 'تسجيل إحالة')]];
  return <section className="partner-forms" id="partner-forms"><div className="container">
    <span id="apply" className="partner-anchor"/><span id="register" className="partner-anchor"/>
    <div className="section-heading"><div><p className="eyebrow">{word(locale, 'PARTNER FORMS', 'نماذج الشركاء')}</p><h2>{word(locale, 'Join, then register your referrals.', 'انضم، ثم سجّل إحالاتك.')}</h2></div></div>
    <div className="partner-tabs" role="tablist" aria-label={word(locale, 'Partner forms', 'نماذج الشركاء')}>{tabs.map(([key, text]) => <button key={key} id={`partner-tab-${key}`} role="tab" type="button" aria-selected={tab === key} aria-controls={`partner-panel-${key}`} tabIndex={tab === key ? 0 : -1} onClick={() => setTab(key)}
      onKeyDown={event => { if (['ArrowRight', 'ArrowLeft'].includes(event.key)) { const next = tab === 'apply' ? 'register' : 'apply';setTab(next);document.getElementById(`partner-tab-${next}`)?.focus(); } }}>{text}</button>)}</div>
    <div className="partner-panels">
      <div className="enquiry-panel partner-panel" id="partner-panel-apply" role="tabpanel" aria-labelledby="partner-tab-apply" hidden={tab !== 'apply'}><h3 id="partner-apply-title">{word(locale, 'Apply to become a JAKH partner', 'قدّم طلب الانضمام إلى شركاء JAKH')}</h3><ApplyForm locale={locale} t={t}/></div>
      <div className="enquiry-panel partner-panel" id="partner-panel-register" role="tabpanel" aria-labelledby="partner-tab-register" hidden={tab !== 'register'}><h3 id="partner-register-title">{word(locale, 'Register a referral', 'سجّل إحالة')}</h3><ReferralForm locale={locale} t={t}/></div>
      <aside className="enquiry-aside partner-aside"><p className="eyebrow">{word(locale, 'GOOD TO KNOW', 'معلومات مفيدة')}</p><ul>
        {[word(locale, 'We reply within one working day.', 'نرد خلال يوم عمل واحد.'), word(locale, 'Accepted referrals are protected for six months from registration.', 'تبقى الإحالة المقبولة محفوظة باسمك ستة أشهر من تاريخ تسجيلها.'), word(locale, 'Every form is saved with the date and time we receive it.', 'يُحفظ كل نموذج بتاريخ ووقت استلامه.'), word(locale, 'Please do not share passwords or confidential project records.', 'يرجى عدم مشاركة كلمات المرور أو سجلات المشاريع السرية.')].map(text => <li key={text}><CheckCircleIcon size={20} aria-hidden="true"/><span>{text}</span></li>)}
      </ul><a className="text-link" href={url(locale, 'partner-agreement')}>{word(locale, 'Read the partner agreement', 'اقرأ اتفاقية الشريك')}<Arrow/></a></aside>
    </div>
  </div></section>;
}

export function PartnerContent({ locale }) {
  const ex = example(), ar = locale === 'ar', d = value => `$${money(locale, value)}`;
  return <>
    <PartnerHighlights locale={locale}/>
    <section className="process-section partner-steps"><div className="container"><p className="eyebrow">{word(locale, 'HOW IT WORKS', 'كيف يعمل البرنامج')}</p><h2>{word(locale, 'Four simple steps.', 'أربع خطوات بسيطة.')}</h2>
      <ol className="partner-step-list">{STEPS[locale].map(([title, text], index) => <li key={title}><span className="step-number">{String(index + 1).padStart(2, '0')}</span><h3>{title}</h3><p>{text}</p></li>)}</ol></div></section>
    <section className="container partner-roles"><div className="section-heading"><div><p className="eyebrow">{word(locale, 'WHO DOES WHAT', 'توزيع الأدوار')}</p><h2>{word(locale, 'You make the introduction. We take it from there.', 'أنت تُعرّفنا، ونحن نتولى الباقي.')}</h2></div></div>
      <div className="partner-role-grid">{[['you', word(locale, 'You', 'أنت')], ['jakh', 'JAKH']].map(([key, title]) => <article key={key}><h3>{title}</h3><ul>{ROLES[locale][key].map(text => <li key={text}><CheckCircleIcon size={21} aria-hidden="true"/><span>{text}</span></li>)}</ul></article>)}</div></section>
    <section className="container partner-commission" id="commission"><div><p className="eyebrow">{word(locale, 'YOUR COMMISSION', 'عمولتك')}</p><h2>{word(locale, 'Clear rules, worked out the same way every time.', 'قواعد واضحة تُطبّق بالطريقة نفسها في كل مرة.')}</h2>
      <dl className="partner-rules">{commissionRules(locale).map(([term, text]) => <div key={term}><dt>{term}</dt><dd>{text}</dd></div>)}</dl></div>
      <aside className="partner-example" aria-labelledby="partner-example-title"><p className="eyebrow">{word(locale, 'EXAMPLE', 'مثال')}</p><h3 id="partner-example-title">{word(locale, `A company of ${ex.pack.users} users subscribes`, `شركة من ${money(locale, ex.pack.users)} ${arUsers(ex.pack.users)} تشترك`)}</h3>
        <dl><div><dt>{word(locale, `${ex.pack.name[0]} pack, per month`, `باقة ${ex.pack.name[1]}، شهرياً`)}</dt><dd><bdi>{d(ex.pack.price)}</bdi></dd></div><div><dt>{word(locale, 'First-year subscription', 'اشتراك السنة الأولى')}</dt><dd><bdi>{d(ex.yearly)}</bdi></dd></div><div className="partner-example-total"><dt>{word(locale, `Your ${COMMISSION_PERCENT}% commission`, `عمولتك ${COMMISSION_PERCENT}%`)}</dt><dd><bdi>{d(ex.commission)}</bdi></dd></div></dl>
        <p>{word(locale, 'Before VAT, after any discount. Implementation and set-up fees are not included.', 'قبل ضريبة القيمة المضافة وبعد أي خصم. لا تشمل رسوم التنفيذ والتهيئة.')}</p>
        <a className="text-link" href={url(locale, 'pricing')}>{word(locale, 'See our prices', 'اطّلع على أسعارنا')}<Arrow/></a></aside></section>
    <PartnerForms locale={locale}/>
    <section className="container faq-list partner-faq"><h2>{word(locale, 'Questions partners ask', 'أسئلة يطرحها الشركاء')}</h2>{faq(locale).map(([q, a]) => <details key={q}><summary>{q}</summary><p>{a}</p></details>)}
      <p className="partner-faq-more">{ar ? <>لديك سؤال آخر؟ <a href={`${url(locale, 'contact')}?topic=other`}>تواصل معنا</a>.</> : <>Another question? <a href={`${url(locale, 'contact')}?topic=other`}>Contact us</a>.</>}</p></section>
  </>;
}

// The agreement: plain words, numbered sections, a fixed version. A new version gets a new
// number and date; applications record the version the partner accepted.
const AGREEMENT = {
  en: [
    ['About this agreement', [
      'This agreement is between JAKH and you, the partner. It explains how the JAKH referral partner programme works and what each of us can expect.',
      'It applies from the day we confirm by email that you have been accepted as a partner. By applying, you confirm that you have read it and accept it.',
    ]],
    ['Who can be a partner', [
      'Individuals, freelancers and companies in any country can apply. You do not need a trade licence or a technical team.',
      'You are responsible for the tax, licensing and other legal rules that apply to you in your own country. JAKH may accept or decline an application.',
    ]],
    ['What you do', [
      'You introduce contracting companies that could benefit from JAKH ERP, and you register each one with us through the referral form on our website.',
      'When you talk about JAKH, please be honest and use only the information on our website about prices, features and services. Please do not make promises on our behalf or present yourself as a JAKH employee or agent.',
      'Before you register a company, make sure it is happy for JAKH to contact it. Do not send unrequested bulk messages in JAKH’s name.',
    ]],
    ['What JAKH does', [
      'JAKH handles product demonstrations, proposals, the subscription agreement, pricing, invoicing, implementation, set-up, data migration, training and technical support.',
      'The customer signs its subscription agreement with JAKH directly. JAKH decides whether to offer a subscription and on what terms.',
      'We will keep you informed about the progress of your referrals.',
    ]],
    ['Registering a referral', [
      'A referral counts from the date and time we receive your registration. We confirm within two working days whether it is accepted.',
      'An accepted referral is protected in your name for six months from the registration date. If the customer signs within that period, the commission is yours.',
      'We may not accept a referral if the company is already a JAKH customer, or if we were already in discussion with it in the six months before your registration. If two partners register the same company, priority goes to the first eligible registration accepted by JAKH. Submitting a company name alone does not reserve it or create a right to commission.',
    ]],
    ['Your commission', [
      `Your commission is ${COMMISSION_PERCENT}% of subscription fees actually received by JAKH for the first 12 months of the customer’s first subscription, after any discount and excluding VAT and other taxes.`,
      'Commission is not paid on renewals or later years, or on implementation, set-up, data migration, training, custom work, hosting or any other one-off or third-party charges.',
    ]],
    ['When and how we pay', [
      'We pay your commission within 30 days after the customer has fully paid its first-year subscription fees.',
      'We pay by bank transfer in US dollars to an account in your name or your company’s name. Bank, transfer and currency charges are on the partner’s side. If a transfer to your country is not possible, we will agree another lawful way with you.',
      'If the customer receives a refund or credit for that first year, the commission is adjusted to match what the customer actually paid.',
    ]],
    ['Confidentiality and personal data', [
      'Please keep any non-public information about JAKH, our prices and our customers confidential.',
      'Share a contact’s details with us only with their permission. We use them only to discuss JAKH with that company, as described in our privacy notice.',
    ]],
    ['Working together', [
      'You and JAKH are independent of each other. This agreement does not create employment, an agency, a joint venture or exclusivity, and either of us may work with others.',
      'There is no joining fee and no sales target.',
    ]],
    ['Ending the agreement', [
      'Either of us can end this agreement at any time by email. Referrals accepted before that date stay protected for their six months, and commission on them is still paid under this agreement.',
      'We may end the agreement immediately if a partner misleads customers or breaks this agreement in a serious way.',
    ]],
    ['Changes', [
      'We may update this agreement. We will email partners at least 30 days before a change takes effect, and a change never reduces commission on referrals already accepted.',
    ]],
    ['Law and disputes', [
      'This agreement is governed by the laws of the United Arab Emirates. If a disagreement arises, we will first try to settle it together in good faith; if we cannot, the competent courts of the United Arab Emirates will decide.',
    ]],
  ],
  ar: [
    ['عن هذه الاتفاقية', [
      'هذه الاتفاقية بين JAKH وبينك أنت الشريك. توضح كيف يعمل برنامج شركاء الإحالة لدى JAKH وما يمكن لكل طرف أن يتوقعه من الآخر.',
      'تسري الاتفاقية من اليوم الذي نؤكد فيه عبر البريد الإلكتروني قبول انضمامك شريكاً. وبتقديم طلبك تؤكد أنك قرأتها ووافقت عليها.',
    ]],
    ['من يمكنه أن يكون شريكاً', [
      'يمكن للأفراد والمستقلين والشركات من أي دولة التقدّم بطلب الانضمام، ولا يُشترط سجل تجاري أو فريق تقني.',
      'أنت مسؤول عن الالتزامات الضريبية والترخيصية والقانونية التي تنطبق عليك في بلدك. ويحق لـ JAKH قبول الطلب أو الاعتذار عنه.',
    ]],
    ['دورك', [
      'تعرّفنا بشركات مقاولات يمكنها الاستفادة من JAKH ERP، وتسجّل كل شركة لدينا عبر نموذج الإحالة على موقعنا.',
      'عند الحديث عن JAKH نرجو أن تلتزم بالدقة وأن تستخدم المعلومات المنشورة على موقعنا فقط عن الأسعار والميزات والخدمات، وألا تقدّم وعوداً نيابة عنا أو تعرّف نفسك موظفاً أو وكيلاً لـ JAKH.',
      'قبل تسجيل أي شركة، تأكد من موافقتها على تواصل JAKH معها، ولا ترسل رسائل جماعية غير مطلوبة باسم JAKH.',
    ]],
    ['دور JAKH', [
      'تتولى JAKH العروض التوضيحية للمنتج والعروض التجارية واتفاقية الاشتراك والتسعير والفوترة والتنفيذ والتهيئة وترحيل البيانات والتدريب والدعم الفني.',
      'يوقّع العميل اتفاقية الاشتراك مع JAKH مباشرة، وتقرّر JAKH تقديم الاشتراك من عدمه وشروطه.',
      'سنُطلعك على تقدّم إحالاتك.',
    ]],
    ['تسجيل الإحالة', [
      'تُحتسب الإحالة من تاريخ ووقت استلامنا تسجيلك، ونؤكد خلال يومَي عمل قبولها من عدمه.',
      'تبقى الإحالة المقبولة محفوظة باسمك ستة أشهر من تاريخ التسجيل، فإذا وقّع العميل خلال هذه المدة استحققت العمولة.',
      'قد لا نقبل الإحالة إذا كانت الشركة عميلاً لـ JAKH بالفعل، أو كنا على تواصل معها خلال الأشهر الستة السابقة لتسجيلك. وإذا سجّل شريكان الشركة نفسها، تكون الأولوية لأول تسجيل مؤهل تقبله JAKH. لا يكفي إرسال اسم شركة لحجزها أو لاستحقاق العمولة.',
    ]],
    ['عمولتك', [
      `عمولتك ${COMMISSION_PERCENT}% من رسوم الاشتراك التي يدفعها العميل عن أول 12 شهراً من اشتراكه الأول في JAKH والتي تستلمها JAKH فعلاً، بعد أي خصم ودون ضريبة القيمة المضافة والضرائب الأخرى.`,
      'لا تُستحق العمولة على التجديدات أو السنوات اللاحقة، ولا على رسوم التنفيذ أو التهيئة أو ترحيل البيانات أو التدريب أو الأعمال المخصّصة أو الاستضافة أو أي رسوم لمرة واحدة أو رسوم لأطراف أخرى.',
    ]],
    ['موعد الدفع وطريقته', [
      'ندفع عمولتك خلال 30 يوماً من سداد العميل كامل رسوم اشتراك سنته الأولى.',
      'ندفع بتحويل بنكي بالدولار الأمريكي إلى حساب باسمك أو باسم شركتك، ويتحمّل الشريك رسوم البنك والتحويل وفروق العملة. وإذا تعذّر التحويل إلى بلدك، نتفق معك على طريقة نظامية أخرى.',
      'إذا حصل العميل على استرداد أو إشعار دائن عن السنة الأولى، تُعدَّل العمولة بما يطابق ما دفعه العميل فعلاً.',
    ]],
    ['السرية والبيانات الشخصية', [
      'نرجو الحفاظ على سرية أي معلومات غير منشورة عن JAKH وأسعارنا وعملائنا.',
      'لا تشارك بيانات أي شخص معنا إلا بإذنه. نستخدم هذه البيانات فقط للحديث مع تلك الشركة عن JAKH، وفق إشعار الخصوصية لدينا.',
    ]],
    ['طبيعة العلاقة', [
      'أنت وJAKH طرفان مستقلان. لا تنشئ هذه الاتفاقية علاقة عمل أو وكالة أو شراكة تجارية أو حصرية، ولكل طرف أن يتعاون مع غيره.',
      'لا توجد رسوم انضمام ولا أهداف مبيعات.',
    ]],
    ['إنهاء الاتفاقية', [
      'يمكن لأي طرف إنهاء هذه الاتفاقية في أي وقت عبر البريد الإلكتروني. تبقى الإحالات المقبولة قبل ذلك محفوظة طوال أشهرها الستة، وتُدفع عمولتها وفق هذه الاتفاقية.',
      'يحق لنا إنهاء الاتفاقية فوراً إذا ضلّل الشريك العملاء أو أخلّ بهذه الاتفاقية إخلالاً جسيماً.',
    ]],
    ['التعديلات', [
      'قد نحدّث هذه الاتفاقية، وسنبلغ الشركاء بالبريد الإلكتروني قبل 30 يوماً على الأقل من سريان أي تعديل، ولن يُنقص أي تعديل عمولة إحالات سبق قبولها.',
    ]],
    ['القانون وتسوية الخلافات', [
      'تخضع هذه الاتفاقية لقوانين دولة الإمارات العربية المتحدة. وإذا نشأ خلاف، نسعى أولاً إلى تسويته معاً بحسن نية، فإن تعذّر ذلك تختص به المحاكم المختصة في دولة الإمارات العربية المتحدة.',
    ]],
  ],
};
export const AGREEMENT_SECTIONS = AGREEMENT;

export function PartnerAgreement({ locale }) {
  return <article className="container legal-content partner-agreement">
    <p className="legal-updated">{PARTNER_AGREEMENT_VERSION.label[locale === 'ar' ? 1 : 0]}</p>
    {AGREEMENT[locale].map(([heading, paragraphs], index) => <section key={heading}><h2>{`${index + 1}. ${heading}`}</h2>{paragraphs.map(text => <p key={text}>{text}</p>)}</section>)}
    <div className="partner-agreement-end"><a className="button" href={`${url(locale, 'partners')}#apply`}>{word(locale, 'Apply to become a partner', 'قدّم طلب الانضمام')}<Arrow/></a><a className="text-link" href={url(locale, 'partners')}>{word(locale, 'Back to the partner programme', 'العودة إلى برنامج الشركاء')}<Arrow/></a></div>
  </article>;
}
