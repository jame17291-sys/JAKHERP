// Owner-supplied founder details for the About page. Never fill these with guessed or
// generated biography: every fact here comes from the owner (23 October 2026), with the
// wording edited for tone at the owner's request. If a field is set back to null the page
// shows a visible "owner to provide" box and the website must not be deployed
// (see tests/content-pages.test.mjs and AGENTS.md).
export const FOUNDER = {
  name: { en: 'JAKH', ar: 'JAKH' },
  role: { en: 'Founder & CEO', ar: 'المؤسس والرئيس التنفيذي' },
  photo: null,           // { src: '/assets/…', width, height } or null for no photo
  background: {
    en: 'I have spent 16 years working in construction software and AI. JAKH brings that experience together in one connected system for estimating, project delivery, commercial control and finance.',
    ar: 'أمضيتُ 16 عاماً في مجال برمجيات المقاولات والذكاء الاصطناعي. ويجمع JAKH هذه الخبرة في نظام واحد مترابط للتقدير وتنفيذ المشاريع والرقابة التجارية والمالية.',
  },
  why: {
    en: 'Too many contracting companies are offered ERP systems that are expensive, complex and slow to implement, and then spend years adapting to their limits. I built JAKH to change that: a construction ERP that site and office teams find straightforward to use, that follows the contracting cycle from tender to final account, and that is priced so growing contractors can afford it.',
    ar: 'تُعرض على كثير من شركات المقاولات أنظمة ERP مرتفعة التكلفة ومعقدة وطويلة التنفيذ، ثم تمضي سنوات في التكيّف مع قيودها. بنيتُ JAKH لتغيير ذلك: نظام ERP للمقاولات يسهل استخدامه على فرق الموقع والمكتب، ويتابع دورة المقاولات من المناقصة إلى الحساب الختامي، وبسعر يناسب شركات المقاولات النامية.',
  },
};

export const FOUNDER_FIELDS = ['name', 'role', 'background', 'why'];
export const FOUNDER_READY = FOUNDER_FIELDS.every(field => FOUNDER[field]?.en && FOUNDER[field]?.ar);
