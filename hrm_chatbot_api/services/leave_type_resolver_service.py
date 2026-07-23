# -*- coding: utf-8 -*-

from odoo import api, models
from odoo.osv import expression


class HrmChatbotLeaveTypeResolverService(models.AbstractModel):
    _name = "hrm.chatbot.leave.type.resolver.service"
    _description = "HRM Chatbot Time Off Type Resolver"

    _ALIASES = {
        "phép năm": ["Paid Time Off"],
        "nghỉ có lương": ["Paid Time Off"],
        "paid time off": ["Paid Time Off"],
        "pto": ["Paid Time Off"],
        "nghỉ ốm": ["Sick Time Off"],
        "sick leave": ["Sick Time Off"],
        "sick time off": ["Sick Time Off"],
        "nghỉ không lương": ["Unpaid"],
        "unpaid": ["Unpaid"],
    }

    @api.model
    def resolve(self, query, limit=5):
        normalized = query.strip().lower()
        terms = [query]
        terms.extend(self._ALIASES.get(normalized, []))
        domain = expression.OR([[("name", "ilike", term)] for term in terms])
        leave_types = self.env["hr.leave.type"].search(
            domain, order="sequence, name, id", limit=limit
        )
        records = [self._serialize(leave_type) for leave_type in leave_types]
        if not records:
            return {"status": "not_found", "records": []}
        if len(records) == 1:
            return {"status": "resolved", "record": records[0]}
        return {"status": "ambiguous", "records": records}

    @api.model
    def list_leave_types(self):
        leave_types = self.env["hr.leave.type"].search(
            [("active", "=", True)], order="sequence, name, id"
        )
        return [self._serialize(leave_type) for leave_type in leave_types]

    @api.model
    def _serialize(self, leave_type):
        return {
            "id": leave_type.id,
            "name": leave_type.name,
            "requires_allocation": leave_type.requires_allocation == "yes",
            "leave_validation_type": leave_type.leave_validation_type,
            "request_unit": leave_type.request_unit,
        }
