# © Numigi (tm) and all its contributors (https://numigi.com/r/home)
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    worksheet_approval_delay = fields.Integer(
        string="Worksheet Approval Delay (Days)",
        default=0,
        help="Number of days before a manager can force approval.",
    )

    worksheet_reminder_delay = fields.Integer(
        string="Worksheet Reminder Delay (Days)",
        default=2,
        help="Number of days after sending before creating a reminder activity.",
    )
