# -*- coding: utf-8 -*-

from odoo import http

from ..exceptions import ApiNotFoundError
from . import handle_api_call


class HrmChatbotContractController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/contracts/me/active",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def contract_me_active(self):
        return handle_api_call(
            lambda env: self._active_contract(env), action="contracts.me.active"
        )

    @http.route(
        "/api/hrm/chatbot/v1/contracts/me/expiry",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def contract_me_expiry(self):
        return handle_api_call(
            lambda env: self._contract_expiry(env), action="contracts.me.expiry"
        )

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>/contracts/active",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_contract_active(self, employee_id):
        return handle_api_call(
            lambda env: self._active_contract(env, employee_id),
            action="employees.contracts.active",
        )

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>/contracts/expiry",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_contract_expiry(self, employee_id):
        return handle_api_call(
            lambda env: self._contract_expiry(env, employee_id),
            action="employees.contracts.expiry",
        )

    @http.route(
        "/api/hrm/chatbot/v1/contracts/expiring",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def expiring_contracts(self, **_query_params):
        def callback(env):
            days = env["hrm.chatbot.api.request.service"].get_query_integer(
                "days", default=30, minimum=0, maximum=365
            )
            return env["hrm.contract.service"].list_expiring_contracts(days)

        return handle_api_call(callback, action="contracts.expiring")

    def _active_contract(self, env, employee_id=None):
        result = env["hrm.contract.service"].get_employee_active_contract(employee_id)
        if not result:
            raise ApiNotFoundError(
                "An active contract was not found.", code="ACTIVE_CONTRACT_NOT_FOUND"
            )
        return result

    def _contract_expiry(self, env, employee_id=None):
        result = env["hrm.contract.service"].get_employee_contract_expiry(employee_id)
        if not result:
            raise ApiNotFoundError(
                "An active contract was not found.", code="ACTIVE_CONTRACT_NOT_FOUND"
            )
        return result
