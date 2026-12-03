import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowCounterClockwiseIcon, CaretLeftIcon, ChatCircleDotsIcon, PaperPlaneRightIcon, XIcon } from '@phosphor-icons/react';
import { answerBlocks, inlineParts } from './chat-format.mjs';
import { FAQ_TOPICS, searchFaq } from './chat-faq.js';

// "Ask JAKH" (owner, 3 December 2026): a free menu of topics and ready answers first. Typing suggests matching
// ready questions, still free and in the browser. Only an explicit click on Ask free AI sends a question to Cloudflare,
// and only when the server has a key (GET /api/chat says available); otherwise the visitor is pointed to the team.
// The conversation stays in this browser tab (sessionStorage); the server keeps nothing.
const STORE = 'jakh-chat-v3';
const MAX_STORED = 40;
const MAX_AI_MESSAGES = 20;

const WORDS = {
  en: {
    open: 'Ask JAKH', title: 'Ask JAKH', close: 'Close', reset: 'Start again',
    noteFree: 'Ready answers from jakh.net. For anything else, the team replies within one day.',
    noteAi: 'Choose a ready answer first. Optional free AI can help with other questions, but may make mistakes.',
    welcome: 'Hello. Choose a topic, or type your question.',
    topics: 'Topics', allTopics: 'All topics', more: 'More in this topic',
    placeholder: 'Type your question', send: 'Send', thinking: 'Writing an answer…',
    readyFor: 'Suggested questions — choose one:',
    matches: 'These ready answers may help:',
    askAi: 'Ask free AI (sends this question to Cloudflare)',
    noMatchFree: 'I don’t have a ready answer for that. The team will gladly answer: [Contact us](/en/contact/) or [DEMO request](/en/demo/). You can also choose a topic below.',
    privacy: 'Please don’t share personal or confidential information.', privacyLink: 'Privacy',
    full: 'This chat is full. Start again to ask the AI more.',
    failed: 'The assistant could not answer just now. Please try again, or use the contact form.',
  },
  ar: {
    open: 'اسأل JAKH', title: 'اسأل JAKH', close: 'إغلاق', reset: 'البدء من جديد',
    noteFree: 'إجابات جاهزة من موقع jakh.net. لأي سؤال آخر يرد الفريق خلال يوم واحد.',
    noteAi: 'اختر إجابة جاهزة أولاً. يمكن للذكاء الاصطناعي المجاني المساعدة في الأسئلة الأخرى، وقد يخطئ.',
    welcome: 'مرحباً. اختر موضوعاً أو اكتب سؤالك.',
    topics: 'المواضيع', allTopics: 'كل المواضيع', more: 'المزيد في هذا الموضوع',
    placeholder: 'اكتب سؤالك', send: 'إرسال', thinking: 'جارٍ كتابة الإجابة…',
    readyFor: 'أسئلة مقترحة — اختر سؤالاً:',
    matches: 'قد تفيدك هذه الإجابات الجاهزة:',
    askAi: 'اسأل الذكاء الاصطناعي المجاني (يُرسل السؤال إلى Cloudflare)',
    noMatchFree: 'ليست لدي إجابة جاهزة عن ذلك. يسعد الفريق بالإجابة: [تواصل معنا](/en/contact/) أو [طلب عرض توضيحي](/en/demo/). ويمكنك أيضاً اختيار موضوع أدناه.',
    privacy: 'يرجى عدم مشاركة معلومات شخصية أو سرية.', privacyLink: 'الخصوصية',
    full: 'اكتملت هذه المحادثة. ابدأ من جديد لسؤال الذكاء الاصطناعي المزيد.',
    failed: 'تعذر على المساعد الإجابة الآن. يرجى المحاولة مرة أخرى أو استخدام نموذج التواصل.',
  },
};

const LANG = { en: 0, ar: 1 };
const BY_ID = new Map(FAQ_TOPICS.flatMap(topic => topic.questions.map(item => [`${topic.id}/${item.id}`, { topic, item }])));
const refOf = ({ topic, item }) => `${topic.id}/${item.id}`;

function Inline({ text, locale }) {
  return inlineParts(text, locale).map((part, index) => part.bold ? <strong key={index}>{part.bold}</strong>
    : part.href ? <a key={index} href={part.href} {...(part.href.startsWith('https://') ? { rel: 'noopener', target: '_blank' } : {})}>{part.link}</a>
    : <span key={index}>{part.text}</span>);
}

function Answer({ text, locale }) {
  return answerBlocks(text).map((block, index) => block.list
    ? (block.ordered ? <ol key={index}>{block.items.map((item, at) => <li key={at}><Inline text={item} locale={locale}/></li>)}</ol>
      : <ul key={index}>{block.items.map((item, at) => <li key={at}><Inline text={item} locale={locale}/></li>)}</ul>)
    : <p key={index}><Inline text={block.text} locale={locale}/></p>);
}

function stored(locale) {
  try {
    const value = JSON.parse(sessionStorage.getItem(`${STORE}-${locale}`) || '[]');
    return Array.isArray(value) ? value.filter(item => item && ['user', 'assistant'].includes(item.role) && typeof item.content === 'string')
      .map(item => ({ role: item.role, content: item.content, ...(item.local ? { local: true } : {}),
        ...(Array.isArray(item.picks) ? { picks: item.picks.filter(ref => BY_ID.has(ref)) } : {}),
        ...(typeof item.askAi === 'string' ? { askAi: item.askAi.slice(0, 1000) } : {}) }))
      .slice(-MAX_STORED) : [];
  } catch {
    return [];
  }
}

export function ChatWidget({ locale, pagePath }) {
  const w = WORDS[locale];
  const at = LANG[locale];
  const [aiAvailable, setAiAvailable] = useState(false);
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [topicId, setTopicId] = useState('');
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const list = useRef(null), input = useRef(null), launcher = useRef(null);

  useEffect(() => { setMessages(stored(locale)); }, []);
  // Ask the server once, when the panel first opens, whether typed questions can go to the AI.
  useEffect(() => {
    if (!open) return undefined;
    let live = true;
    fetch('/api/chat', { headers: { accept: 'application/json' } })
      .then(response => response.ok ? response.json() : { available: false })
      .then(result => { if (live) setAiAvailable(result.available === true); })
      .catch(() => {});
    return () => { live = false; };
  }, [open]);
  useEffect(() => {
    try { sessionStorage.setItem(`${STORE}-${locale}`, JSON.stringify(messages.filter(item => item.content).slice(-MAX_STORED))); } catch { /* private mode: keep it in memory */ }
    if (list.current) {
      const last = list.current.querySelector('.chat-turn:last-of-type');
      list.current.scrollTop = last ? list.current.scrollTop + last.getBoundingClientRect().top - list.current.getBoundingClientRect().top : 0;
    }
  }, [messages, topicId]);
  useEffect(() => {
    if (!open) return undefined;
    input.current?.focus();
    const onKey = event => { if (event.key === 'Escape') { setOpen(false); launcher.current?.focus(); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  const typeahead = useMemo(() => draft.trim().length >= 2 ? searchFaq(draft, 3) : [], [draft]);
  // Only the AI's own exchanges are sent to it (ready answers never leave the browser), which also keeps each request small.
  const aiHistory = messages.filter(item => !item.local && item.content);
  const full = aiHistory.length >= MAX_AI_MESSAGES - 1;
  const topic = FAQ_TOPICS.find(item => item.id === topicId);

  function add(...items) { setMessages(current => [...current, ...items].slice(-MAX_STORED)); }

  function pick(ref) {
    const found = BY_ID.get(ref);
    if (!found || busy) return;
    add({ role: 'user', content: found.item.q[at], local: true }, { role: 'assistant', content: found.item.a[at], local: true });
    setTopicId(found.topic.id); setDraft(''); setError('');
  }

  function submit(text) {
    const question = text.trim().slice(0, 1000);
    if (!question || busy) return;
    const found = searchFaq(question, 3);
    setDraft(''); setError('');
    if (found.length) {   // free first: offer the ready answers before spending anything
      add({ role: 'user', content: question, local: true },
        { role: 'assistant', content: w.matches, local: true, picks: found.map(refOf), ...(aiAvailable && !full ? { askAi: question } : {}) });
    } else {
      add({ role: 'user', content: question, local: true }, { role: 'assistant', content: w.noMatchFree, local: true, ...(aiAvailable && !full ? { askAi: question } : {}) });
    }
  }

  async function askAi(question) {
    if (busy || full) return;
    const history = [...aiHistory, { role: 'user', content: question }];
    const base = messages.filter(item => item.content).map(item => item.askAi === question ? { ...item, askAi: undefined } : item);
    let answer = '';
    const show = () => setMessages([...base, { role: 'user', content: question }, { role: 'assistant', content: answer }]);
    show(); setError(''); setBusy(true);
    try {
      const response = await fetch(`/api/chat?lang=${locale}`, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ messages: history.map(({ role, content }) => ({ role, content })), language: locale, page: pagePath }),
      });
      if (!response.ok || !response.body) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.message || w.failed);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let end;
        while ((end = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, end); buffer = buffer.slice(end + 1);
          if (!line) continue;
          const item = JSON.parse(line);
          if (item.type === 'text') { answer += item.text; show(); }
          if (item.type === 'error') throw new Error(item.message || w.failed);
        }
      }
      if (!answer) throw new Error(w.failed);
    } catch (problem) {
      // Without an answer the question goes back in the box, so nothing typed is lost.
      setMessages(answer ? [...base, { role: 'user', content: question }, { role: 'assistant', content: answer }] : base);
      if (!answer) setDraft(question);
      setAiAvailable(false);
      setMessages([...base, { role: 'user', content: question, local: true }, { role: 'assistant', content: w.noMatchFree, local: true }]);
      setError(w.failed);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  }

  const Picks = ({ refs, label }) => <div className="chat-suggestions" role="group" aria-label={label}>
    {refs.map(ref => BY_ID.get(ref)).filter(Boolean).map(found => <button type="button" key={refOf(found)} onClick={() => pick(refOf(found))} disabled={busy}>{found.item.q[at]}</button>)}
  </div>;

  return <div className="chat" dir={locale === 'ar' ? 'rtl' : 'ltr'}>
    {open && <section className="chat-panel" role="dialog" aria-modal="false" aria-labelledby="chat-title">
      <header className="chat-head">
        <div><h2 id="chat-title">{w.title}</h2><p>{aiAvailable ? w.noteAi : w.noteFree}</p></div>
        <div className="chat-head-actions">
          {messages.length > 0 && <button type="button" className="chat-icon" onClick={() => { setMessages([]); setTopicId(''); setError(''); }} aria-label={w.reset} title={w.reset} disabled={busy}><ArrowCounterClockwiseIcon size={18}/></button>}
          <button type="button" className="chat-icon" onClick={() => { setOpen(false); launcher.current?.focus(); }} aria-label={w.close} title={w.close}><XIcon size={18}/></button>
        </div>
      </header>
      <div className="chat-messages" ref={list} aria-live="polite" aria-busy={busy}>
        <div className="chat-message chat-assistant"><p>{w.welcome}</p></div>
        {messages.map((message, index) => <div key={index} className="chat-turn">
          <div className={`chat-message chat-${message.role}`} dir="auto">
            {message.role === 'user' ? <p>{message.content}</p> : message.content ? <Answer text={message.content} locale={locale}/> : <p className="chat-thinking">{w.thinking}</p>}
          </div>
          {index === messages.length - 1 && <>
            {message.picks?.length > 0 && <Picks refs={message.picks} label={w.matches}/>}
            {message.askAi && aiAvailable && !full && <button type="button" className="chat-ask-ai" onClick={() => askAi(message.askAi)} disabled={busy}>{w.askAi}</button>}
          </>}
        </div>)}
        {error && <p className="chat-error" role="alert">{error}</p>}
        {full && aiAvailable && <p className="chat-error">{w.full}</p>}
        {!busy && <nav className="chat-menu" aria-label={w.topics}>
          {topic ? <>
            <p className="chat-menu-title">{messages.length ? w.more : topic.title[at]}</p>
            <Picks refs={topic.questions.map(item => `${topic.id}/${item.id}`)} label={topic.title[at]}/>
            <button type="button" className="chat-back" onClick={() => setTopicId('')}><CaretLeftIcon size={14} mirrored={locale === 'ar'}/>{w.allTopics}</button>
          </> : <>
            <p className="chat-menu-title">{w.topics}</p>
            <div className="chat-topics">{FAQ_TOPICS.map(item => <button type="button" key={item.id} onClick={() => setTopicId(item.id)}>{item.title[at]}</button>)}</div>
          </>}
        </nav>}
      </div>
      {typeahead.length > 0 && <div className="chat-typeahead">
        <p className="chat-menu-title">{w.readyFor}</p>
        <Picks refs={typeahead.map(refOf)} label={w.readyFor}/>
      </div>}
      <form className="chat-form" onSubmit={event => { event.preventDefault(); submit(draft); }}>
        <label className="visually-hidden" htmlFor="chat-input">{w.placeholder}</label>
        <textarea id="chat-input" ref={input} rows={2} maxLength={1000} value={draft} placeholder={w.placeholder}
          onChange={event => setDraft(event.target.value)}
          onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); submit(draft); } }}/>
        <button type="submit" className="chat-send" disabled={busy || !draft.trim()} aria-label={w.send} title={w.send}><PaperPlaneRightIcon size={20} mirrored={locale === 'ar'}/></button>
      </form>
      <p className="chat-privacy">{w.privacy} <a href={`/${locale}/privacy/`}>{w.privacyLink}</a></p>
    </section>}
    {!open && <button type="button" className="chat-launcher" ref={launcher} onClick={() => setOpen(true)} aria-haspopup="dialog"><ChatCircleDotsIcon size={22} weight="fill"/><span>{w.open}</span></button>}
  </div>;
}
