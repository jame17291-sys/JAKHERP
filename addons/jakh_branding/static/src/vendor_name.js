/** @odoo-module **/

/**
 * No vendor name in what people read (owner decision, 15 November 2026: "I do not want Odoo
 * anywhere"). Every text the web client translates goes through LazyTranslatedString.translate:
 * _t() strings and OWL template texts, in every language, in the back office, the portal and the
 * sign-in pages. The vendor's name in those texts reads "JAKH ERP" instead. Record values,
 * technical identifiers (module names, the JavaScript namespace, URLs) and licence texts are not
 * translated texts and stay as they are. Escaping is unchanged: Markup stays Markup. Loaded in
 * web._assets_core, which every bundle includes; the dialog's untranslated default title, too.
 */
import { markup, t } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { LazyTranslatedString } from "@web/core/l10n/translation";
import { isMarkup } from "@web/core/utils/html";
import { patch } from "@web/core/utils/patch";

// Whole phrases first, then Arabic forms with an attached preposition, then the bare name.
const WORDS = [
    ["Odoo S.A.", "JAKH ERP"],
    ["My Odoo.com account", "My account"],
    ["Odoo.com", "JAKH ERP"],
    ["OdooBot", "JAKH Assistant"],
    ["Contact odoo.com/help if the problem persists.", "Contact JAKH support if the problem persists."],
    ["Submit a support ticket at odoo.com/help.", "Contact JAKH support."],
    ["يدعوك للاتصال بأودو", "يدعوك إلى JAKH ERP"],
    ["بأودو", "بنظام JAKH ERP"],
    ["لأودو", "لنظام JAKH ERP"],
    ["وأودو", "ونظام JAKH ERP"],
    ["Odoo", "JAKH ERP"],
    ["أودو", "JAKH ERP"],
];
const VENDOR = /Odoo|أودو|odoo\.com\/help/;

export function withoutVendor(text) {
    if (typeof text !== "string" || !VENDOR.test(text)) {
        return text;
    }
    for (const [vendor, product] of WORDS) {
        text = text.split(vendor).join(product);
    }
    return text;
}

patch(LazyTranslatedString.prototype, {
    translate() {
        const translation = super.translate();
        const text = String(translation);
        if (!VENDOR.test(text)) {
            return translation;
        }
        // The replacement words contain no markup characters, so a Markup value stays safe.
        return isMarkup(translation) ? markup(withoutVendor(text)) : withoutVendor(text);
    },
});

// The dialog's default title is a literal, not a translated text (the back office set it already).
if (Dialog.propsSchema?.title) {
    patch(Dialog, {
        propsSchema: {
            ...Dialog.propsSchema,
            title: t.string().optional("JAKH ERP"),
        },
    });
}
