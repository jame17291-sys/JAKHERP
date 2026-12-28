import { useEffect, useRef, useState } from 'react';
import { ArrowRightIcon, ArrowUpRightIcon, CaretDownIcon, ChartBarIcon, CheckCircleIcon, ClipboardTextIcon, FileTextIcon, GlobeIcon, ListIcon, ShoppingCartIcon, XIcon } from '@phosphor-icons/react';
import { ROUTES, SIGN_IN_HREFS, pageById, alternateFor } from '../scripts/site-routes.mjs';
import { copy, workflowDetails, implementationSteps } from './site-copy.js';
import { guideCovers } from './guide-covers.js';
import { buyerContent } from './buyer-content.js';
import { pageCallsToAction, workflowCallsToAction } from './page-cta.js';
import { PlatformModules } from './platform-modules.jsx';
import { AiPage } from './ai-experience.jsx';
import { OutcomeExample, ProductTour, RegionalContent, PracticalImplementation, LegalContent, EnquiryExperience, ResourceSignup } from './buyer-experience.jsx';
import { safeArticleLink } from './enquiry-client.mjs';
import { AboutContent, PriceRange, PricingContent } from './commercial-experience.jsx';
import { RolesContent } from './roles-experience.jsx';
import { RebuiltHome, ProductPreview, Ecosystem, FormInvitation, KnowledgeSection } from './erp-experience.jsx';
import { fullScreen, screenImage } from './screens.js';
import { PartnerAgreement, PartnerContent } from './partner-experience.jsx';
import { ChatWidget } from './chat-widget.jsx';
import { WorkflowGuides } from './workflow-guides.jsx';
import { AiSection, CompaniesSection, PeopleSection, PlatformHub, CAPABILITY_PAGES, CapabilityContent, DemoOffer, MaterialLifecycleSection, PlantPage } from './capability-pages.jsx';

const workflowIds = ['tendering-estimating', 'projects-contracts', 'procurement-site-operations', 'commercial-certificates-variations', 'cost-control-finance-reporting'];
const workflowIcons = [ClipboardTextIcon, FileTextIcon, ShoppingCartIcon, ClipboardTextIcon, ChartBarIcon];
const pathFor = (locale, key) => pageById(`${locale}.${key}`).path;
const demoHref = (locale, workflow) => pathFor(locale, 'demo') + (workflow ? `?workflow=${encodeURIComponent(workflow)}` : '');
const evidence = {
  'tendering-estimating': [['estimate', 'Approved tender estimate with its cost, selling amount and margin', 'دراسة المناقصة المعتمدة مع التكلفة ومبلغ البيع والهامش'], ['sales-order', 'The sales order linked to its estimate, contract, invoices and awarded project', 'أمر البيع المرتبط بالدراسة والعقد والفواتير والمشروع المُرسى']],
  'projects-contracts': [['sales-order', 'Sales order with estimate, contract, invoice and project links', 'أمر البيع وروابط الدراسة والعقد والفواتير والمشروع'], ['project-control', 'Project control: revised budget, commitments, actual cost and certified revenue', 'رقابة المشروع: الميزانية المعدلة والالتزامات والتكلفة الفعلية والإيراد المستخلص']],
  'procurement-site-operations': [['materials', 'An installed window with its plan, lot or serial number and stock evidence', 'نافذة مركّبة مع خطتها ورقم الدفعة أو الرقم التسلسلي وأدلة المخزون'], ['project-control', 'Commitments and actual project cost kept separate', 'فصل الالتزامات عن التكلفة الفعلية للمشروع']],
  'commercial-certificates-variations': [['certificate', 'Approved interim payment certificate with its draft invoice, contract and project links', 'مستخلص دفع مرحلي معتمد مع مسودة فاتورته وروابط العقد والمشروع'], ['project-control', 'Certified revenue beside budget, commitments and actual cost', 'الإيراد المستخلص بجانب الميزانية والالتزامات والتكلفة الفعلية']],
  'cost-control-finance-reporting': [['project-control', 'Budget, commitments, actual cost and certified revenue in context', 'الميزانية والالتزامات والتكلفة الفعلية والإيراد المستخلص في سياقها'], ['portfolio-health', 'Portfolio health: budget, actual cost, forecast and margin warnings by project', 'صحة المحفظة: الميزانية والتكلفة الفعلية والتوقعات وتنبيهات الهامش لكل مشروع']],
};


function Arrow({ size = 18 }) { return <ArrowRightIcon className="direction-arrow" size={size} aria-hidden="true"/>; }
function TextLink({ href, children, className = '' }) { return <a className={`text-link ${className}`} href={href}>{children}<Arrow/></a>; }
function ButtonLink({ href, children, light = false }) { return <a href={href} className={`button${light ? ' button-light' : ''}`}>{children}<Arrow/></a>; }
function Brand({ locale }) { return <a className="brand" href={pathFor(locale, 'home')} aria-label="JAKH ERP"><strong>JAKH</strong><span>ERP</span></a>; }

function Header({ page, t }) {
  const [open, setOpen] = useState(null), [mobile, setMobile] = useState(false);
  const header = useRef(null), locale = page.locale;
  useEffect(() => {
    function outside(event) { if (!header.current?.contains(event.target)) { setOpen(null);setMobile(false); } }
    document.addEventListener('pointerdown', outside);return () => document.removeEventListener('pointerdown', outside);
  }, []);
  const groups = [
    ['platform', t.platform, [['#product', locale === 'ar' ? 'المنتج' : 'Product'], ['platform', locale === 'ar' ? 'نظرة عامة على المنصة' : 'Platform overview'], ['tour', locale === 'ar' ? 'جولة المنتج' : 'Product tour'], ['roles', locale === 'ar' ? 'لكل دور في فريقك' : 'For every role'], ['people', locale === 'ar' ? 'الموظفون والرواتب' : 'People & payroll'], ['ai', locale === 'ar' ? 'الذكاء الاصطناعي و MCP' : 'AI and MCP'], ['portals', locale === 'ar' ? 'البوابات' : 'Portals'], ['plant-equipment', locale === 'ar' ? 'الآليات والمعدات' : 'Plant & equipment'], ['quality-documents', locale === 'ar' ? 'ضبط المستندات والجودة والسلامة' : 'Document Control, Quality & HSE'], ['#countries', locale === 'ar' ? 'الدول' : 'Countries'], ['gcc', locale === 'ar' ? 'الإمارات العربية المتحدة' : 'United Arab Emirates'], ['egypt', locale === 'ar' ? 'مصر' : 'Egypt'], ['middle-east', locale === 'ar' ? 'الشرق الأوسط' : 'Middle East'], ['saudi', locale === 'ar' ? 'المملكة العربية السعودية' : 'Saudi Arabia']]],
    ['solutions', t.solutions, workflowIds.map(id => [`workflow.${id}`, workflowDetails[id][locale].short])],
    ['pricing', t.pricing, []],
    ['implementation', t.implementation, [['implementation', t.implementation], ['data-migration', locale === 'ar' ? 'الانتقال من Excel' : 'Move from Excel'], ['demo', t.demo], ['contact', t.contact]]],
    ['resources', t.resources, [['resources', t.allResources], ['article.tender-to-project-handover', pageById(`${locale}.article.tender-to-project-handover`).title], ['article.construction-budget-commitment-actual-forecast', pageById(`${locale}.article.construction-budget-commitment-actual-forecast`).title]]],
  ];
  return <header className="site-header" ref={header} onKeyDown={event => { if (event.key === 'Escape' && !open && mobile) { setMobile(false);header.current?.querySelector('.mobile-toggle')?.focus(); } }}><Brand locale={locale}/>
    <nav id="primary-navigation" className={`primary-nav${mobile ? ' is-open' : ''}`} aria-label={locale === 'ar' ? 'التصفح الرئيسي' : 'Main navigation'}>
      {groups.map(([key, label, links]) => links.length === 0 ? <a className="nav-standalone" href={pathFor(locale, key)} aria-current={page.key === key ? 'page' : undefined} key={key}>{label}</a> : <div className="nav-group" key={key}
        onPointerEnter={event => { if (event.pointerType === 'mouse' && window.matchMedia('(min-width:1101px) and (any-hover:hover)').matches) setOpen(key); }}
        onPointerLeave={event => { if (event.pointerType === 'mouse' && !event.currentTarget.contains(document.activeElement)) setOpen(current => current === key ? null : current); }}
        onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(current => current === key ? null : current); }}
        onKeyDown={event => { if (event.key === 'Escape') { setOpen(null);event.currentTarget.querySelector('button')?.focus(); } }}>
        <div className="nav-pair"><a href={pathFor(locale, key)} aria-current={page.key === key ? 'page' : undefined}>{label}</a><button className="nav-disclosure" aria-expanded={open === key} aria-controls={`nav-${key}`} aria-label={locale === 'ar' ? `روابط ${label}` : `${label} links`} onClick={() => setOpen(open === key ? null : key)}><CaretDownIcon size={12}/></button></div>
        <div className="nav-dropdown" id={`nav-${key}`} hidden={open !== key}>{links.map(([target, text]) => target.startsWith('#') ? <p className="nav-heading" key={target}>{text}</p> : <a href={pathFor(locale, target)} key={target} aria-current={page.key === target ? 'page' : undefined}>{text}<Arrow size={15}/></a>)}</div>
      </div>)}<a className="mobile-contact mobile-partner" href={pathFor(locale, 'partners')}>{locale === 'ar' ? 'كن شريكاً' : 'Become a partner'}</a><a className="mobile-contact" href={pathFor(locale, 'contact')}>{t.contact}</a><a className="mobile-contact" href={SIGN_IN_HREFS.portal}>{t.signIn}</a>
    </nav>
    <div className="header-actions"><a className="language-link" href={alternateFor(page).path} hrefLang={locale === 'ar' ? 'en' : 'ar'} aria-label={locale === 'ar' ? 'Read this page in English' : 'اقرأ هذه الصفحة بالعربية'}><GlobeIcon size={17}/><span>{locale === 'ar' ? 'English' : 'English / العربية'}</span></a><a className="sign-in" href={SIGN_IN_HREFS.portal}>{t.signIn}</a><a className="button header-demo" href={pathFor(locale, 'demo')+'#enquiry-form'}>{locale === 'ar' ? 'اطلب عرضاً توضيحياً' : 'DEMO request'}</a><a className="button header-partner" href={pathFor(locale, 'partners')} aria-current={page.key === 'partners' ? 'page' : undefined}>{locale === 'ar' ? 'كن شريكاً' : 'Become a partner'}</a><button className="mobile-toggle" aria-controls="primary-navigation" aria-expanded={mobile} aria-label={mobile ? t.closeMenu : t.openMenu} onClick={() => { setMobile(!mobile);setOpen(null); }}>{mobile ? <XIcon size={25}/> : <ListIcon size={25}/>}</button></div>
  </header>;
}

// Screenshots by name (src/screens.js): 1x/2x srcset with the Arabic twin on Arabic pages.
function ProductFigure({ file: name, label, locale, className = '', fullSize = true, eager = false, sizes }) {
  const t = copy[locale];
  return <figure className={`product-figure ${className}`}><img {...screenImage(name, locale, sizes)} loading={eager ? 'eager' : 'lazy'} decoding="async" alt={label}/><figcaption><span>{t.demoData}</span>{fullSize && <a href={fullScreen(name, locale)} target="_blank" rel="noopener noreferrer">{t.viewFull}<ArrowUpRightIcon size={13}/></a>}</figcaption></figure>;
}

function ResourceCards({ locale, slugs, all = false }) {
  const selected = slugs ? slugs.map(slug => pageById(`${locale}.article.${slug}`)) : ROUTES.filter(route => route.locale === locale && route.kind === 'article'), t = copy[locale];
  return <div className={`resource-grid${all ? ' resource-grid-all' : ''}`}>{selected.map(route => {
    const {file, width, height, alt} = guideCovers[route.key];
    return <article className="resource-card" key={route.id}><a className="resource-image" href={route.path}><img src={`/assets/${file}`} width={width} height={height} alt={alt[locale]} loading="lazy" decoding="async"/></a><div><p className="eyebrow">{t.guideLabel}</p><h3><a href={route.path}>{route.title}</a></h3><p>{route.description}</p><TextLink href={route.path}>{t.readGuide}</TextLink></div></article>;
  })}</div>;
}

function Cta({ locale, workflow, pageKey }) {
  const t = copy[locale];
  const message = (workflow ? workflowCallsToAction[workflow] : pageCallsToAction[pageKey])?.[locale];
  const href = workflow ? demoHref(locale, workflow) : message ? pathFor(locale, message.target) + (message.query || '') : demoHref(locale);
  return <><section className="cta-band"><div className="container cta-inner"><div><p className="eyebrow">{message?.label || t.ctaLabel}</p><h2>{message?.title || t.ctaTitle}</h2><p>{message?.body || t.ctaText}</p></div><ButtonLink href={href} light>{message?.action || t.demo}</ButtonLink></div></section></>;
}

function Home({page,t}) {
  return <RebuiltHome page={page} t={t} components={{ButtonLink,TextLink}}/>;
}

function Breadcrumbs({ page, t }) {
  const parent = page.kind === 'article' ? 'resources' : page.kind === 'workflow' ? 'solutions' : page.kind === 'partner-agreement' ? 'partners' : null;
  return <nav className="breadcrumbs" aria-label={page.locale === 'ar' ? 'مسار التصفح' : 'Breadcrumb'}><a href={pathFor(page.locale, 'home')}>{t.home}</a>{parent && <><span>/</span><a href={pathFor(page.locale, parent)}>{t[parent]}</a></>}<span>/</span><span aria-current="page">{page.title}</span></nav>;
}
function PageIntro({ page, t, label, title = page.title, intro = page.description, children }) {
  return <header className="page-intro container"><Breadcrumbs page={page} t={t}/><p className="eyebrow">{label || t.platformLabel}</p><h1>{title}</h1><p className="page-intro-text">{intro}</p>{children}</header>;
}

function WorkflowPage({ page, t }) {
  const locale = page.locale, story = workflowDetails[page.workflowId][locale], workflow = page.workflow;
  const plant = page.workflowId === 'procurement-site-operations';
  return <><PageIntro page={page} t={t} label={t.workflowLabel} title={story.summary} intro={story.intro}>{plant
    ? <div className="hero-actions"><ButtonLink href={demoHref(locale, page.workflowId)}>{t.demo}</ButtonLink><TextLink href="#material-lifecycle">{locale === 'ar' ? 'دورة حياة المواد' : 'Material lifecycle'}</TextLink></div>
    : <ButtonLink href={demoHref(locale, page.workflowId)}>{t.demo}</ButtonLink>}</PageIntro>
    <section className="process-section"><div className="container"><p className="eyebrow">{t.connected}</p><h2>{story.heading}</h2><ol className="process-steps">{story.steps.map((step, index) => <li key={step}><span className="step-number">{String(index + 1).padStart(2, '0')}</span><h3>{step}</h3>{index < story.steps.length - 1 && <Arrow/>}</li>)}</ol></div></section>
    <section className="container capability-section"><div><p className="eyebrow">{t.capabilities}</p><h2>{workflow.value}</h2><p><strong>{t.buyerLabel}</strong> {workflow.buyer}</p></div><ul className="capability-list">{workflow.capabilities.map(text => <li key={text}><CheckCircleIcon size={24}/><span>{text}</span></li>)}</ul></section>
    <section className="evidence-section" id="product-evidence"><div className="container"><div className="section-heading"><div><p className="eyebrow">{t.platform}</p><h2>{t.evidence}</h2><p>{t.evidenceIntro}</p></div></div><div className="workflow-snapshots">{evidence[page.workflowId].map(([file, en, ar]) => <div className="snapshot" key={file}><h3>{locale === 'ar' ? ar : en}</h3><ProductFigure file={file} label={locale === 'ar' ? ar : en} locale={locale}/></div>)}</div></div></section>
    <OutcomeExample locale={locale} id={page.workflowId}/>{plant && <MaterialLifecycleSection locale={locale}/>}<section className="container related-section"><div className="section-heading"><h2>{t.relatedGuides}</h2><TextLink href={pathFor(locale, 'resources')}>{t.allResources}</TextLink></div><ResourceCards locale={locale} slugs={workflow.articleSlugs}/></section>
    <section className="container connected-pages"><h2>{t.relatedWorkflows}</h2><div>{workflow.secondaryWorkflows.map(id => <TextLink key={id} href={pathFor(locale, `workflow.${id}`)}>{workflowDetails[id][locale].short}</TextLink>)}</div></section><Cta locale={locale} workflow={page.workflowId}/></>;
}

function PlatformPage({ page, t }) {
  const locale = page.locale;
  return <>
    <PageIntro page={page} t={t} title={t.platformTitle} intro={t.platformIntro}>
      <div className="hero-actions"><ButtonLink href={pathFor(locale, 'tour')}>{locale === 'ar' ? 'ابدأ جولة المنتج' : 'Take the product tour'}</ButtonLink><TextLink href={`/downloads/jakh-cost-report-${locale}.html`}>{locale === 'ar' ? 'افتح نموذج تقرير التكلفة' : 'Open the sample cost report'}</TextLink></div>
    </PageIntro>
    <section className="container platform-screenshot"><ProductFigure file="portfolio" label={locale === 'ar' ? 'لوحة المشروع التجريبي تعرض الميزانية والتكاليف المرحلة والتكلفة النهائية المتوقعة' : 'Fictional project dashboard showing the budget, posted costs and forecast final cost'} locale={locale} eager/></section>
    <PlatformHub locale={locale}/>
    <Ecosystem locale={locale}/><ProductPreview locale={locale}/><PlatformModules locale={locale} Figure={ProductFigure}/>
    <section className="tools-section" id="designer"><div className="container tools-inner"><div><p className="eyebrow">{locale === 'ar' ? 'النماذج والتقارير والمتابعة' : 'FORMS, REPORTS AND FOLLOW-UP'}</p><h2>{t.toolsTitle}</h2><p>{t.toolsText}</p><ul className="tools-examples">{t.toolsItems.map(item => <li key={item}>{item}</li>)}</ul><p className="example-note">{t.toolsNote}</p></div><ProductFigure file="report-builder" label={locale === 'ar' ? 'اختيار أعمدة التقرير وعوامل التصفية في منشئ التقارير في JAKH' : 'Choosing report columns and filters in the JAKH Report Builder'} locale={locale}/></div></section>
    <KnowledgeSection locale={locale}/>
    <CompaniesSection locale={locale}/>
    <AiSection locale={locale}/>
    <section className="container language-section"><GlobeIcon size={38}/><div><h2>{t.languagesTitle}</h2><p>{t.languagesText}</p><TextLink href={alternateFor(page).path}>{locale === 'ar' ? 'اقرأ هذه الصفحة بالإنجليزية · English' : 'Read this page in Arabic · العربية'}</TextLink></div></section>
    <Cta locale={locale} pageKey="platform"/>
  </>;
}

function SolutionsPage({ page, t }) {
  return <><PageIntro page={page} t={t} label={t.workflowLabel} title={page.locale === 'ar' ? 'خمسة مسارات عمل مترابطة، من المناقصة إلى الحساب الختامي.' : 'Five connected workflows, from tender to final account.'}/><section className="container solutions-directory">{workflowIds.map((id, index) => { const story = workflowDetails[id][page.locale], Icon = workflowIcons[index];return <article key={id}><Icon size={34}/><div><h2><a href={pathFor(page.locale, `workflow.${id}`)}>{story.short}</a></h2><p>{story.intro}</p></div><TextLink href={pathFor(page.locale, `workflow.${id}`)}>{page.locale === 'ar' ? 'استكشف مسار العمل' : 'Explore workflow'}</TextLink></article>; })}</section><Cta locale={page.locale} pageKey="solutions"/></>;
}

function ImplementationPage({ page, t }) {
  return <><PageIntro page={page} t={t} label={t.implementationLabel} title={t.implementationTitle} intro={t.implementationIntro}/><section className="container implementation-layout"><ol className="implementation-steps">{implementationSteps[page.locale].map(([title, text], index) => <li key={title}><span className="step-number">{String(index + 1).padStart(2, '0')}</span><div><h2>{title}</h2><p>{text}</p></div></li>)}</ol><aside className="implementation-aside"><img src="/assets/resource-planning.webp" alt={page.locale === 'ar' ? 'خوذة ومخططات هندسية لمراجعة خطة التنفيذ' : 'Safety helmet and construction drawings for implementation planning'} width="700" height="500" loading="lazy"/><h2>{t.discuss}</h2><p>{t.implementationNote}</p><ButtonLink href={demoHref(page.locale)}>{t.demo}</ButtonLink><TextLink href={pathFor(page.locale, 'data-migration')}>{page.locale === 'ar' ? 'كيف تنقل بياناتك من Excel' : 'How to move your data from Excel'}</TextLink></aside></section><PracticalImplementation locale={page.locale}/><Cta locale={page.locale} pageKey="implementation"/></>;
}
function ResourcesPage({ page, t }) {
  return <><PageIntro page={page} t={t} label={t.resources} title={t.resourcesTitle} intro={t.resourcesIntro}/><section className="container resources-library"><h2 className="visually-hidden">{page.locale === 'ar' ? 'جميع الأدلة' : 'All guides'}</h2><ResourceCards locale={page.locale} all/></section><ResourceSignup locale={page.locale}/><Cta locale={page.locale} pageKey="resources"/></>;
}

function InlineText({ text }) {
  const pieces = [];let last = 0;
  for (const match of String(text).matchAll(/\[([^\]]+)\]\((https:\/\/[^\s)]+)\)/g)) { pieces.push(text.slice(last, match.index));const href = safeArticleLink(match[2]);pieces.push(href ? <a href={href} key={`${match.index}-${href}`}>{match[1]}</a> : match[1]);last = match.index + match[0].length; }
  pieces.push(text.slice(last));return <>{pieces}</>;
}
function ArticlePage({ page, t }) {
  const { article, locale } = page, date = /^\d{4}-\d{2}-\d{2}$/.test(article.datePublished || '') ? article.datePublished : null;
  return <><header className="container article-header"><Breadcrumbs page={page} t={t}/><div className="article-meta"><span>{t.articleBrand}</span><span>{article.readingMinutes} {t.minutes}</span>{date && <time dateTime={date}>{t.published} {date}</time>}</div><h1>{article.title}</h1><p className="article-lead">{article.lead}</p></header><div className="container article-layout"><aside className="article-sidebar"><nav aria-label={t.contents}><p className="eyebrow">{t.contents}</p>{article.sections.map((section, index) => <a key={section.heading} href={`#section-${index + 1}`}>{section.heading}</a>)}</nav><div className="article-aside-cta"><p>{t.relatedSolution}</p><h2>{page.workflow.title}</h2><TextLink href={pathFor(locale, `workflow.${article.relatedWorkflow}`)}>{locale === 'ar' ? 'استكشف الحل' : 'Explore the solution'}</TextLink></div></aside><article className="article-body">{article.sections.map((section, index) => <section id={`section-${index + 1}`} key={section.heading}><h2>{section.heading}</h2>{section.paragraphs?.map(text => <p key={text}><InlineText text={text}/></p>)}{section.bullets && <ul className="article-checklist">{section.bullets.map(text => <li key={text}><CheckCircleIcon size={21}/><span><InlineText text={text}/></span></li>)}</ul>}</section>)}{article.sourceLinks.length > 0 && <section className="article-sources"><h2>{t.sources}</h2><ul>{article.sourceLinks.map(source => <li key={source.url}><a href={safeArticleLink(source.url) || undefined}>{source.title}<ArrowUpRightIcon size={14}/></a></li>)}</ul></section>}<p className="article-note">{t.articleNote}</p><div className="article-end"><h2>{t.relatedSolution}</h2><p>{page.workflow.value}</p><div className="article-end-links"><TextLink href={pathFor(locale,'tour')}>{locale==='ar'?'ابدأ جولة المنتج':'Take the product tour'}</TextLink><TextLink href={pathFor(locale,'implementation')}>{locale==='ar'?'راجع إجراءات تنفيذ النظام':'Review the implementation process'}</TextLink><TextLink href={pathFor(locale,'pricing')}>{locale==='ar'?'اطّلع على الأسعار والاستضافة':'See pricing and hosting'}</TextLink></div><ButtonLink href={demoHref(locale, article.relatedWorkflow)}>{t.demo}</ButtonLink></div></article></div><section className="container related-section"><div className="section-heading"><h2>{t.relatedGuides}</h2><TextLink href={pathFor(locale, 'resources')}>{t.allResources}</TextLink></div><ResourceCards locale={locale} slugs={ROUTES.filter(route => route.locale === locale && route.kind === 'article' && route.articleSlug !== article.slug).sort((a, b) => (b.article?.relatedWorkflow === article.relatedWorkflow) - (a.article?.relatedWorkflow === article.relatedWorkflow)).slice(0, 2).map(route => route.articleSlug)}/></section></>;
}

function EnquiryPage({page,t}) {
  const contact = page.kind === 'contact-form';
  return <><PageIntro page={page} t={t} label={contact?t.contact:t.demo} title={contact?t.contactTitle:t.demoTitle} intro={contact?t.contactIntro:t.demoIntro}/><EnquiryExperience page={page}/>{!contact&&<DemoOffer locale={page.locale}/>}</>;
}

function Footer({ page, t }) {
 const locale=page.locale;
 const extra = locale==='ar' ? {about:'عن JAKH',partners:'برنامج الشركاء',roles:'لكل دور',pricing:'الأسعار',tour:'جولة المنتج',gcc:'متطلبات الإمارات',privacy:'الخصوصية',terms:'شروط الموقع',portals:'البوابات','plant-equipment':'الآليات والمعدات','quality-documents':'الجودة والمستندات','data-migration':'الانتقال من Excel'} : {about:'About JAKH',partners:'Partner programme',roles:'For every role',pricing:'Pricing',tour:'Product tour',gcc:'UAE requirements',privacy:'Privacy',terms:'Website terms',portals:'Portals','plant-equipment':'Plant & equipment','quality-documents':'Quality & documents','data-migration':'Move from Excel'};
 return <footer className="site-footer container"><div className="footer-top"><Brand locale={locale}/><p>{locale==='ar'?'نظام ERP واحد للمقاولين في الإمارات والسعودية، من جدول الكميات إلى الحساب الختامي.':'One ERP for contractors in the UAE and Saudi Arabia, from BOQ to final account.'}</p><a className="footer-language" href={alternateFor(page).path}><GlobeIcon size={16}/>{locale==='ar'?'English':'العربية'}</a></div><p className="footer-offer"><a href={pathFor(locale,'pricing')}><PriceRange locale={locale}/> · {locale==='ar'?'جميع التطبيقات مشمولة':'All apps included'}</a></p><nav aria-label={locale==='ar'?'روابط التذييل':'Footer navigation'}>{['about','partners','privacy','terms'].map(key=><a href={pathFor(locale,key)} key={key}>{extra[key]||t[key]}</a>)}</nav><div className="footer-bottom"><p>© 2026 JAKH Enterprises. {locale==='ar'?'جميع الحقوق محفوظة.':'All rights reserved.'}</p><p>{locale==='ar'?'الرد على الاستفسارات خلال يوم واحد.':'Enquiries answered within one day.'}</p><span className="footer-sign-in"><a href={SIGN_IN_HREFS.ops}>{locale==='ar'?'تسجيل دخول OPS':'OPS sign in'}</a><a href={SIGN_IN_HREFS.demo}>{locale==='ar'?'تسجيل دخول DEMO':'DEMO sign in'}</a></span></div></footer>;
}

export function App({ initialPage }) {
  const page = initialPage;if (!page || !copy[page.locale]) throw new Error('A canonical page with per-route content is required.');
  const t = copy[page.locale];let content;
  switch (page.kind) {
    case 'tour': content = <><PageIntro page={page} t={t} label={page.locale==='ar'?'جولة المنتج':'PRODUCT TOUR'} title={page.locale==='ar'?'تصفّح شاشات JAKH الحقيقية، مرحلة بمرحلة.':'Click through real JAKH screens, stage by stage.'}/><ProductTour locale={page.locale}/><Cta locale={page.locale} pageKey="tour"/></>;break;
    case 'regional': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'متطلبات الإمارات' : 'UAE REQUIREMENTS'} title={buyerContent[page.locale].regional.title} intro={buyerContent[page.locale].regional.intro}/><RegionalContent locale={page.locale}/><Cta locale={page.locale} pageKey="regional"/></>;break;
    case 'people': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'الموظفون والموارد البشرية والرواتب' : 'PEOPLE, HR AND PAYROLL'} title={page.locale === 'ar' ? 'موظفوك ورواتبهم في النظام نفسه الذي يضم مشاريعك.' : 'Your people and payroll in the same system as your projects.'} intro={page.locale === 'ar' ? 'العقود والإجازات والمصروفات والرواتب وملف الرواتب لنظام حماية الأجور وفق الممارسات المعمول بها في الإمارات، بالعربية والإنجليزية.' : 'Contracts, leave, expenses, payroll and the WPS salary file follow UAE practice, in English and Arabic.'}><div className="hero-actions"><ButtonLink href={demoHref(page.locale)}>{t.demo}</ButtonLink><TextLink href={pathFor(page.locale, 'roles') + '#people'}>{page.locale === 'ar' ? 'اطّلع على الأدوار والصلاحيات' : 'See roles and access'}</TextLink></div></PageIntro><PeopleSection locale={page.locale}/><Cta locale={page.locale} pageKey="people"/></>;break;
    case 'ai': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'الذكاء الاصطناعي ضمن صلاحياتك' : 'AI, WITHIN YOUR PERMISSIONS'} title={page.locale === 'ar' ? 'استخدم مساعد الذكاء الاصطناعي مع JAKH دون أن تمنحه المفاتيح.' : 'Use your AI assistant with JAKH, without handing it the keys.'} intro={page.locale === 'ar' ? 'اسأل مساعدك عن مشاريعك، ودعه يُعدّ المسودات، وشغّل فحوص المراجعة في أي شاشة. يبقى القرار لفريقك: الذكاء الاصطناعي يقرأ ويقترح، والأشخاص يعتمدون ويرحّلون ويدفعون.' : 'Ask your assistant about your projects, let it prepare drafts, and run review checks on any screen. Your team stays in charge: AI reads and suggests, while people approve, post and pay.'}><div className="hero-actions"><ButtonLink href={demoHref(page.locale)}>{t.demo}</ButtonLink><TextLink href="#review">{page.locale === 'ar' ? 'اطّلع على فحوص المراجعة' : 'See the review checks'}</TextLink></div></PageIntro><AiPage locale={page.locale}/><Cta locale={page.locale} pageKey="ai"/></>;break;
    case 'egypt': case 'middle-east': {
      const region = buyerContent[page.locale][page.kind];
      content = <><PageIntro page={page} t={t} label={region.label} title={region.title} intro={region.intro}/>
        <RegionalContent locale={page.locale} region={page.kind}/><Cta locale={page.locale} pageKey={page.kind}/></>;
      break;
    }
    case 'saudi': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'المملكة العربية السعودية' : 'SAUDI ARABIA'} title={buyerContent[page.locale].saudi.title} intro={buyerContent[page.locale].saudi.intro}/><RegionalContent locale={page.locale} region="saudi"/><Cta locale={page.locale} pageKey="saudi"/></>;break;
    case 'privacy': case 'terms': content = <><PageIntro page={page} t={t} label={page.kind === 'privacy' ? (page.locale === 'ar' ? 'الخصوصية' : 'PRIVACY') : (page.locale === 'ar' ? 'شروط الموقع' : 'WEBSITE TERMS')} title={buyerContent[page.locale][page.kind].title} intro={buyerContent[page.locale][page.kind].intro}/><LegalContent locale={page.locale} type={page.kind}/></>;break;
    case 'pricing': content = <><PageIntro page={page} t={t} label={t.pricing} title={page.locale === 'ar' ? 'كل التطبيقات. أسعار أقل للفرق الأكبر.' : 'Every app. Lower prices for bigger teams.'}/><PricingContent locale={page.locale}/></>;break;
    case 'about': content = <><PageIntro page={page} t={t} label={t.about} title={page.locale === 'ar' ? 'نظام ERP جديد للمقاولين في الإمارات والسعودية.' : 'A new ERP for contractors in the UAE and Saudi Arabia.'} intro={page.locale === 'ar' ? 'لماذا بنينا JAKH، وأين يقف اليوم، وما سنفعله وما لن نفعله.' : 'Why we built JAKH, where it stands today and what we will and will not do.'}/><AboutContent locale={page.locale}/><Cta locale={page.locale} pageKey="about"/></>;break;
    case 'roles': content = <><PageIntro page={page} t={t} label={page.locale==='ar'?'لكل دور':'FOR EVERY ROLE'} title={page.locale==='ar'?'كل شخص في فريقك يعمل على السجلات نفسها.':'Everyone on your team works from the same records.'}/><RolesContent locale={page.locale}/><Cta locale={page.locale} pageKey="roles"/></>;break;
    case 'portals': case 'data-migration': case 'quality': { const c = CAPABILITY_PAGES[page.key], ar = page.locale === 'ar';
      content = <><PageIntro page={page} t={t} label={c.label[ar ? 1 : 0]} title={c.title[ar ? 1 : 0]} intro={c.intro[ar ? 1 : 0]}><ButtonLink href={demoHref(page.locale, c.demo)}>{t.demo}</ButtonLink></PageIntro><CapabilityContent page={page} labels={t}/><Cta locale={page.locale} pageKey={page.key}/></>;break; }
    case 'plant': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'الآليات والمعدات والأسطول' : 'PLANT, EQUIPMENT AND FLEET'} title={page.locale === 'ar' ? 'الآليات والمعدات والمركبات في النظام نفسه مع مشاريعك.' : 'Plant, equipment and vehicles in the same system as your projects.'} intro={page.description}><ButtonLink href={demoHref(page.locale, 'procurement-site-operations')}>{t.demo}</ButtonLink></PageIntro><PlantPage page={page} labels={t}/><Cta locale={page.locale} pageKey="plant-equipment"/></>;break;
    case 'partners': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'برنامج شركاء الإحالة' : 'REFERRAL PARTNER PROGRAMME'} title={page.locale === 'ar' ? 'عرّفنا بشركة مقاولات، واحصل على عمولة 20% من اشتراكها.' : 'Introduce a contractor. Earn 20% commission on their subscription.'} intro={page.locale === 'ar' ? 'تعرف شركة مقاولات تحتاج إلى نظام ERP أفضل؟ عرّفها بـ JAKH، ونحن نتولى العرض والتنفيذ والدعم. وعندما تشترك وتسدّد قيمة سنتها الأولى، تحصل على عمولتك.' : 'Know a contracting company that needs a better ERP? Introduce them to JAKH and we take care of the demo, the implementation and the support. When they subscribe and pay for their first year, you earn your commission.'}><div className="hero-actions"><ButtonLink href="#apply">{page.locale === 'ar' ? 'قدّم طلب الانضمام' : 'Apply to become a partner'}</ButtonLink><TextLink href="#register">{page.locale === 'ar' ? 'سجّل إحالة' : 'Register a referral'}</TextLink></div><p className="partner-terms-note"><a href="#commission">{page.locale === 'ar' ? 'تُطبّق الشروط والأحكام. اطّلع على تفاصيل العمولة.' : 'Terms and conditions apply. See commission details.'}</a></p></PageIntro><PartnerContent locale={page.locale}/></>;break;
    case 'partner-agreement': content = <><PageIntro page={page} t={t} label={page.locale === 'ar' ? 'برنامج شركاء الإحالة' : 'REFERRAL PARTNER PROGRAMME'} title={page.title} intro={page.locale === 'ar' ? 'شروط واضحة ومختصرة لشركاء الإحالة لدى JAKH: ما نقوم به نحن، وما تقوم به أنت، وكيف تُحتسب عمولتك وتُدفع.' : 'Short, plain terms for JAKH referral partners: what we do, what you do, and how your commission is worked out and paid.'}/><PartnerAgreement locale={page.locale}/></>;break;
    case 'home': content = <Home page={page} t={t}/>;break;
    case 'workflow': content = <WorkflowPage page={page} t={t}/>;break;
    case 'platform': content = <PlatformPage page={page} t={t}/>;break;
    case 'workflow-hub': content = <SolutionsPage page={page} t={t}/>;break;
    case 'implementation': content = <ImplementationPage page={page} t={t}/>;break;
    case 'resource-index': content = <ResourcesPage page={page} t={t}/>;break;
    case 'article': content = <ArticlePage page={page} t={t}/>;break;
    case 'demo-form': case 'contact-form': content = <EnquiryPage page={page} t={t}/>;break;
    default: throw new Error('Unsupported public page kind.');
  }
  return <><a className="skip-link" href="#main">{t.skip}</a><Header page={page} t={t}/><main id="main" className={`page-${page.kind}`} tabIndex={-1}>{content}<WorkflowGuides page={page}/></main>{!['home','demo-form','contact-form','partners','partner-agreement'].includes(page.kind)&&!closesWithDemo(page)&&<FormInvitation locale={page.locale}/>}<Footer page={page} t={t}/><ChatWidget locale={page.locale} pagePath={page.path}/></>;
}

// A page whose closing band already goes to the demo form does not repeat it with the form
// invitation (R15 page review): workflow pages always close with a demo; other pages by their CTA.
const CLOSING_CTA_KEY = { tour: 'tour', roles: 'roles', plant: 'plant-equipment', 'workflow-hub': 'solutions' };
function closesWithDemo(page) {
  if (page.kind === 'workflow') return true;
  const key = CLOSING_CTA_KEY[page.kind] || (['portals', 'data-migration', 'quality'].includes(page.kind) ? page.key : undefined);
  return pageCallsToAction[key]?.en?.target === 'demo';
}
