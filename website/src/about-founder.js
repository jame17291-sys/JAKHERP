// Owner-supplied founder details for the About page. Never fill these with guessed or
// generated biography: each field stays null until the owner provides the wording.
// While any field is null the page shows a visible "owner to provide" box, and the
// website must not be deployed (see tests/content-pages.test.mjs and AGENTS.md).
export const FOUNDER = {
  name: null,            // { en, ar }
  role: null,            // { en, ar }, e.g. founder title as the owner wants it shown
  photo: null,           // { src: '/assets/…', width, height } or null for no photo
  background: null,      // { en, ar }: construction / ERP experience in the owner's words
  why: null,             // { en, ar }: why JAKH was built, in the owner's words
};

export const FOUNDER_FIELDS = ['name', 'role', 'background', 'why'];
export const FOUNDER_READY = FOUNDER_FIELDS.every(field => FOUNDER[field]?.en && FOUNDER[field]?.ar);
