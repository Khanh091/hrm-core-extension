# -*- coding: utf-8 -*-

from datetime import timedelta

from odoo import api, fields, models


class HrmAttendanceService(models.AbstractModel):
    _name = "hrm.attendance.service"
    _description = "HRM Attendance Service"

    @api.model
    def get_employee_attendance_summary(
        self, employee_id=None, date_from=None, date_to=None
    ):
        employee = self._get_employee(employee_id)
        if not employee:
            return False
        domain = [("employee_id", "=", employee.id)]
        if date_from:
            domain.append(("check_in", ">=", fields.Datetime.to_datetime(date_from)))
        if date_to:
            end_exclusive = fields.Datetime.to_datetime(date_to) + timedelta(days=1)
            domain.append(("check_in", "<", end_exclusive))
        attendances = self.env["hr.attendance"].search(domain, order="check_in")
        return {
            "employee_id": employee.id,
            "employee_name": employee.name,
            "date_from": fields.Date.to_string(date_from) if date_from else False,
            "date_to": fields.Date.to_string(date_to) if date_to else False,
            "attendance_count": len(attendances),
            "worked_hours": sum(attendances.mapped("worked_hours")),
            "entries": [self._serialize_attendance(item) for item in attendances],
        }

    @api.model
    def get_employee_open_attendance(self, employee_id=None):
        employee = self._get_employee(employee_id)
        if not employee:
            return False
        attendance = self.env["hr.attendance"].search(
            [("employee_id", "=", employee.id), ("check_out", "=", False)],
            order="check_in desc",
            limit=1,
        )
        return self._serialize_attendance(attendance) if attendance else False

    @api.model
    def _get_employee(self, employee_id=None):
        employee = (
            self.env["hr.employee"].browse(employee_id).exists()
            if employee_id
            else self.env.user.employee_id
        )
        if employee:
            employee.check_access_rights("read")
            employee.check_access_rule("read")
        return employee

    @api.model
    def _serialize_attendance(self, attendance):
        attendance.ensure_one()
        return {
            "id": attendance.id,
            "check_in": fields.Datetime.to_string(attendance.check_in),
            "check_out": fields.Datetime.to_string(attendance.check_out),
            "worked_hours": attendance.worked_hours,
            "attendance_note": attendance.attendance_note,
            "is_manual_adjustment": attendance.is_manual_adjustment,
        }
