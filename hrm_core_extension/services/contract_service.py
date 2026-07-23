# -*- coding: utf-8 -*-

from odoo import api, fields, models


class HrmContractService(models.AbstractModel):
    _name = "hrm.contract.service"
    _description = "HRM Contract Service"

    @api.model
    def get_employee_active_contract(self, employee_id=None):
        employee = self._get_employee(employee_id)
        if not employee:
            return False
        today = fields.Date.context_today(self)
        contract = self.env["hr.contract"].search(
            [
                ("employee_id", "=", employee.id),
                ("state", "=", "open"),
                ("date_start", "<=", today),
                "|",
                ("date_end", "=", False),
                ("date_end", ">=", today),
            ],
            order="date_start desc",
            limit=1,
        )
        return self._serialize_contract(contract) if contract else False

    @api.model
    def get_employee_contract_expiry(self, employee_id=None):
        contract = self.get_employee_active_contract(employee_id)
        if not contract:
            return False
        return {
            "id": contract["id"],
            "contract_code": contract["contract_code"],
            "date_end": contract["date_end"],
            "remaining_days": contract["remaining_days"],
            "is_expiring_soon": contract["is_expiring_soon"],
        }

    @api.model
    def list_expiring_contracts(self, days=30):
        days = max(int(days), 0)
        today = fields.Date.context_today(self)
        deadline = fields.Date.add(today, days=days)
        contracts = self.env["hr.contract"].search(
            [
                ("state", "=", "open"),
                ("date_end", ">=", today),
                ("date_end", "<=", deadline),
            ],
            order="date_end, employee_id",
        )
        return [self._serialize_contract(contract) for contract in contracts]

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
    def _serialize_contract(self, contract):
        contract.ensure_one()
        return {
            "id": contract.id,
            "contract_code": contract.contract_code,
            "name": contract.name,
            "employee": {
                "id": contract.employee_id.id,
                "name": contract.employee_id.name,
            },
            "contract_category": contract.contract_category,
            "date_start": fields.Date.to_string(contract.date_start),
            "date_end": fields.Date.to_string(contract.date_end),
            "remaining_days": contract.remaining_days if contract.date_end else False,
            "is_expiring_soon": contract.is_expiring_soon,
            "state": contract.state,
        }
