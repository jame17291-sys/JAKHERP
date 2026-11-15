// Product screenshots captured read-only from the live R36 demo (demo.jakh.net) on 15 November
// 2026, signed in as the owner, with the sample company's fictional records. Each English file
// has an Arabic right-to-left twin where one was captured. Old October images (test fixture data)
// stay in public/assets only as retained files for cached pages; do not reference them again.
const S = (width, height, ar = null, arWidth = 800, arHeight = 598) => ({ width, height, ar, arWidth, arHeight });

export const SCREENS = {
  'product-estimate-20261115.webp': S(800, 624, 'product-estimate-ar-20261115.webp'),
  'product-sales-order-20261115.webp': S(800, 598, 'product-sales-order-ar-20261115.webp'),
  'product-certificate-20261115.webp': S(800, 598, 'product-certificate-ar-20261115.webp'),
  'product-materials-20261115.webp': S(800, 598, 'product-materials-ar-20261115.webp'),
  'product-project-control-20261115.webp': S(800, 598, 'product-project-control-ar-20261115.webp'),
  'product-portfolio-health-20261115.webp': S(800, 598),
  'product-quality-20261115.webp': S(800, 598, 'product-quality-ar-20261115.webp'),
  'product-data-centre-20261115.webp': S(800, 598, 'product-data-centre-ar-20261115.webp'),
  'product-report-builder-20261115.webp': S(800, 598),
  'product-portal-consultant-ar-20261115.webp': S(852, 532),
};

/** The file and size to show for a screenshot in this language (Arabic twin when there is one). */
export function localizedScreen(file, locale) {
  const screen = SCREENS[file];
  if (!screen) return null;
  return locale === 'ar' && screen.ar
    ? { file: screen.ar, width: screen.arWidth, height: screen.arHeight }
    : { file, width: screen.width, height: screen.height };
}
