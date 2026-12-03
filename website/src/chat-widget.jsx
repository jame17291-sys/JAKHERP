import { useEffect, useRef, useState } from 'react';
import { ArrowCounterClockwiseIcon, ChatCircleDotsIcon, PaperPlaneRightIcon, XIcon } from '@phosphor-icons/react';
import { answerBlocks, inlineParts } from './chat-format.mjs';

// The website assistant (owner, 3 December 2026). The button appears only when the server says the
// assistant is available, so a site without its key shows nothing. The conversation stays in this
// browser tab (sessionStorage) and is sent with each question; the server keeps nothing.
const STORE = 'jakh-chat-v1';
const MAX_MESSAGES = 20;

const WORDS = {
  en: {
    open: 'Ask JAKH', title: 'JAKH assistant', close: 'Close the assistant', reset: 'New chat',
    note: 'AI answers from jakh.net and the JAKH documentation. They can contain mistakes; the team confirms anything important.',
    welcome: 'Hello. Ask me anything about JAKH ERP: features, prices, implementation, Arabic and English, or the partner programme.',
    placeholder: 'Type your question', send: 'Send', thinking: 'Writing an answer…',
    privacy: 'Please don’t share personal or confidential information.', privacyLink: 'Privacy',
    full: 'This chat is full. Start a new chat to ask more.',
    failed: 'The assistant could not answer just now. Please try again, or use the contact form.',
    suggestions: ['What does JAKH cost?', 'How do progress certificates and retention work?', 'Does it handle payroll and WPS?', 'How does the referral partner programme work?'],
  },
  ar: {
    open: 'اسأل JAKH', title: 'مساعد JAKH', close: 'إغلاق المساعد', reset: 'محادثة جديدة',
    note: 'إجابات بالذكاء الاصطناعي من موقع jakh.net ووثائق JAKH. قد تحتوي على أخطاء، ويؤكد الفريق كل ما هو مهم.',
    welcome: 'مرحباً. اسألني أي شيء عن JAKH ERP: المزايا والأسعار والتطبيق والعربية والإنجليزية وبرنامج الشركاء.',
    placeholder: 'اكتب سؤالك', send: 'إرسال', thinking: 'جارٍ كتابة الإجابة…',
    privacy: 'يرجى عدم مشاركة معلومات شخصية أو سرية.', privacyLink: 'الخصوصية',
    full: 'اكتملت هذه المحادثة. ابدأ محادثة جديدة لطرح المزيد.',
    failed: 'تعذر على المساعد الإجابة الآن. يرجى المحاولة مرة أخرى أو استخدام نموذج التواصل.',
    suggestions: ['كم تكلفة JAKH؟', 'كيف تعمل شهادات الإنجاز والمحتجزات؟', 'هل يشمل الرواتب ونظام حماية الأجور؟', 'كيف يعمل برنامج الشركاء بالإحالة؟'],
  },
};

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

function stored() {
  try {
    const value = JSON.parse(sessionStorage.getItem(STORE) || '[]');
    return Array.isArray(value) ? value.filter(item => item && ['user', 'assistant'].includes(item.role) && typeof item.content === 'string').slice(-MAX_MESSAGES) : [];
  } catch {
    return [];
  }
}

export function ChatWidget({ locale, pagePath }) {
  const w = WORDS[locale];
  const [available, setAvailable] = useState(false);
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const list = useRef(null), input = useRef(null), launcher = useRef(null);

  useEffect(() => {
    let live = true;
    setMessages(stored());
    fetch('/api/chat', { headers: { accept: 'application/json' } })
      .then(response => response.ok ? response.json() : { available: false })
      .then(result => { if (live) setAvailable(result.available === true); })
      .catch(() => {});
    return () => { live = false; };
  }, []);
  useEffect(() => {
    try { sessionStorage.setItem(STORE, JSON.stringify(messages.filter(item => item.content))); } catch { /* private mode: keep it in memory */ }
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [messages]);
  useEffect(() => {
    if (!open) return undefined;
    input.current?.focus();
    const onKey = event => { if (event.key === 'Escape') { setOpen(false); launcher.current?.focus(); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  if (!available) return null;
  const full = messages.length >= MAX_MESSAGES - 1;

  async function ask(text) {
    const question = text.trim().slice(0, 1000);
    if (!question || busy || full) return;
    const history = [...messages.filter(item => item.content), { role: 'user', content: question }];
    setMessages([...history, { role: 'assistant', content: '' }]);
    setDraft(''); setError(''); setBusy(true);
    let answer = '';
    const show = () => setMessages([...history, { role: 'assistant', content: answer }]);
    try {
      const response = await fetch(`/api/chat?lang=${locale}`, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ messages: history, language: locale, page: pagePath }),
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
      // The question goes back in the box, so nothing typed is lost.
      setMessages(answer ? [...history, { role: 'assistant', content: answer }] : messages.filter(item => item.content));
      if (!answer) setDraft(question);
      setError(problem instanceof Error && problem.message && !/fetch|network|JSON/i.test(problem.message) ? problem.message : w.failed);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  }

  return <div className="chat" dir={locale === 'ar' ? 'rtl' : 'ltr'}>
    {open && <section className="chat-panel" role="dialog" aria-modal="false" aria-labelledby="chat-title">
      <header className="chat-head">
        <div><h2 id="chat-title">{w.title}</h2><p>{w.note}</p></div>
        <div className="chat-head-actions">
          {messages.length > 0 && <button type="button" className="chat-icon" onClick={() => { setMessages([]); setError(''); }} aria-label={w.reset} title={w.reset} disabled={busy}><ArrowCounterClockwiseIcon size={18}/></button>}
          <button type="button" className="chat-icon" onClick={() => { setOpen(false); launcher.current?.focus(); }} aria-label={w.close} title={w.close}><XIcon size={18}/></button>
        </div>
      </header>
      <div className="chat-messages" ref={list} aria-live="polite" aria-busy={busy}>
        <div className="chat-message chat-assistant"><p>{w.welcome}</p></div>
        {messages.length === 0 && <div className="chat-suggestions">{w.suggestions.map(text => <button type="button" key={text} onClick={() => ask(text)}>{text}</button>)}</div>}
        {messages.map((message, index) => <div key={index} className={`chat-message chat-${message.role}`} dir="auto">
          {message.role === 'user' ? <p>{message.content}</p> : message.content ? <Answer text={message.content} locale={locale}/> : <p className="chat-thinking">{w.thinking}</p>}
        </div>)}
        {error && <p className="chat-error" role="alert">{error}</p>}
        {full && <p className="chat-error">{w.full}</p>}
      </div>
      <form className="chat-form" onSubmit={event => { event.preventDefault(); ask(draft); }}>
        <label className="visually-hidden" htmlFor="chat-input">{w.placeholder}</label>
        <textarea id="chat-input" ref={input} rows={2} maxLength={1000} value={draft} placeholder={w.placeholder} disabled={full}
          onChange={event => setDraft(event.target.value)}
          onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); ask(draft); } }}/>
        <button type="submit" className="chat-send" disabled={busy || full || !draft.trim()} aria-label={w.send} title={w.send}><PaperPlaneRightIcon size={20} mirrored={locale === 'ar'}/></button>
      </form>
      <p className="chat-privacy">{w.privacy} <a href={`/${locale}/privacy/`}>{w.privacyLink}</a></p>
    </section>}
    {!open && <button type="button" className="chat-launcher" ref={launcher} onClick={() => setOpen(true)} aria-haspopup="dialog"><ChatCircleDotsIcon size={22} weight="fill"/><span>{w.open}</span></button>}
  </div>;
}
