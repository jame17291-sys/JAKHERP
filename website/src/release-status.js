// Selectable designation access presets in jakh_core and jakh_resources (live since 19 October 2026).
// ERP r14 (30 October 2026) defines 29, but the Payroll Officer preset is a placeholder that is never
// available because payroll is not installed (addons/jakh_core/tests/test_access_setup_views.py), so
// the website counts the 28 a customer can actually pick (website R14, 15 November 2026).
export const DESIGNATION_PRESET_COUNT = 28;

// Portals, phone site entry, snags, drawing register, guided project set-up and role workspaces
// went live with ERP release r5 (cut over 22 October 2026, 21:41 UTC; deploy/CURRENT-RELEASE.md).
// While false, the roles page labels them "Next release"; set it back to false only for
// capabilities that are not hosted yet.
export const NEXT_RELEASE_LIVE = true;
