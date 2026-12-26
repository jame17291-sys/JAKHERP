#!/usr/bin/env python3
"""Publish bilingual workflow details over the verified R32 site."""
from website_release_r32 import EXPECT_TEXT as PREVIOUS_TEXT, EXPECT_ABSENT
from website_release_r23 import configure as configure_partner_release

RELEASE_NUMBER = 33
PARENT_IMAGE = 'sha256:9a1131e084dc027df3bb569f7fec0f181d9a49d062e2b81203f3488937f35e3c'
EXPECT_TEXT = {
    **PREVIOUS_TEXT,
    '/en/platform/?r33=checks': 'ERP Health Check flags missing journals',
    '/ar/platform/?r33=checks': 'يكشف فحص سلامة النظام',
    '/en/platform/?r33=rule': 'block a save based on the document title',
    '/ar/platform/?r33=rule': 'منع الحفظ بناءً على عنوان المستند',
    '/en/solutions/tendering-estimating/?r33=versions': 'Compare saved estimates',
    '/ar/solutions/tendering-estimating/?r33=versions': 'قارن نسخ الدراسة المحفوظة',
    '/en/solutions/cost-control-finance-reporting/?r33=ledger': 'Check receivables at month-end',
    '/ar/solutions/cost-control-finance-reporting/?r33=ledger': 'طابق أرصدة العملاء',
    '/en/people-payroll/?r33=access': 'Your role determines which payroll',
    '/ar/people-payroll/?r33=access': 'يحدّد دورك سجلات الرواتب',
    '/en/people-payroll/?r33=renewal': 'Track a document renewal',
    '/ar/people-payroll/?r33=renewal': 'تابع تجديد الوثيقة',
}


def configure(parent_image=PARENT_IMAGE):
    engine = configure_partner_release(RELEASE_NUMBER, parent_image)
    engine.RELEASE = 'jakh-website-20261226-r33'
    engine.RELEASE_FOLDER = 'website-20261226-r33'
    engine.WEBSITE_TAG = 'jakh-website:20261226-r33'
    engine.PARENT_TAG = 'jakh-website:observed-parent-r33'
    engine.RELEASE_ROOT = engine.RELEASES / engine.RELEASE_FOLDER
    engine.SOURCE = engine.RELEASE_ROOT / 'source'
    engine.REHEARSAL = engine.RELEASE + '-rehearsal'
    partner_manifest = engine.make_manifest

    def make_manifest(checkout):
        result = partner_manifest(checkout)
        result['expect_text'].update(EXPECT_TEXT)
        result['expect_absent'].update(EXPECT_ABSENT)
        return result

    engine.make_manifest = make_manifest
    return engine


if __name__ == '__main__':
    configure().main()
