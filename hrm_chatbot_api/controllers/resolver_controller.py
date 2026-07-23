# -*- coding: utf-8 -*-

from odoo import http

from . import handle_api_call


class HrmChatbotResolverController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/resolvers/employees",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def resolve_employee(self):
        def callback(env):
            parser = env["hrm.chatbot.api.request.service"]
            data = parser.get_json_body()
            parser.reject_unknown_fields(
                data, {"name", "employee_code", "email", "limit"}
            )
            return env["hrm.chatbot.employee.resolver.service"].resolve(
                name=parser.get_optional_string(data, "name"),
                employee_code=parser.get_optional_string(data, "employee_code"),
                email=parser.get_optional_string(data, "email"),
                limit=parser.get_optional_integer(
                    data, "limit", default=5, minimum=1, maximum=20
                ),
            )

        return handle_api_call(callback, action="resolvers.employees")

    @http.route(
        "/api/hrm/chatbot/v1/resolvers/departments",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def resolve_department(self):
        def callback(env):
            parser = env["hrm.chatbot.api.request.service"]
            data = parser.get_json_body()
            parser.reject_unknown_fields(data, {"query", "limit"})
            return env["hrm.chatbot.department.resolver.service"].resolve(
                query=parser.get_required_string(data, "query"),
                limit=parser.get_optional_integer(
                    data, "limit", default=5, minimum=1, maximum=20
                ),
            )

        return handle_api_call(callback, action="resolvers.departments")

    @http.route(
        "/api/hrm/chatbot/v1/resolvers/leave-types",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def resolve_leave_type(self):
        def callback(env):
            parser = env["hrm.chatbot.api.request.service"]
            data = parser.get_json_body()
            parser.reject_unknown_fields(data, {"query", "limit"})
            return env["hrm.chatbot.leave.type.resolver.service"].resolve(
                query=parser.get_required_string(data, "query"),
                limit=parser.get_optional_integer(
                    data, "limit", default=5, minimum=1, maximum=20
                ),
            )

        return handle_api_call(callback, action="resolvers.leave_types")
