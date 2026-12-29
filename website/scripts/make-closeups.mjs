// Cuts the phone close-ups in src/screens.js (CLOSE_UPS) from the 2x product captures. Needs ffmpeg with libwebp.
// Run from website/: node scripts/make-closeups.mjs
import { execFileSync } from 'node:child_process';
import { CLOSE_UPS, closeUpFile, fullScreen } from '../src/screens.js';

for (const [name, crops] of Object.entries(CLOSE_UPS)) ['en', 'ar'].forEach((locale, i) => {
  const [x, y, w, h] = crops[i].map(value => value * 2);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', `public${fullScreen(name, locale)}`, '-vf', `crop=${w}:${h}:${x}:${y}`,
    '-c:v', 'libwebp', '-quality', '80', '-frames:v', '1', `public${closeUpFile(name, locale)}`]);
});
