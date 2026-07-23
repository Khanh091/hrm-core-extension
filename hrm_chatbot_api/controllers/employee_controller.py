# -*- coding: utf-8 -*-

from odoo import http

from ..exceptions import ApiNotFoundError
from . import handle_api_call


class HrmChatbotEmployeeController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/employees/me",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_me(self):
        def callback(env):
            result = env["hrm.employee.service"].get_employee_basic_info()
            if not result:
                raise ApiNotFoundError(
                    "No employee is linked to the requested user.",
                    code="EMPLOYEE_NOT_FOUND",
                )
            return result

        return handle_api_call(callback, action="employees.me")

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_detail(self, employee_id):
        def callback(env):
            result = env["hrm.employee.service"].get_employee_basic_info(employee_id)
            if not result:
                raise ApiNotFoundError(
                    "Employee was not found.", code="EMPLOYEE_NOT_FOUND"
                )
            return result

        return handle_api_call(callback, action="employees.detail")
