# -*- coding: utf-8 -*-

from odoo import api, models
from odoo.osv import expression

from ..exceptions import ApiValidationError


class HrmChatbotEmployeeResolverService(models.AbstractModel):
    _name = "hrm.chatbot.employee.resolver.service"
    _description = "HRM Chatbot Employee Resolver"

    @api.model
    def resolve(self, name=None, employee_code=None, email=None, limit=5):
        if not any([name, employee_code, email]):
            raise ApiValidationError(
                "At least one employee search criterion is required.",
                code="EMPLOYEE_CRITERIA_REQUIRED",
            )
        domains = []
        if employee_code:
            domains.append([("employee_code", "=ilike", employee_code)])
        if name:
            domains.append([("name", "ilike", name)])
        if email:
            domains.append(
                expression.OR(
                    [
                        [("work_email", "=ilike", email)],
                        [("work_email", "ilike", email)],
                        [("personal_email", "=ilike", email)],
                        [("personal_email", "ilike", email)],
                    ]
                )
            )
        domain = expression.AND(domains)
        employees = self.env["hr.employee"].search(
            domain, order="employee_code, name, id", limit=limit
        )
        records = [self._serialize(employee) for employee in employees]
        return self._resolver_result(records)

    @api.model
    def _serialize(self, employee):
        return {
            "id": employee.id,
            "employee_code": employee.employee_code,
            "name": employee.name,
            "department": self._many2one(employee.department_id),
            "job": self._many2one(employee.job_id),
        }

    @api.model
    def _many2one(self, record):
        return {"id": record.id, "name": record.name} if record else None

    @api.model
    def _resolver_result(self, records):
        if not records:
            return {"status": "not_found", "records": []}
        if len(records) == 1:
            return {"status": "resolved", "record": records[0]}
        return {"status": "ambiguous", "records": records}
