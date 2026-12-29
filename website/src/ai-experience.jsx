import { PAGE_VIDEOS, ProductVideo } from './product-video.jsx';
import { ArrowRightIcon, CheckCircleIcon, EyeIcon, ListChecksIcon, LockIcon, ShieldCheckIcon, SparkleIcon, XCircleIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';

const url = (locale, key) => pageById(`${locale}.${key}`).path;
const pick = (locale, value) => value[locale === 'ar' ? 1 : 0];

// AI page (owner, 22 November 2026: "same for AI, WITHIN YOUR PERMISSIONS, make it more detailed and
// invest in it"). Every claim follows docs/MCP.md and docs/AI-REVIEW.md: AI connections read as the
// signed-in person and may only prepare drafts; AI review runs fixed checks with no model call. The
// AI summary from a connected provider is optional and set up later: never describe it as running.
// No accuracy figures, and no claim that the review finds every issue.
const PRINCIPLES = [
  [EyeIcon, ['It sees what you see', 'يرى ما تراه أنت'], ['The AI app signs in as a person. Their job title, companies and projects decide what it can read, and finance and HR figures stay with the people allowed to see them.', 'يسجّل تطبيق الذكاء الاصطناعي الدخول بصفة شخص محدد. مسماه الوظيفي وشركاته ومشاريعه تحدد ما يقرؤه، وتبقى أرقام المالية والموارد البشرية لمن يحق لهم رؤيتها.']],
  [ShieldCheckIcon, ['It suggests, people decide', 'يقترح، والقرار للأشخاص'], ['AI reads, answers and prepares drafts. It never approves, posts, pays or deletes. Those steps stay with your team and their approval rules.', 'الذكاء الاصطناعي يقرأ ويجيب ويُعدّ المسودات. لا يعتمد ولا يرحّل ولا يدفع ولا يحذف أبداً؛ تبقى هذه الخطوات لفريقك ولقواعد الاعتماد.']],
  [ListChecksIcon, ['Everything is recorded', 'كل شيء مسجَّل'], ['Each connection and each question is written to the business audit with the app’s name. The record values themselves are not stored there.', 'يُسجَّل كل اتصال وكل سؤال في سجل تدقيق الأعمال مع اسم التطبيق، دون تخزين قيم السجلات نفسها.']],
  [LockIcon, ['You hold the switch', 'المفتاح بيدك'], ['An administrator can switch AI off for the whole system at any time, and each person can disconnect their own apps.', 'يستطيع المسؤول إيقاف الذكاء الاصطناعي للنظام كله في أي وقت، ويستطيع كل شخص فصل تطبيقاته.']],
];

const STEPS = [
  [['Copy your JAKH address', 'انسخ عنوان JAKH الخاص بك'], ['Preferences shows your system’s AI connection address with a copy button.', 'تعرض التفضيلات عنوان اتصال الذكاء الاصطناعي لنظامك مع زر للنسخ.']],
  [['Add it to your AI app', 'أضفه إلى تطبيق الذكاء الاصطناعي'], ['Paste it as a custom connector in Claude, ChatGPT or another app that supports MCP connectors.', 'الصقه كموصل مخصص في Claude أو ChatGPT أو أي تطبيق يدعم موصلات MCP.']],
  [['Sign in and choose', 'سجّل الدخول واختر'], ['Sign in to JAKH as usual. A consent page names the app and asks whether it may only read or also prepare drafts.', 'سجّل الدخول إلى JAKH كالمعتاد. تعرض صفحة الموافقة اسم التطبيق وتسألك: قراءة فقط أم إعداد مسودات أيضاً.']],
  [['Ask, and disconnect when you like', 'اسأل، وافصل متى شئت'], ['Preferences lists your connections, each with a Disconnect button. Administrators see every connection.', 'تعرض التفضيلات اتصالاتك ولكل منها زر فصل، ويرى المسؤولون جميع الاتصالات.']],
];

const QUESTIONS = [
  ['Which projects are forecast to finish over budget, and by how much?', 'أي المشاريع يُتوقع أن تتجاوز ميزانيتها، وبكم؟'],
  ['Which approved variations have not been certified yet?', 'ما أوامر التغيير المعتمدة التي لم تدخل في مستخلص بعد؟'],
  ['List this month’s purchase orders that were delivered late.', 'اعرض أوامر الشراء التي تأخر توريدها هذا الشهر.'],
  ['What is waiting for my approval, and which is oldest?', 'ما الذي ينتظر اعتمادي، وما أقدمه؟'],
  ['Summarise subcontract applications by project and status.', 'لخّص طلبات دفع مقاولي الباطن حسب المشروع والحالة.'],
  ['Which bank guarantees expire in the next 60 days?', 'ما خطابات الضمان التي تنتهي خلال 60 يوماً؟'],
];

const READS = [
  ['About 50 kinds of business records: tenders and estimates, projects, WBS and cost codes, contracts and BOQ lines, variations, budgets and forecasts, purchase requests and orders, site receipts and diaries, subcontract applications, certificates and bank guarantees.', 'نحو 50 نوعاً من سجلات الأعمال: المناقصات والدراسات، والمشاريع، وهيكل تجزئة العمل ورموز التكلفة، والعقود وبنود جدول الكميات، وأوامر التغيير، والميزانيات والتوقعات، وطلبات وأوامر الشراء، واستلامات الموقع ويومياته، وطلبات دفع مقاولي الباطن، والمستخلصات وخطابات الضمان.'],
  ['Your own role dashboard: its figures, the previous period, the trend and your reminders.', 'لوحة دورك: أرقامها ومقارنتها بالفترة السابقة واتجاهها وتنبيهاتك.'],
  ['Counts and totals grouped the way you ask. Amounts are grouped by currency and never added across currencies.', 'أعداد ومجاميع مجمّعة كما تطلب. تُجمَّع المبالغ حسب العملة ولا تُجمع عملات مختلفة معاً.'],
];
const NEVER_READS = [
  ['Passwords, sign-in keys and security settings.', 'كلمات المرور ومفاتيح الدخول وإعدادات الأمان.'],
  ['Users, system settings, the audit log and integrations.', 'المستخدمون وإعدادات النظام وسجل التدقيق وعمليات الربط.'],
  ['Anything the signed-in person could not open themselves.', 'أي شيء لا يستطيع الشخص المسجّل فتحه بنفسه.'],
];

const DRAFTS = [
  ['The AI app prepares rows for a screen you can already create records on, such as a tender study, a contract BOQ, WBS lines or purchase requests.', 'يُعدّ تطبيق الذكاء الاصطناعي صفوفاً لشاشة تستطيع أصلاً إنشاء سجلات فيها، مثل دراسة مناقصة أو جدول كميات عقد أو بنود هيكل تجزئة العمل أو طلبات الشراء.'],
  ['JAKH checks every row exactly as it checks an Excel upload and shows a preview: what is new, what would change and each row that cannot be imported.', 'يفحص JAKH كل صف كما يفحص ملف Excel تماماً ويعرض معاينة: الجديد وما سيتغيّر وكل صف يتعذّر استيراده.'],
  ['You import all rows or none. New records arrive as drafts, only drafts can change, and status and approval fields are never part of an import.', 'تستورد الصفوف كلها أو لا شيء. تصل السجلات الجديدة كمسودات، ولا تتغيّر إلا المسودات، ولا تدخل حقول الحالة والاعتماد في أي استيراد.'],
  ['For settings administrators, an AI app can also draft a form layout or a private report. Nothing is published until an administrator previews and publishes it.', 'ولمسؤولي الإعدادات، يستطيع التطبيق أيضاً إعداد مسودة لتخطيط نموذج أو تقرير خاص. لا يُنشر شيء حتى يعاينه المسؤول وينشره.'],
];

const CHECKS = [
  [['Payment certificates', 'المستخلصات'], ['What approval would compute or refuse: measurement limits, retention and advance recovery.', 'ما سيحتسبه الاعتماد أو يرفضه: حدود القياس والمحتجزات واسترداد الدفعة المقدمة.']],
  [['Variations and claims', 'أوامر التغيير والمطالبات'], ['Priced variations left waiting, approved variations not yet certified, and notice periods running out.', 'أوامر تغيير مسعّرة تنتظر، وأخرى معتمدة لم تدخل في مستخلص، ومُهل إشعار توشك على الانتهاء.']],
  [['Purchasing', 'المشتريات'], ['A requisition that would fail its budget test, late deliveries, and a price above the last purchase.', 'طلب شراء لن يجتاز فحص الميزانية، وتوريدات متأخرة، وسعر أعلى من آخر شراء.']],
  [['Budgets and forecasts', 'الميزانيات والتوقعات'], ['Overruns, over-commitment, spend ahead of accepted progress and projects with no approved forecast.', 'تجاوزات الميزانية، والالتزامات الزائدة، وصرف يسبق التقدم المقبول، ومشاريع بلا توقع معتمد.']],
  [['Project health', 'صحة المشروع'], ['Cost and schedule performance, forecast margin, unbilled work and open alerts.', 'أداء التكلفة والجدول الزمني، والهامش المتوقع، والأعمال غير المفوترة، والتنبيهات المفتوحة.']],
  [['Approvals', 'الاعتمادات'], ['What is overdue for a decision, and for how long.', 'ما تأخر البتّ فيه، ومنذ متى.']],
  [['Quality, HSE and documents', 'الجودة والسلامة والمستندات'], ['Severe or overdue cases, fixes not yet verified and drawings that have been superseded.', 'حالات خطيرة أو متأخرة، ومعالجات لم يُتحقق منها، ومخططات حلّ محلها إصدار أحدث.']],
  [['Site and programme', 'الموقع والبرنامج الزمني'], ['Working days without a site diary, delays with no change event, and critical activities running late.', 'أيام عمل بلا يومية موقع، وتأخيرات بلا حدث تغيير، وأنشطة حرجة متأخرة.']],
];

const REVIEW_FACTS = [
  ['Checks only: no AI model is called, no API key is used and nothing leaves your system.', 'فحوص فقط: لا يُستدعى أي نموذج ذكاء اصطناعي، ولا يُستخدم أي مفتاح API، ولا يخرج شيء من نظامك.'],
  ['It reads only what you can see on that screen, and never changes a record.', 'تقرأ فقط ما تراه أنت في تلك الشاشة، ولا تغيّر أي سجل.'],
  ['Off until a company administrator switches it on, for the companies and job titles they choose.', 'متوقفة حتى يشغّلها مسؤول الشركة، للشركات والمسميات الوظيفية التي يختارها.'],
  ['Optional, later: an AI summary from an AI provider your company connects, set up with you after your company reviews what would be sent.', 'اختياري لاحقاً: ملخص بالذكاء الاصطناعي من مزوّد تربطه شركتك، يُعدّ معك بعد أن تراجع شركتك ما سيُرسل.'],
];

const NOT = [
  ['It does not approve, post, pay or delete anything.', 'لا يعتمد ولا يرحّل ولا يدفع ولا يحذف شيئاً.'],
  ['It does not get more access than the person who connected it.', 'لا يحصل على صلاحيات أكثر من الشخص الذي ربطه.'],
  ['It does not publish a form, a report or an automation.', 'لا ينشر نموذجاً ولا تقريراً ولا قاعدة آلية.'],
  ['AI review is a set of checks. It will not find every issue and does not replace your commercial or legal review.', 'المراجعة مجموعة فحوص؛ لن تكشف كل مشكلة ولا تغني عن مراجعتك التجارية أو القانونية.'],
];

const ADMIN = [
  ['Switch AI connections on or off for the whole system.', 'تشغيل اتصالات الذكاء الاصطناعي أو إيقافها للنظام كله.'],
  ['Keep every connection read-only by switching drafts off; it applies at once.', 'إبقاء كل الاتصالات للقراءة فقط بإيقاف المسودات، ويسري ذلك فوراً.'],
  ['See every connection, who made it and with which app, and disconnect any of them.', 'عرض كل اتصال ومن أنشأه وبأي تطبيق، وفصل أي منها.'],
  ['Choose the companies and job titles that get the AI review button.', 'اختيار الشركات والمسميات الوظيفية التي يظهر لها زر المراجعة.'],
];

const List = ({ items, locale, no }) => <ul className="capability-list">{items.map(item => <li key={item[0]} className={no ? 'is-no' : undefined}>{no ? <XCircleIcon size={24} aria-hidden="true"/> : <CheckCircleIcon size={24} aria-hidden="true"/>}<span>{pick(locale, item)}</span></li>)}</ul>;

export function AiPage({ locale }) {
  const t = (en, ar) => locale === 'ar' ? ar : en;
  return <>
    <section className="container ai-principles" aria-label={t('How AI works in JAKH', 'كيف يعمل الذكاء الاصطناعي في JAKH')}>
      <ul>{PRINCIPLES.map(([Icon, title, body]) => <li key={title[0]}><Icon size={30} aria-hidden="true"/><h2>{pick(locale, title)}</h2><p>{pick(locale, body)}</p></li>)}</ul>
    </section>

    <section className="container plant-section ai-block" id="connections" aria-labelledby="ai-connections-title">
      <div className="plant-heading"><p className="eyebrow ai-status">{t('Available · set up with you', 'متاح · يُعدّ معك')}</p><h2 id="ai-connections-title">{t('Ask your AI assistant about your projects.', 'اسأل مساعد الذكاء الاصطناعي عن مشاريعك.')}</h2><p>{t('AI connections use MCP, the open standard that AI apps use to reach business systems. Connect the assistant you already use and ask in plain English or Arabic. The connection is set up and checked with you during implementation.', 'تعتمد اتصالات الذكاء الاصطناعي على MCP، المعيار المفتوح الذي تستخدمه تطبيقات الذكاء الاصطناعي للوصول إلى أنظمة الأعمال. اربط المساعد الذي تستخدمه أصلاً واسأل بالعربية أو الإنجليزية. يُعدّ الاتصال ويُتحقق منه معك أثناء التنفيذ.')}</p></div>
      <ol className="ai-steps">{STEPS.map(([title, body], index) => <li key={title[0]}><span aria-hidden="true">{index + 1}</span><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p></li>)}</ol>
      <div className="ai-questions"><h3>{t('Questions people ask', 'أسئلة يطرحها المستخدمون')}</h3><ul>{QUESTIONS.map(question => <li key={question[0]}><SparkleIcon size={17} aria-hidden="true"/>{pick(locale, question)}</li>)}</ul><p className="example-note">{t('Examples. The answer always depends on what the signed-in person is allowed to see.', 'أمثلة. تعتمد الإجابة دائماً على ما يحق للشخص المسجّل رؤيته.')}</p></div>
      <div className="ai-two"><div><h3>{t('What it can read', 'ما الذي يستطيع قراءته')}</h3><List items={READS} locale={locale}/></div><div><h3>{t('What it never sees', 'ما الذي لا يراه أبداً')}</h3><List items={NEVER_READS} locale={locale} no/></div></div>
    </section>

    <section className="container plant-section ai-block" id="drafts" aria-labelledby="ai-drafts-title">
      <div className="plant-heading"><p className="eyebrow">{t('DRAFTS ONLY', 'مسودات فقط')}</p><h2 id="ai-drafts-title">{t('Let AI prepare the draft. You review and import it.', 'دع الذكاء الاصطناعي يُعدّ المسودة، وأنت تراجعها وتستوردها.')}</h2><p>{t('Drafts are optional: your administrator allows them for the system, and each person allows them for their own connection. Otherwise the connection only reads.', 'المسودات اختيارية: يسمح بها المسؤول للنظام، ويسمح بها كل شخص لاتصاله. وإلا فالاتصال للقراءة فقط.')}</p></div>
      <List items={DRAFTS} locale={locale}/>
      <a className="text-link" href={url(locale, 'data-migration')}>{t('See how imports are checked', 'اطّلع على طريقة فحص الاستيراد')}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a>
    </section>

    <section className="container plant-section ai-block" id="review" aria-labelledby="ai-review-title">
      <div className="plant-heading"><p className="eyebrow ai-status">{t('Released · checks only', 'متاحة · فحوص فقط')}</p><h2 id="ai-review-title">{t('AI review: one button on every screen.', 'المراجعة بالذكاء الاصطناعي: زر واحد في كل شاشة.')}</h2><p>{t('Press it and JAKH runs its fixed checks on what you are looking at, then lists what needs attention, most serious first.', 'اضغطه فيشغّل JAKH فحوصه الثابتة على ما تنظر إليه، ثم يعرض ما يحتاج إلى انتباه، الأخطر أولاً.')}</p></div>
      <ProductVideo name={PAGE_VIDEOS.ai} locale={locale} nested/>
      <div className="plant-grid ai-checks">{CHECKS.map(([title, body]) => <article key={title[0]}><h3>{pick(locale, title)}</h3><p>{pick(locale, body)}</p></article>)}</div>
      <List items={REVIEW_FACTS} locale={locale}/>
    </section>

    <section className="container plant-section ai-block ai-two" id="controls">
      <div><p className="eyebrow">{t('FOR ADMINISTRATORS', 'للمسؤولين')}</p><h2>{t('The controls stay with your company.', 'الضوابط تبقى بيد شركتك.')}</h2><List items={ADMIN} locale={locale}/></div>
      <div><p className="eyebrow">{t('PLAINLY', 'بوضوح')}</p><h2>{t('What AI in JAKH does not do.', 'ما لا يفعله الذكاء الاصطناعي في JAKH.')}</h2><List items={NOT} locale={locale} no/></div>
    </section>
  </>;
}
