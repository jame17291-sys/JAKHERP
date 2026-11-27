import { useState } from 'react';
import { ArrowRightIcon } from '@phosphor-icons/react';
import { pageById } from '../scripts/site-routes.mjs';
import { platformLabels, platformModules } from './platform-content.js';
import './platform-modules.css';

export function PlatformModules({ locale, Figure }) {
  const language = locale === 'ar' ? 'ar' : 'en';
  const labels = platformLabels[language];
  const tourHref = pageById(`${language}.tour`).path;
  const [selected, setSelected] = useState(0);

  // One workflow at a time (22 November 2026): every panel stays in the HTML, collapsed with `hidden`.
  return <div className="platform-modules" id="workflows" lang={language} dir={language === 'ar' ? 'rtl' : 'ltr'}>
    <div className="container platform-module-tabs" role="group" aria-label={language === 'ar' ? 'مسارات العمل' : 'Workflows'}>{platformModules.map((module, index) => <button type="button" key={module.workflowId} aria-pressed={selected === index} aria-controls={`platform-panel-${module.workflowId}`} onClick={() => setSelected(index)}><span aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>{module[language].eyebrow}</button>)}</div>
    {platformModules.map((module, index) => {
      const content = module[language];
      const titleId = `platform-module-${module.workflowId}`;
      const captionId = `${titleId}-caption`;
      const workflowHref = pageById(`${language}.workflow.${module.workflowId}`).path;

      return <section className="platform-module" id={`platform-panel-${module.workflowId}`} aria-labelledby={titleId} key={module.workflowId} hidden={selected !== index}>
        <div className="container platform-module-inner">
          <div className="platform-module-copy">
            <p className="platform-module-eyebrow"><span aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>{content.eyebrow}</p>
            <h2 id={titleId}>{content.title}</h2>
            <p className="platform-module-intro">{content.intro}</p>
            <dl className="platform-module-details">
              <div><dt>{labels.team}</dt><dd>{content.team}</dd></div>
              <div><dt>{labels.output}</dt><dd>{content.output}</dd></div>
              <div><dt>{labels.next}</dt><dd><ul className="platform-module-records">{content.next.map(record => <li key={record}>{record}</li>)}</ul></dd></div>
            </dl>
            <div className="platform-module-links">
              <a className="platform-module-link" href={workflowHref} aria-label={`${labels.explore}: ${content.title}`}>{labels.explore}<ArrowRightIcon className="direction-arrow" size={18} aria-hidden="true"/></a>
              <a className="platform-module-tour-link" href={tourHref}>{labels.tour}</a>
            </div>
          </div>
          <div className="platform-module-media" role="group" aria-describedby={captionId}>
            <Figure file={module.file} label={content.alt} locale={language} className="platform-module-figure" eager={false}/>
            <p className="platform-module-caption" id={captionId}>{content.caption}</p>
          </div>
        </div>
      </section>;
    })}
  </div>;
}
