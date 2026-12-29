// Product screenshots (website R15, owner request 15 November 2026: "the screenshots used in the
// website are very low quality, fix them"). Captured read-only from the live demo (R38) with
// scripts/capture-demo-screens.mjs: a 1280x800 CSS viewport at device scale factor 2, signed in by
// the owner, with the sample company's fictional records (the sample company renamed by the owner
// to Sandstone Contracting LLC; company 1 stays "My Company"). Encoded by scripts/encode-screens.py as
// WebP at 2x (2560 px) and 1x (1280 px). Every screen has an English and an Arabic capture.
// The R14 images (800 px) and the 4 November captures stay in public/assets only as retained files
// for cached pages; do not reference them again.
export const SCREEN_STAMP = '20261115';
export const SCREEN_WIDTH = 1280, SCREEN_HEIGHT = 800;
export const SCREEN_NAMES = Object.freeze(['portfolio', 'plant', 'documentation', 'estimate', 'sales-order', 'certificate', 'materials',
  'project-control', 'portfolio-health', 'quality', 'data-centre', 'report-builder', 'consultant']);
// Full-width figures reach the 1,280 CSS px cap set in redesign.css; narrower layouts pass their own sizes.
export const SCREEN_SIZES = '(max-width: 800px) 100vw, min(1280px, 90vw)';

const base = (name, locale) => {
  if (!SCREEN_NAMES.includes(name)) throw new Error(`Unknown product screenshot: ${name}`);
  return `/assets/product-${name}${locale === 'ar' ? '-ar' : ''}-${SCREEN_STAMP}`;
};

/** <img> attributes for a screenshot in this language: 1x src, 1x/2x srcset, sizes, intrinsic size. */
export function screenImage(name, locale, sizes = SCREEN_SIZES) {
  const file = base(name, locale);
  return { src: `${file}-1280.webp`, srcSet: `${file}-1280.webp 1280w, ${file}-2560.webp 2560w`, sizes, width: SCREEN_WIDTH, height: SCREEN_HEIGHT };
}

/** The full-size (2x) file, for "view full size" links. */
export const fullScreen = (name, locale) => `${base(name, locale)}-2560.webp`;

// Phone close-ups (website R37, 29 December 2026): the full 1,280 px screens cannot be read on a phone, so narrow
// screens get one part of the same capture instead. Each entry is [left, top, width, height] in CSS px of the
// 1280x800 capture, English then Arabic. scripts/make-closeups.mjs cuts them from the 2x files.
export const CLOSE_UP_STAMP = '20261229';
export const CLOSE_UP_MEDIA = '(max-width: 640px)';
export const CLOSE_UPS = Object.freeze({
  portfolio: [[272, 256, 492, 436], [506, 256, 502, 470]],
  plant: [[272, 256, 656, 356], [352, 256, 656, 360]],
  documentation: [[608, 280, 632, 520], [40, 280, 632, 520]],
  estimate: [[288, 220, 492, 432], [500, 536, 504, 258]],
  'sales-order': [[276, 220, 496, 376], [508, 220, 496, 328]],
  certificate: [[288, 348, 512, 400], [480, 312, 512, 394]],
  materials: [[284, 220, 492, 352], [504, 220, 492, 336]],
  'project-control': [[272, 256, 492, 436], [506, 256, 502, 470]],
  'portfolio-health': [[772, 452, 488, 348], [20, 452, 488, 348]],
  quality: [[284, 136, 592, 440], [404, 136, 592, 440]],
  'data-centre': [[272, 300, 660, 336], [348, 300, 660, 336]],
  'report-builder': [[296, 388, 712, 412], [272, 388, 712, 412]],
  consultant: [[68, 176, 800, 380], [412, 176, 800, 380]],
});

/** <source> attributes for the phone close-up of a screenshot in this language. */
export function closeUp(name, locale) {
  const [, , width, height] = CLOSE_UPS[name][locale === 'ar' ? 1 : 0];
  return { media: CLOSE_UP_MEDIA, srcSet: closeUpFile(name, locale), width, height };
}
export const closeUpFile = (name, locale) => `/assets/product-${name}-close${locale === 'ar' ? '-ar' : ''}-${CLOSE_UP_STAMP}.webp`;
