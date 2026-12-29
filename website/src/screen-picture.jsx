import { closeUp, screenImage } from './screens.js';

/** A product screenshot: the full screen on wide screens, a readable close-up of it on phones (R37). */
export function ScreenPicture({ name, locale, sizes, ...image }) {
  return <picture><source {...closeUp(name, locale)}/><img {...screenImage(name, locale, sizes)} {...image}/></picture>;
}
