# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrAttendance(models.Model):
    _inherit = "hr.attendance"
    _description = "Attendance with HRM Core Adjustment Information"

    attendance_note = fields.Text(string="Attendance Note")
    is_manual_adjustment = fields.Boolean(string="Manual Adjustment", default=False)
    adjustment_reason = fields.Text(string="Adjustment Reason")

    @api.constrains("is_manual_adjustment", "adjustment_reason")
    def _check_adjustment_reason(self):
        for attendance in self:
            if attendance.is_manual_adjustment and not attendance.adjustment_reason:
                raise ValidationError(
                    _("An adjustment reason is required for manual adjustments.")
                )

        # Odoo already validates check-out order and attendance overlaps.
