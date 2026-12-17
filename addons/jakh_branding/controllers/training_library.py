"""Taxonomy and presentation data for JAKH ERP training."""
import re
import unicodedata
from urllib.parse import urlencode

from .training import GROUPS, MEDIA_TYPES, media_path


BASE = '/jakh/help/training'
PATHS = (
    ('tenders', 'Tenders & Sales', 'المناقصات والمبيعات',
     'Build an opportunity, estimate, tender or quotation.',
     'تعلّم إعداد الفرص ودراسات التكلفة والمناقصات وعروض الأسعار.', (
         'tender-course',
         'tender-clarification-and-bond-course',
         'quantity-tier-pricing-workshop',
         'crm-defer-and-requalify',
         'quotation-template-and-expiry',
         'customer-credit-review',
     )),
    ('projects', 'Projects & Site Operations', 'المشاريع وعمليات الموقع',
     'Plan the work, assign site teams and verify project controls.',
     'خطّط للأعمال ووزّع مهام الموقع وتحقّق من ضوابط المشروع.', (
         'project-template-dependencies',
         'project-approval-amount-bands',
         'task-activity-plan-and-owners',
         'customer-task-feedback',
         'crew-capacity-reconciliation',
         'p6-integration-recovery',
         'personal-todo-project-handoff',
         'employee-offboarding-and-access',
         'project-company-and-cost-centre',
         'projects',
         'site',
     )),
    ('commercial', 'Contracts & Commercial', 'العقود والشؤون التجارية',
     'Manage variations, subcontract claims, measurement and retention.',
     'أدِر التغييرات ومطالبات المقاولين الفرعيين والقياس والمحتجزات.', (
         'subcontract-course',
         'variation-course',
         'preliminaries-recovery-course',
         'subcontract-advance-course',
         'client-advance-guarantee-cover',
         'contract-boq-implementation-workbook',
         'reimbursable-plant-and-client-rates',
         'lump-sum-payment-by-milestone',
         'certified-measurement-reversal',
         'customer-retention-release-control',
         'invoice-only-corrected-subcontract-work',
         'service-credit-before-acceptance-correction',
         'contracts',
     )),
    ('supply', 'Procurement & Inventory', 'المشتريات والمخزون',
     'Connect site demand, supplier purchasing and stock movements.',
     'اربط احتياجات الموقع بالمشتريات وحركات المخزون.', (
         'materials-shortage-course',
         'stock-replenishment-workshop',
         'assessed-value-material-return',
         'purchase-pack-to-stock-units',
         'fifo-lot-stock-valuation',
         'supplier-selection-by-need-date',
         'warehouse-putaway-glass',
         'site-receipt-stores-backorder',
         'supplier-owned-consigned-stock',
         'packed-site-transfer',
         'stock-lot-containment',
         'product-variant-and-exact-receipt',
         'stock-reservation-priority',
         'vendor-price-validity-import',
         'two-project-procurement',
         'blanket-agreement-calloffs',
         'stock-scrap-valuation',
         'correct-a-misdirected-internal-transfer',
         'stores',
     )),
    ('quality', 'Quality, Safety & Documents', 'الجودة والسلامة والمستندات',
     'Follow inspections, safety actions and approved drawings.',
     'تابع الفحوص وإجراءات السلامة والرسومات المعتمدة.', (
         'quality-course',
         'safety-course',
         'rfi-release-course',
         'lifting-certificate-course',
         'material-inspection-release',
     )),
    ('plant', 'Plant & Maintenance', 'المعدات والصيانة',
     'Manage breakdowns, preventive work and equipment on site.',
     'أدِر الأعطال والصيانة الوقائية والمعدات في الموقع.', (
         'plant-course',
         'returnable-damage-course',
         'hour-meter-preventive-service-workshop',
         'fleet-contract-renewal',
         'equipment-early-return',
         'equipment-project-transfer',
         'equipment',
     )),
    ('people', 'People, Time & Payroll', 'الموظفون والوقت والرواتب',
     'Connect attendance, leave and payroll with site work.',
     'اربط الحضور والإجازات والرواتب بأعمال الموقع.', (
         'payroll-course',
         'employee-offboarding-course',
         'effective-dated-employee-change',
         'attendance-correction-and-project-time',
         'grouped-employee-reimbursement',
         'monthly-leave-accrual',
         'employee-certificate-renewal',
         'attendance-time-rule',
         'employee-company-access-transfer',
         'billable-timesheet-to-invoice',
         'holiday-scoped-leave-duration',
     )),
    ('finance', 'Finance & Project Cost', 'المالية وتكاليف المشاريع',
     'Trace costs, billing, collections, reconciliations and month-end.',
     'تتبّع التكاليف والفواتير والتحصيل والمطابقات وإقفال الفترات.', (
         'cost-recovery-course',
         'month-end-course',
         'asset-retirement-course',
         'duplicate-vendor-bill-course',
         'foreign-currency-settlement-course',
         'building-budget-allocation',
         'invoice-installments-and-first-collection',
         'delivered-quantity-invoicing',
         'expense-pass-through-at-cost',
         'purchase-period-cutoff-and-bill-date',
         'fixed-overhead-allocation',
         'customer-return-and-credit',
         'fiscal-position-mapping',
         'budget-reduction-control',
         'ledger-to-accounts-reconciliation',
         'reallocate-a-customer-receipt',
         'posted-cashflow-classification',
         'stale-forecast-reconciliation',
         'supplier-early-payment-discount',
         'supplier-bank-verification',
         'supplier-duplicate-bill-review',
         'forecast-threshold-exception',
         'returned-customer-receipt',
         'correct-asset-schedule-before-posting',
         'allocate-an-overpaid-receipt',
         'verified-customer-remittance-bank-fee',
     )),
    ('admin', 'Administration & Configuration', 'الإدارة والتهيئة',
     'Set up companies, import records, manage access and configure reports.',
     'هيّئ الشركات واستورد السجلات وأدِر الصلاحيات والتقارير.', (
         'admin-onboarding-course',
         'integration-recovery-course',
         'dated-approval-delegation',
         'project-report-schedule',
         'report-recipient-access',
         'contact-excel-roundtrip',
         'scoped-designer-rule',
         'designer-layout-rollback',
     )),
    ('dashboards', 'Dashboards', 'لوحات المعلومات',
     'Read and verify the dashboards across JAKH ERP.',
     'اقرأ لوحات المعلومات في جاك وتحقّق من نتائجها.', (
         'dashboards-course',
     )),
)


COURSES = {row[0]: row for row in GROUPS}
PAGE_SIZE = 12
ARABIC_LETTERS = str.maketrans('أإآٱى', 'ااااي')


def _plain(text):
    normalized = unicodedata.normalize('NFKD', text.casefold()).translate(ARABIC_LETTERS)
    return ''.join(char for char in normalized if char != 'ـ' and not unicodedata.combining(char))


def _course_title(title):
    for prefix in ('الدورة العربية · ', 'Arabic course · '):
        title = title.removeprefix(prefix)
    return title


def _available(lesson):
    return all(media_path(lesson[0], asset) for asset in MEDIA_TYPES)


def _lesson(row, course_url, arabic):
    slug, en, ar, duration, desc_en, desc_ar = row
    return {
        'id': slug, 'title': ar if arabic else en, 'duration': duration,
        'description': desc_ar if arabic else desc_en,
        'media': f'{BASE}/media/{slug}', 'url': f'{course_url}?lesson={slug}',
    }


def _available_title(course, arabic, lessons):
    # Do not promise a complete walkthrough for a partial media installation.
    if course[0] == 'tender-course' and not any(
            slug in {'tender-course-complete', 'tender-course-lessons-01-45', 'tender-course-part-three'}
            or 'handover' in slug or 'closeout' in slug for slug in lessons):
        return 'تمارين المناقصات والمبيعات' if arabic else 'Tender and sales exercises'
    return _course_title(course[2 if arabic else 1])


def _card(course, arabic):
    slug, en, ar, lessons = course
    first = next((lesson for lesson in lessons if _available(lesson)), None)
    if first is None:
        return None
    return {
        'id': slug, 'title': _available_title(course, arabic, (row[0] for row in lessons if _available(row))),
        'url': f'{BASE}/course/{slug}', 'poster': f'{BASE}/media/{first[0]}/poster.jpg',
    }


def _topic(spec, arabic):
    key, en, ar, desc_en, desc_ar, _slugs = spec
    return {
        'id': 'dashboards-course' if key == 'dashboards' else key,
        'key': key, 'title': ar if arabic else en,
        'description': desc_ar if arabic else desc_en, 'url': f'{BASE}?topic={key}',
    }


def _page_url(topic, query, page):
    fields = [('topic', topic), ('q', query), ('page', page if page > 1 else '')]
    query_string = urlencode([(key, value) for key, value in fields if value])
    return BASE + ('?' + query_string if query_string else '')


def library(arabic, topic='', query='', page=1):
    terms = re.findall(r'\w+', _plain(query))
    featured = None
    cards, topics, selected = [], [], None
    for spec in PATHS:
        path = _topic(spec, arabic)
        available = [(COURSES[slug], _card(COURSES[slug], arabic)) for slug in spec[-1]]
        available = [(course, card) for course, card in available if card]
        if not available:
            continue
        path['total'] = len(available)
        topics.append(path)
        if path['key'] == topic:
            selected = path
        if not topic and not query:
            if featured is None and path['key'] == 'tenders':
                featured = next((card for _, card in available if card['id'] == 'tender-course'), None)
            continue
        if topic and path['key'] != topic:
            continue
        for course, card in available:
            result = dict(card, topic=path['title'])
            if terms:
                title_text = _plain(' '.join((*course[1:3], card['title'])))
                if not all(term in title_text for term in terms):
                    match = next((row for row in course[-1]
                                  if all(term in _plain(' '.join((row[1], row[2], row[4], row[5])))
                                         for term in terms) and _available(row)), None)
                    if match is not None:
                        lesson = _lesson(match, card['url'], arabic)
                        result.update(url=lesson['url'], match=lesson['title'])
                    elif not all(term in _plain(' '.join(spec[1:5])) for term in terms):
                        continue
            cards.append(result)
    if topic and selected is None:
        return None
    pages = max(1, (len(cards) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(1, min(page, pages))
    return {
        'training_ar': arabic, 'topics': topics, 'selected': selected, 'query': query,
        'featured': featured, 'cards': cards[(page - 1) * PAGE_SIZE:page * PAGE_SIZE],
        'total': len(cards), 'home': not topic and not query,
        'previous_page': _page_url(topic, query, page - 1) if page > 1 else None,
        'next_page': _page_url(topic, query, page + 1) if page < pages else None,
    }


def course(arabic, slug, lesson_slug=''):
    item = COURSES.get(slug)
    if item is None:
        return None
    course_url = f'{BASE}/course/{slug}'
    lessons = [_lesson(row, course_url, arabic) for row in item[-1] if _available(row)]
    if not lessons:
        return None
    active = next((i for i, row in enumerate(lessons) if row['id'] == lesson_slug), None) if lesson_slug else 0
    if active is None:
        return None
    topic = next(_topic(spec, arabic) for spec in PATHS if slug in spec[-1])
    return {
        'training_ar': arabic, 'topic': topic, 'course_title': _available_title(item, arabic, (row['id'] for row in lessons)),
        'lessons': lessons, 'lesson': lessons[active], 'lesson_no': active + 1,
        'previous_lesson': lessons[active - 1] if active else None,
        'next_lesson': lessons[active + 1] if active + 1 < len(lessons) else None,
    }
