# -*- coding: utf-8 -*-

from odoo import api, models
from odoo.osv import expression


class HrmChatbotDepartmentResolverService(models.AbstractModel):
    _name = "hrm.chatbot.department.resolver.service"
    _description = "HRM Chatbot Department Resolver"

    @api.model
    def resolve(self, query, limit=5):
        domain = expression.OR(
            [
                [("department_code", "=ilike", query)],
                [("department_code", "ilike", query)],
                [("name", "ilike", query)],
                [("complete_name", "ilike", query)],
            ]
        )
        departments = self.env["hr.department"].search(
            domain, order="department_code, complete_name, id", limit=limit
        )
        records = [self._serialize(department) for department in departments]
        if not records:
            return {"status": "not_found", "records": []}
        if len(records) == 1:
            return {"status": "resolved", "record": records[0]}
        return {"status": "ambiguous", "records": records}

    @api.model
    def _serialize(self, department):
        return {
            "id": department.id,
            "department_code": department.department_code,
            "name": department.name,
            "complete_name": department.complete_name,
        }
