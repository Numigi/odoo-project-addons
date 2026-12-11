# © Numigi (tm) and all its contributors (https://numigi.com/r/home)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    worksheet_approval_delay = fields.Integer(
        related="company_id.worksheet_approval_delay",
        readonly=False,
    )
    worksheet_reminder_delay = fields.Integer(
        related="company_id.worksheet_reminder_delay",
        readonly=False,
    )
