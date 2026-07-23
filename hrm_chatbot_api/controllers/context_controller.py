# -*- coding: utf-8 -*-

from odoo import http

from . import handle_api_call


class HrmChatbotContextController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/context/me",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def context_me(self):
        def callback(env):
            user = env.user
            employee = env["hrm.employee.service"].get_current_employee()
            employee_context = None
            if employee:
                employee_context = {
                    "id": employee["id"],
                    "employee_code": employee["employee_code"],
                    "name": employee["name"],
                }
            return {
                "user": {"id": user.id, "name": user.name, "login": user.login},
                "employee": employee_context,
                "company": {
                    "id": user.company_id.id,
                    "name": user.company_id.name,
                },
                "language": user.lang or "en_US",
                "timezone": user.tz or "UTC",
            }

        return handle_api_call(callback, action="context.me")
