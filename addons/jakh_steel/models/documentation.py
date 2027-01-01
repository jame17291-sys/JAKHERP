"""The handbook pages of steelwork, in English and Arabic, and the screens that lead to them."""
from functools import lru_cache
import json
from pathlib import Path

from odoo import models
from odoo.addons.jakh_core.models.documentation import localized


@lru_cache(maxsize=1)
def guide():
    return json.loads((Path(__file__).resolve().parents[1] / 'guide.json').read_text())


class Documentation(models.AbstractModel):
    _inherit = 'jakh.documentation'

    def _articles(self):
        return super()._articles() + [dict(key=row['key'], title=localized(row['title'], self.env.lang), models=row['models'], **{
            part: localized(row[part], self.env.lang) for part in ('purpose', 'steps', 'checks', 'terms')}) for row in guide()]

    def _topic(self, model, menu, menus):
        for row in guide():
            if model in row['models'] or menu.get('xmlid') in row['menus']:
                return row['key']
        return super()._topic(model, menu, menus)
