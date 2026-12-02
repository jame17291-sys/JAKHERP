"""Report H03 reads like its menu in Arabic too (main/live sync, 2 December 2026).

H03's English name now follows its R47 menu ("All quality & HSE actions"). An upgrade loads catalogs without
overwriting stored translations (see 20.0.2.2.0), so the report hub would keep the former Arabic name. It is cleared
here, before this addon's catalog loads, and ar.po supplies the new one. Only the former shipped wording is cleared;
a name someone changed is left as it is.
"""
from jakh_erp import SUPERUSER_ID, api

FORMER = {'ar_001': 'إجراءات الجودة والصحة والسلامة والبيئة'}


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    report = env.ref('jakh_assurance.report_h03', raise_if_not_found=False)
    if not report:
        return
    stale = {lang: False for lang, former in FORMER.items() if report.with_context(lang=lang).name == former}
    if stale:
        report.update_field_translations('name', stale)
