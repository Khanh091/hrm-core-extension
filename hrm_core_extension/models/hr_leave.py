# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrLeave(models.Model):
    _inherit = "hr.leave"
    _description = "Time Off Request with HRM Core Information"

    request_code = fields.Char(
        string="Request Code",
        required=True,
        index=True,
        copy=False,
        default="New",
    )
    employee_department_id = fields.Many2one(
        comodel_name="hr.department",
        string="Employee Department",
        related="employee_id.department_id",
        store=True,
        readonly=True,
    )
    chatbot_created = fields.Boolean(string="Created by Chatbot", default=False)

    _sql_constraints = [
        (
            "request_code_uniq",
            "unique(request_code)",
            "Time off request code must be unique.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if not values.get("request_code") or values["request_code"] == "New":
                values["request_code"] = (
                    self.env["ir.sequence"].next_by_code("hrm.leave") or "New"
                )
        return super().create(vals_list)

    @api.constrains("request_code")
    def _check_request_code_unique(self):
        for leave in self.filtered("request_code"):
            if self.search_count(
                [("id", "!=", leave.id), ("request_code", "=", leave.request_code)],
                limit=1,
            ):
                raise ValidationError(_("Time off request code must be unique."))

    @api.constrains(
        "employee_id",
        "holiday_status_id",
        "request_date_from",
        "request_date_to",
    )
    def _check_hrm_request_values(self):
        for leave in self:
            if leave.holiday_type == "employee" and not leave.employee_id:
                raise ValidationError(_("An employee is required for a time off request."))
            if not leave.holiday_status_id:
                raise ValidationError(_("A time off type is required."))
            if (
                leave.request_date_from
                and leave.request_date_to
                and leave.request_date_to < leave.request_date_from
            ):
                raise ValidationError(
                    _("Time off end date cannot be earlier than start date.")
                )

        # Odoo's _check_date constraint already rejects overlapping requests
        # except cancelled/refused records and preserves the standard workflow.
