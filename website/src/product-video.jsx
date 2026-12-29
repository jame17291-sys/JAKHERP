import { useRef, useState } from 'react';
import { countStep } from './visitor-steps.js';

// The ten approved walkthrough videos (website R37; owner, 29 December 2026: "Videos, demo form, small faults").
// Vertical, 720x1280, spoken in English, recorded on the demo company's fictional records. They are served from this
// site, never from YouTube, so the page policy stays "own files only" and nothing loads until a visitor presses play.
// Arabic pages switch the Arabic subtitles on. Files: public/assets/video-<name>-<stamp>.mp4, .webp and -en/-ar .vtt.
export const VIDEO_STAMP = '20261229';
// The subtitles' second cut (website R38): placed at the top of the picture, because every video shows its spoken
// English words near the bottom. Both languages, so switching either on covers nothing.
export const SUBTITLE_STAMP = '20261229-2';
export const VIDEOS = Object.freeze({
  'meet-jakh': { seconds: 37, title: ['Meet JAKH ERP', 'تعرّف على JAKH ERP'] },
  'price-tender': { seconds: 25, title: ['See a tender priced', 'شاهد تسعير مناقصة'], text: ['A BOQ estimate from draft to approval, with its cost, selling amount and margin, then the sales order it becomes.', 'دراسة جدول كميات من المسودة إلى الاعتماد، مع التكلفة ومبلغ البيع والهامش، ثم أمر البيع الناتج عنها.'] },
  'commercial-cash': { seconds: 21, title: ['Certified is not the same as billed', 'المعتمد ليس هو المفوتر'], text: ['Certified revenue, billed revenue and actual cost for every project on one dashboard.', 'الإيراد المستخلص والإيراد المفوتر والتكلفة الفعلية لكل مشروع في لوحة واحدة.'] },
  stores: { seconds: 21, title: ['See where your stock is', 'شاهد أين مخزونك'], text: ['Stock by location, from the main store to the project, with reserved quantities beside it.', 'المخزون حسب الموقع، من المخزن الرئيسي إلى المشروع، وبجانبه الكميات المحجوزة.'] },
  'trace-items': { seconds: 20, title: ['Follow one window to its floor', 'تابع نافذة واحدة حتى طابقها'], text: ['One installed item with its project, floor, serial number, inspection and stock movements.', 'بند مركّب واحد مع مشروعه وطابقه ورقمه التسلسلي وفحصه وحركات مخزونه.'] },
  'certified-paid': { seconds: 33, title: ['Follow a certificate until it is paid', 'تابع مستخلصاً حتى دفعه'], text: ['Cumulative quantities, approval steps and the warning when approved work has no invoice yet.', 'الكميات التراكمية ومراحل الاعتماد، والتنبيه عندما لا تصدر فاتورة لعمل معتمد.'] },
  'final-cost': { seconds: 26, title: ['See the final cost early', 'شاهد التكلفة النهائية مبكراً'], text: ['Budget, actual cost, forecast and margin side by side, and the warning when a project needs attention.', 'الميزانية والتكلفة الفعلية والتوقعات والهامش جنباً إلى جنب، والتنبيه عندما يحتاج المشروع إلى انتباه.'] },
  'payroll-wps': { seconds: 27, title: ['See a monthly payroll', 'شاهد كشف رواتب شهرياً'], text: ['Every employee with basic, allowances, deductions and net, then the WPS export.', 'كل موظف مع الأساسي والبدلات والخصومات والصافي، ثم تصدير ملف نظام حماية الأجور.'] },
  'ai-review': { seconds: 26, title: ['See AI review check a certificate', 'شاهد المراجعة تفحص مستخلصاً'], text: ['Twelve checks on one payment certificate. Three need attention, and nothing is changed for you.', 'اثنا عشر فحصاً على مستخلص واحد. ثلاثة منها تحتاج إلى انتباه، ولا يتغير شيء نيابةً عنك.'] },
  'quality-hse': { seconds: 22, title: ['See what is still open on site', 'شاهد ما زال مفتوحاً في الموقع'], text: ['Inspections, non-conformances, snags and incidents by type, with overdue actions in red.', 'الفحوصات وعدم المطابقة والملاحظات والحوادث حسب النوع، مع الإجراءات المتأخرة بالأحمر.'] },
});
// The page each video belongs to; the home page shows "Meet JAKH ERP" and the material lifecycle block "trace-items".
export const PAGE_VIDEOS = Object.freeze({
  'workflow.tendering-estimating': 'price-tender', 'workflow.projects-contracts': 'commercial-cash',
  'workflow.procurement-site-operations': 'stores', 'workflow.commercial-certificates-variations': 'certified-paid',
  'workflow.cost-control-finance-reporting': 'final-cost', people: 'payroll-wps', ai: 'ai-review', 'quality-documents': 'quality-hse',
});

const word = (locale, en, ar) => locale === 'ar' ? ar : en;
export const videoFile = (name, ending) => `/assets/video-${name}-${ending.replace('*', ending.endsWith('.vtt') ? SUBTITLE_STAMP : VIDEO_STAMP)}`;

// The large button covers the picture down to the browser's own controls, so a click anywhere on it starts the video
// (R38: a click on a native player that has not loaded yet does nothing). It leaves while the video plays or is paused.
export function VideoPlayer({ name, locale }) {
  const video = VIDEOS[name], ar = locale === 'ar', player = useRef(null), [waiting, setWaiting] = useState(true);
  const play = () => { player.current?.play()?.then(() => player.current?.focus({ preventScroll: true }), () => {}); };
  return <figure className="video-figure">
    <div className="video-frame">
      <video ref={player} onPlay={() => { setWaiting(false); countStep('video_played'); }} onEnded={() => setWaiting(true)} controls playsInline preload="none" width={720} height={1280} poster={videoFile(name, '*.webp')} aria-label={word(locale, `Video: ${video.title[0]}`, `فيديو: ${video.title[1]}`)}>
        <source src={videoFile(name, '*.mp4')} type="video/mp4"/>
        <track kind="captions" src={videoFile(name, 'en-*.vtt')} srcLang="en" label="English"/>
        <track kind="subtitles" src={videoFile(name, 'ar-*.vtt')} srcLang="ar" label="العربية" default={ar}/>
      </video>
      {waiting && <button type="button" className="video-play" onClick={play} aria-label={word(locale, `Play video: ${video.title[0]}`, `تشغيل الفيديو: ${video.title[1]}`)}><span><svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true"><path d="M7 4.5v15l12.5-7.5z" fill="currentColor"/></svg></span></button>}
    </div>
    <figcaption>{word(locale, `${video.seconds} seconds · Fictional demo data`, `${video.seconds} ثانية · بالإنجليزية مع ترجمة عربية · بيانات تجريبية`)}</figcaption>
  </figure>;
}

export function ProductVideo({ name, locale, nested = false }) {
  const video = VIDEOS[name], i = locale === 'ar' ? 1 : 0, Heading = nested ? 'h3' : 'h2';
  return <section className={nested ? 'product-video' : 'container product-video'} aria-labelledby={`video-${name}`}>
    <div><p className="eyebrow">{word(locale, 'WATCH', 'شاهد')}</p><Heading id={`video-${name}`}>{video.title[i]}</Heading><p>{video.text[i]}</p></div>
    <VideoPlayer name={name} locale={locale}/>
  </section>;
}
