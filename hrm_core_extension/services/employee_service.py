# -*- coding: utf-8 -*-

from odoo import api, models


class HrmEmployeeService(models.AbstractModel):
    _name = "hrm.employee.service"
    _description = "HRM Employee Service"

    @api.model
    def get_current_employee(self):
        employee = self.env.user.employee_id
        return self._serialize_employee(employee) if employee else False

    @api.model
    def get_employee_basic_info(self, employee_id=None):
        employee = self._get_employee(employee_id)
        return self._serialize_employee(employee)

    @api.model
    def list_department_employees(self, department_id):
        department = self.env["hr.department"].browse(department_id).exists()
        department.check_access_rights("read")
        department.check_access_rule("read")
        employees = self.env["hr.employee"].search(
            [("department_id", "=", department.id)], order="name"
        )
        return [self._serialize_employee(employee) for employee in employees]

    @api.model
    def _get_employee(self, employee_id=None):
        employee = (
            self.env["hr.employee"].browse(employee_id).exists()
            if employee_id
            else self.env.user.employee_id
        )
        if not employee:
            return employee
        employee.check_access_rights("read")
        employee.check_access_rule("read")
        return employee

    @api.model
    def _serialize_employee(self, employee):
        if not employee:
            return False
        employee.ensure_one()
        return {
            "id": employee.id,
            "employee_code": employee.employee_code,
            "name": employee.name,
            "department": self._many2one_value(employee.department_id),
            "job": self._many2one_value(employee.job_id),
            "manager": self._many2one_value(employee.parent_id),
            "employment_status": employee.employment_status,
        }

    @api.model
    def _many2one_value(self, record):
        return {"id": record.id, "name": record.name} if record else False
