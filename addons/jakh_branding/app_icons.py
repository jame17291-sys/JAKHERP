"""One JAKH icon for every addon, in the home screen's soft teal tile.

Odoo shows each addon's own icon in the Apps list, the activity menu and Discuss
notifications. JAKH addons ship their own (``<addon>/static/description/icon.png``);
every other addon shows a JAKH tile chosen here instead of the vendor artwork, by
exact name, then by the name's first word, then a neutral default. The tiles are
rendered by ``scripts/build_module_icons.py`` from the native Material Symbols
backend font, which also generates ``static/src/app_icons.js`` from this table.
Pure data: no framework import, so the build script can load it directly.
"""

# JAKH addons: their home-screen area glyph where they have one.
MODULE_ICONS = {
    'jakh_manufacturing': 'manufacturing',  # Fabrication workshop
    'jakh_ai': 'wand_stars',            # the AI review button
    'jakh_assistant': 'chat_bubble',    # the JAKH Assistant (Ask)
    'jakh_assurance': 'checklist',      # Site, Quality & HSE
    'jakh_branding': 'palette',
    'jakh_core': 'home',                # My Work
    'jakh_designer': 'design_services',  # Studio
    'jakh_einvoice': 'receipt_long',    # E-invoicing
    'jakh_estimate': 'calculate',       # Tender & Estimating
    'jakh_health': 'stethoscope',       # Health Check
    'jakh_mcp': 'link',                 # AI connections
    'jakh_meeting': 'videocam',
    'jakh_migration': 'database',
    'jakh_operations': 'contract',      # Commercial
    'jakh_portal': 'forum',             # Contract administration
    'jakh_resources': 'badge',          # People & HR
    'jakh_steel': 'factory',            # Steelwork
    'jakh_workflow': 'rocket_launch',   # Project onboarding
}
# Other addons by exact name, matching the sidebar glyph where the app has one.
NATIVE_ICONS = {
    'account': 'account_balance', 'accountant': 'account_balance', 'appointment': 'event_available',
    'base': 'settings', 'base_setup': 'settings', 'board': 'pie_chart', 'calendar': 'calendar_today',
    'contacts': 'contact_page', 'crm': 'handshake', 'data_recycle': 'recycling', 'fleet': 'local_shipping',
    'helpdesk': 'forum', 'hr': 'badge', 'hr_appraisal': 'star', 'hr_attendance': 'schedule',
    'hr_expense': 'payments', 'hr_holidays': 'event_busy', 'hr_recruitment': 'group', 'hr_skills': 'school',
    'hr_timesheet': 'timer', 'im_livechat': 'forum', 'knowledge': 'book', 'lunch': 'restaurant',
    'mail': 'forum', 'maintenance': 'build', 'marketing_automation': 'campaign', 'marketing_card': 'campaign',
    'mass_mailing': 'campaign', 'mass_mailing_sms': 'campaign', 'mrp': 'manufacturing', 'mrp_plm': 'article',
    'mrp_workorder': 'manufacturing', 'planning': 'event_available', 'point_of_sale': 'storefront',
    'pos_restaurant': 'restaurant', 'product': 'label', 'project': 'assignment', 'project_todo': 'task',
    'purchase': 'receipt_long', 'quality_control': 'verified', 'repair': 'build', 'sale': 'sell',
    'sale_amazon': 'shopping_bag', 'sale_management': 'sell', 'sale_subscription': 'autorenew',
    'sign': 'article', 'social': 'share', 'spreadsheet_dashboard': 'pie_chart', 'stock': 'package_2',
    'stock_barcode': 'barcode', 'survey': 'checklist', 'timesheet_grid': 'timer', 'uom': 'balance',
    'voip': 'smartphone', 'web_mobile': 'smartphone', 'web_studio': 'design_services', 'website': 'public',
    'website_event': 'event_available', 'website_sale': 'shopping_bag', 'website_slides': 'school',
}
# Other addons by the first word of their name (sale_stock -> sale).
PREFIX_ICONS = {
    'account': 'account_balance', 'analytic': 'bar_chart', 'api': 'code', 'appointment': 'event_available',
    'auth': 'lock', 'barcodes': 'barcode', 'base': 'settings', 'board': 'pie_chart', 'bus': 'dns',
    'calendar': 'calendar_today', 'contacts': 'contact_page', 'crm': 'handshake', 'data': 'recycling',
    'delivery': 'local_shipping', 'digest': 'mail', 'event': 'event_available', 'fleet': 'local_shipping',
    'gamification': 'star', 'google': 'cloud', 'helpdesk': 'forum', 'hr': 'badge', 'html': 'article',
    'http': 'dns', 'iap': 'cloud', 'im': 'forum', 'knowledge': 'book', 'l10n': 'flag', 'loyalty': 'card_giftcard',
    'lunch': 'restaurant', 'mail': 'forum', 'maintenance': 'build', 'marketing': 'campaign', 'mass': 'campaign',
    'microsoft': 'cloud', 'mrp': 'manufacturing', 'onboarding': 'rocket_launch', 'partner': 'contact_page',
    'payment': 'payments', 'phone': 'smartphone', 'planning': 'event_available', 'portal': 'public',
    'pos': 'storefront', 'privacy': 'security', 'product': 'label', 'project': 'assignment',
    'purchase': 'receipt_long', 'quality': 'verified', 'rating': 'star', 'repair': 'build', 'resource': 'group',
    'rpc': 'dns', 'sale': 'sell', 'sign': 'article', 'sms': 'smartphone', 'social': 'share',
    'spreadsheet': 'pie_chart', 'stock': 'package_2', 'survey': 'checklist', 'theme': 'palette',
    'timesheet': 'timer', 'uom': 'balance', 'utm': 'campaign', 'voip': 'smartphone', 'web': 'code',
    'website': 'public',
}
DEFAULT_ICON = 'extension'
TILE_DIRECTORY = 'jakh_branding/static/img/app_icons'


def glyph_for(module):
    """The glyph shown for an addon: JAKH, exact name, first word, then the default."""
    if module in MODULE_ICONS:
        return MODULE_ICONS[module]
    if module in NATIVE_ICONS:
        return NATIVE_ICONS[module]
    return PREFIX_ICONS.get(module.split('_', 1)[0], DEFAULT_ICON)


def icon_path(module):
    """Addon-relative path of the PNG shown for ``module``."""
    if module in MODULE_ICONS:
        return f'{module}/static/description/icon.png'
    return f'{TILE_DIRECTORY}/{glyph_for(module)}.png'


def icon_url(module):
    return '/' + icon_path(module)


def tile_glyphs():
    """Every glyph that needs a shared tile PNG."""
    return sorted(set(NATIVE_ICONS.values()) | set(PREFIX_ICONS.values()) | {DEFAULT_ICON})
