# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class HrmLeaveService(models.AbstractModel):
    _name = "hrm.leave.service"
    _description = "HRM Time Off Service"

    @api.model
    def get_employee_leave_balance(self, employee_id=None, leave_type_id=None):
        employee = self._get_allowed_employee(employee_id, write=False)
        domain = [("company_id", "in", [False, employee.company_id.id])]
        if leave_type_id:
            domain.append(("id", "=", leave_type_id))
        leave_types = self.env["hr.leave.type"].with_context(
            employee_id=employee.id
        ).search(domain, order="sequence, name")
        return [
            {
                "leave_type_id": leave_type.id,
                "leave_type_name": leave_type.name,
                "allocated_days": leave_type.max_leaves,
                "taken_days": leave_type.leaves_taken,
                "remaining_days": leave_type.virtual_remaining_leaves,
                "requires_allocation": leave_type.requires_allocation,
            }
            for leave_type in leave_types
        ]

    @api.model
    def get_employee_leave_requests(self, employee_id=None, limit=20):
        employee = self._get_allowed_employee(employee_id, write=False)
        leaves = self.env["hr.leave"].search(
            [("employee_id", "=", employee.id)],
            order="request_date_from desc, id desc",
            limit=max(int(limit), 0),
        )
        return [self._serialize_leave(leave) for leave in leaves]

    @api.model
    def prepare_leave_request(
        self, employee_id, leave_type_id, date_from, date_to, reason=None
    ):
        employee = self._get_allowed_employee(employee_id, write=True)
        leave_type = self.env["hr.leave.type"].browse(leave_type_id).exists()
        leave_type.check_access_rights("read")
        leave_type.check_access_rule("read")
        start_date = fields.Date.to_date(date_from)
        end_date = fields.Date.to_date(date_to)
        if not start_date or not end_date:
            raise ValidationError(_("Both start date and end date are required."))
        if end_date < start_date:
            raise ValidationError(_("End date cannot be earlier than start date."))

        preview_leave = self.env["hr.leave"].new(
            {
                "employee_id": employee.id,
                "holiday_status_id": leave_type.id,
                "request_date_from": start_date,
                "request_date_to": end_date,
                "notes": reason,
            }
        )
        number_of_days = preview_leave.number_of_days
        conflicts = self.env["hr.leave"].search_count(
            [
                ("employee_id", "=", employee.id),
                ("state", "not in", ["refuse", "cancel"]),
                ("request_date_from", "<=", end_date),
                ("request_date_to", ">=", start_date),
            ]
        )
        warnings = []
        if conflicts:
            warnings.append(_("The requested period overlaps another time off request."))
        if leave_type.requires_allocation == "yes":
            balance = leave_type.with_context(
                employee_id=employee.id
            ).virtual_remaining_leaves
            if number_of_days > balance and not leave_type.allows_negative:
                warnings.append(_("The requested duration exceeds the available balance."))
        return {
            "employee_id": employee.id,
            "employee_name": employee.name,
            "leave_type_id": leave_type.id,
            "leave_type_name": leave_type.name,
            "date_from": fields.Date.to_string(start_date),
            "date_to": fields.Date.to_string(end_date),
            "number_of_days": number_of_days,
            "reason": reason or False,
            "warnings": warnings,
            "can_create": not warnings,
        }

    @api.model
    def create_leave_request(
        self, employee_id, leave_type_id, date_from, date_to, reason=None
    ):
        preview = self.prepare_leave_request(
            employee_id, leave_type_id, date_from, date_to, reason
        )
        if not preview["can_create"]:
            raise ValidationError("\n".join(preview["warnings"]))
        leave = self.env["hr.leave"].create(
            {
                "employee_id": preview["employee_id"],
                "holiday_status_id": preview["leave_type_id"],
                "request_date_from": preview["date_from"],
                "request_date_to": preview["date_to"],
                "notes": reason,
            }
        )
        return self._serialize_leave(leave)

    @api.model
    def _get_allowed_employee(self, employee_id=None, write=False):
        employee = (
            self.env["hr.employee"].browse(employee_id).exists()
            if employee_id
            else self.env.user.employee_id
        )
        if not employee:
            raise AccessError(_("No employee is linked to the current user."))
        own_employee = self.env.user.employee_id
        is_hr_officer = self.env.user.has_group("hr_holidays.group_hr_holidays_user")
        if write and employee != own_employee and not is_hr_officer:
            raise AccessError(_("You cannot create a time off request for another employee."))
        employee.check_access_rights("read")
        employee.check_access_rule("read")
        return employee

    @api.model
    def _serialize_leave(self, leave):
        leave.ensure_one()
        return {
            "id": leave.id,
            "request_code": leave.request_code,
            "employee_id": leave.employee_id.id,
            "employee_name": leave.employee_id.name,
            "leave_type_id": leave.holiday_status_id.id,
            "leave_type_name": leave.holiday_status_id.name,
            "date_from": fields.Date.to_string(leave.request_date_from),
            "date_to": fields.Date.to_string(leave.request_date_to),
            "number_of_days": leave.number_of_days,
            "state": leave.state,
        }
