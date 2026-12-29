// Four counted steps (website R39; owner, 29 December 2026: "no names or cookies"): the product tour opened, a video
// played, the demo or contact form started and that form sent. Only the step's name is sent, once per page view.
export const VISITOR_STEPS = Object.freeze(['tour_opened', 'video_played', 'form_started', 'form_sent']);
const counted = new Set();

export function countStep(step, { fetchImpl = globalThis.fetch, seen = counted } = {}) {
  if (!VISITOR_STEPS.includes(step) || seen.has(step)) return;
  seen.add(step);
  try {
    // No cookie goes with it, and a count that fails never disturbs the page.
    fetchImpl('/api/steps', { method: 'POST', credentials: 'omit', keepalive: true,
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ step }) }).catch(() => {});
  } catch { /* An old browser is simply not counted. */ }
}
