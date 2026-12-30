import { useEffect, useRef } from 'react';
import { pageById } from '../scripts/site-routes.mjs';
import { WORKFLOW_TOPICS } from './chat-workflows.js';
import { WORKFLOW_GUIDE_STEPS } from './workflow-guide-steps.js';

// One Help page (website R39; owner, 29 December 2026): every guide, by topic, with the same #guide-<id> addresses the
// assistant has always used. The Excel import steps stay on the Move from Excel page, so Help links there.
const topics = WORKFLOW_TOPICS.map(({ id, title, questions }) => ({ id, title,
  guides: questions.filter(item => WORKFLOW_GUIDE_STEPS[item.id]),
  elsewhere: questions.filter(item => !WORKFLOW_GUIDE_STEPS[item.id]) }));

/** An address saved before R39 (a sales page plus #guide-<id>) opens the same guide on the Help page. */
export function forwardOldGuideLink(page, browser = window) {
  const id = browser.location.hash.slice(1);
  if (page.kind === 'help' || !topics.some(topic => topic.guides.some(guide => `guide-${guide.id}` === id))) return;
  browser.location.replace(`${pageById(`${page.locale}.help`).path}#${id}`);
}

export function HelpContent({ locale }) {
  const content = useRef(null), language = locale === 'ar' ? 1 : 0;

  useEffect(() => {
    function revealTarget() {
      const target = document.getElementById(window.location.hash.slice(1));
      if (target && content.current?.contains(target) && target instanceof HTMLDetailsElement) {
        target.open = true;
        target.scrollIntoView();
      }
    }
    revealTarget();
    window.addEventListener('hashchange', revealTarget);
    return () => window.removeEventListener('hashchange', revealTarget);
  }, []);

  return <div className="container help-content" ref={content}>
    <nav className="help-topics" aria-label={language ? 'مواضيع المساعدة' : 'Help topics'}><ul>{topics.map(({ id, title }) => <li key={id}><a href={`#${id}`}>{title[language]}</a></li>)}</ul></nav>
    {topics.map(({ id, title, guides, elsewhere }) => <section className="workflow-guides" id={id} aria-labelledby={`${id}-title`} key={id}>
      <h2 id={`${id}-title`}>{title[language]}</h2>
      {guides.map(guide => <details className="workflow-guide" id={`guide-${guide.id}`} tabIndex={-1} key={guide.id}>
        <summary><h3>{guide.q[language]}</h3></summary>
        <ol>{WORKFLOW_GUIDE_STEPS[guide.id][language].map(step => <li key={step}>{step}</li>)}</ol>
      </details>)}
      {elsewhere.map(item => <p className="help-elsewhere" key={item.id}><a className="text-link" href={`${pageById(`${locale}.${item.guidePage}`).path}#guide-${item.id}`}>{item.q[language]}</a></p>)}
    </section>)}
  </div>;
}
