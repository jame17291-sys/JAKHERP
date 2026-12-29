import { copy, workflowDetails } from './site-copy.js';

// Short page names for the breadcrumb trail (R37). The trail printed each page's search title, for example
// "Construction ERP Pricing: $12 down to $6 per User | JAKH". Guides keep their own title.
const LABELS = {
  contact: ['Contact', 'تواصل معنا'], tour: ['Product tour', 'جولة المنتج'], people: ['People & payroll', 'الموظفون والرواتب'],
  ai: ['AI and MCP', 'الذكاء الاصطناعي و MCP'], privacy: ['Privacy', 'الخصوصية'], terms: ['Website terms', 'شروط الموقع'],
  roles: ['For every role', 'لكل دور'], portals: ['Portals', 'البوابات'], 'data-migration': ['Move from Excel', 'الانتقال من Excel'],
  'plant-equipment': ['Plant & equipment', 'الآليات والمعدات'], 'quality-documents': ['Documents, quality & HSE', 'المستندات والجودة والسلامة'],
  partners: ['Partner programme', 'برنامج الشركاء'], 'partner-agreement': ['Partner agreement', 'اتفاقية الشراكة'],
};

export function pageLabel(route) {
  if (route.kind === 'workflow') return workflowDetails[route.workflowId][route.locale].short;
  return LABELS[route.key]?.[route.locale === 'ar' ? 1 : 0] ?? (route.kind === 'article' ? route.title : copy[route.locale][route.key]) ?? route.title;
}
