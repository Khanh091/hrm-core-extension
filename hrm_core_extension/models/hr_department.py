# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HrDepartment(models.Model):
    _inherit = "hr.department"
    _description = "Department with HRM Core Information"

    department_code = fields.Char(
        string="Department Code",
        required=True,
        index=True,
        copy=False,
        default="New",
    )
    description = fields.Text(string="Description")

    _sql_constraints = [
        (
            "department_code_company_uniq",
            "unique(company_id, department_code)",
            "Department code must be unique per company.",
        ),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if not values.get("department_code") or values["department_code"] == "New":
                values["department_code"] = (
                    self.env["ir.sequence"].next_by_code("hrm.department") or "New"
                )
        return super().create(vals_list)

    @api.constrains("company_id", "department_code")
    def _check_department_code_unique(self):
        for department in self.filtered("department_code"):
            if self.search_count(
                [
                    ("id", "!=", department.id),
                    ("company_id", "=", department.company_id.id),
                    ("department_code", "=", department.department_code),
                ],
                limit=1,
            ):
                raise ValidationError(_("Department code must be unique per company."))

    @api.constrains("parent_id")
    def _check_not_own_parent(self):
        for department in self:
            if department.parent_id == department:
                raise ValidationError(_("A department cannot be its own parent."))

        # Odoo's standard hr.department constraint calls _check_recursion(),
        # which rejects longer cycles in the department tree.
