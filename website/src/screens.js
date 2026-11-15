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
