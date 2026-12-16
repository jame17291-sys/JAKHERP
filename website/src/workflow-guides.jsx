import { useEffect, useRef } from 'react';
import { WORKFLOW_TOPICS } from './chat-workflows.js';
import { WORKFLOW_GUIDE_STEPS } from './workflow-guide-steps.js';

const guidesByPage = new Map();
for (const { questions } of WORKFLOW_TOPICS) {
  for (const item of questions) {
    const steps = WORKFLOW_GUIDE_STEPS[item.id];
    if (!steps) continue;
    const entries = guidesByPage.get(item.guidePage) ?? [];
    entries.push({ id: item.id, question: item.q, steps });
    guidesByPage.set(item.guidePage, entries);
  }
}

export function WorkflowGuides({ page }) {
  const guides = guidesByPage.get(page.path.slice(4, -1));
  const group = useRef(null);
  const language = page.locale === 'ar' ? 1 : 0;

  useEffect(() => {
    if (!guides) return undefined;
    function revealTarget() {
      const target = document.getElementById(window.location.hash.slice(1));
      if (target && group.current?.contains(target) && target instanceof HTMLDetailsElement) target.open = true;
    }
    revealTarget();
    window.addEventListener('hashchange', revealTarget);
    return () => window.removeEventListener('hashchange', revealTarget);
  }, [guides]);

  if (!guides) return null;
  return <section className="container workflow-guides" aria-labelledby="workflow-guides-heading" ref={group}>
    <h2 id="workflow-guides-heading">{language ? 'أدلة خطوات العمل' : 'Workflow guides'}</h2>
    {guides.map(({ id, question, steps }) => <details className="workflow-guide" id={`guide-${id}`} tabIndex={-1} key={id}>
      <summary><h3>{question[language]}</h3></summary>
      <ol>{steps[language].map(step => <li key={step}>{step}</li>)}</ol>
    </details>)}
  </section>;
}
