# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    _inherit = "hr.employee"
    _description = "Employee with HRM Core Information"

    employee_code = fields.Char(
        string="Employee Code",
        required=True,
        index=True,
        copy=False,
        default="New",
    )
    employment_status = fields.Selection(
        selection=[
            ("probation", "Probation"),
            ("official", "Official"),
            ("suspended", "Suspended"),
            ("resigned", "Resigned"),
        ],
        string="Employment Status",
        required=True,
        default="probation",
        tracking=True,
    )
    personal_email = fields.Char(string="Personal Email")
    join_date = fields.Date(
        string="Join Date",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    resignation_date = fields.Date(string="Resignation Date", tracking=True)
    emergency_contact_name = fields.Char(string="Emergency Contact Name")
    emergency_contact_phone = fields.Char(string="Emergency Contact Phone")

    _sql_constraints = [
        (
            "employee_code_company_uniq",
            "unique(company_id, employee_code)",
            "Employee code must be unique per company.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if not values.get("employee_code") or values["employee_code"] == "New":
                values["employee_code"] = (
                    self.env["ir.sequence"].next_by_code("hrm.employee") or "New"
                )
            values.setdefault("join_date", fields.Date.context_today(self))
        return super().create(vals_list)

    @api.model
    def _hrm_backfill_core_codes(self):
        code_specs = [
            ("hr.employee", "employee_code", "hrm.employee"),
            ("hr.department", "department_code", "hrm.department"),
            ("hr.contract", "contract_code", "hrm.contract"),
            ("hr.leave", "request_code", "hrm.leave"),
        ]
        for model_name, field_name, sequence_code in code_specs:
            records = self.env[model_name].search(
                ["|", (field_name, "=", False), (field_name, "=", "New")]
            )
            for record in records:
                record.write(
                    {
                        field_name: self.env["ir.sequence"].next_by_code(
                            sequence_code
                        )
                    }
                )
        return True

    @api.constrains("company_id", "employee_code")
    def _check_employee_code_unique(self):
        for employee in self.filtered("employee_code"):
            if self.search_count(
                [
                    ("id", "!=", employee.id),
                    ("company_id", "=", employee.company_id.id),
                    ("employee_code", "=", employee.employee_code),
                ],
                limit=1,
            ):
                raise ValidationError(_("Employee code must be unique per company."))

    @api.constrains("join_date", "resignation_date", "employment_status")
    def _check_employment_dates(self):
        for employee in self:
            if (
                employee.resignation_date
                and employee.join_date
                and employee.resignation_date < employee.join_date
            ):
                raise ValidationError(
                    _("Resignation date cannot be earlier than join date.")
                )
            if employee.employment_status == "resigned" and not employee.resignation_date:
                raise ValidationError(
                    _("A resignation date is required for resigned employees.")
                )
