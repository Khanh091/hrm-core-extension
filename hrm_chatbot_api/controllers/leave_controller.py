# -*- coding: utf-8 -*-

from odoo import http

from ..exceptions import ApiConflictError
from . import handle_api_call


class HrmChatbotLeaveController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/leaves/me/balances",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def leave_balances_me(self, **_query_params):
        def callback(env):
            leave_type_id = env[
                "hrm.chatbot.api.request.service"
            ].get_query_integer("leave_type_id", default=None, minimum=1)
            return env["hrm.leave.service"].get_employee_leave_balance(
                leave_type_id=leave_type_id
            )

        return handle_api_call(callback, action="leaves.me.balances")

    @http.route(
        "/api/hrm/chatbot/v1/leaves/me/requests",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def leave_requests_me(self, **_query_params):
        def callback(env):
            limit = env["hrm.chatbot.api.request.service"].get_query_integer(
                "limit", default=20, minimum=1, maximum=100
            )
            return env["hrm.leave.service"].get_employee_leave_requests(limit=limit)

        return handle_api_call(callback, action="leaves.me.requests")

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>/leave-balances",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_leave_balances(self, employee_id, **_query_params):
        def callback(env):
            leave_type_id = env[
                "hrm.chatbot.api.request.service"
            ].get_query_integer("leave_type_id", default=None, minimum=1)
            return env["hrm.leave.service"].get_employee_leave_balance(
                employee_id=employee_id, leave_type_id=leave_type_id
            )

        return handle_api_call(callback, action="employees.leave_balances")

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>/leave-requests",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_leave_requests(self, employee_id, **_query_params):
        def callback(env):
            limit = env["hrm.chatbot.api.request.service"].get_query_integer(
                "limit", default=20, minimum=1, maximum=100
            )
            return env["hrm.leave.service"].get_employee_leave_requests(
                employee_id=employee_id, limit=limit
            )

        return handle_api_call(callback, action="employees.leave_requests")

    @http.route(
        "/api/hrm/chatbot/v1/leave-types",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def leave_types(self):
        return handle_api_call(
            lambda env: env[
                "hrm.chatbot.leave.type.resolver.service"
            ].list_leave_types(),
            action="leave_types.list",
        )

    @http.route(
        "/api/hrm/chatbot/v1/leaves/prepare",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def prepare_leave(self):
        def callback(env):
            values = self._parse_leave_values(env, include_confirmation=False)
            preview = env["hrm.leave.service"].prepare_leave_request(**values)
            preview["requires_confirmation"] = True
            return preview

        return handle_api_call(callback, action="leaves.prepare")

    @http.route(
        "/api/hrm/chatbot/v1/leaves",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def create_leave(self):
        def callback(env):
            values = self._parse_leave_values(env, include_confirmation=True)
            confirmed = values.pop("confirmed")
            if not confirmed:
                raise ApiConflictError(
                    "Explicit confirmation is required before creating time off.",
                    code="CONFIRMATION_REQUIRED",
                )
            leave_service = env["hrm.leave.service"]
            preview = leave_service.prepare_leave_request(**values)
            if not preview["can_create"]:
                raise ApiConflictError(
                    "The time off request cannot be created.",
                    code="LEAVE_REQUEST_CONFLICT",
                    details={"warnings": preview["warnings"]},
                )
            result = leave_service.create_leave_request(**values)
            leave = env["hr.leave"].browse(result["id"]).exists()
            leave.write({"chatbot_created": True})
            result["chatbot_created"] = True
            return result

        return handle_api_call(callback, action="leaves.create")

    def _parse_leave_values(self, env, include_confirmation):
        parser = env["hrm.chatbot.api.request.service"]
        data = parser.get_json_body()
        allowed_fields = {
            "employee_id",
            "leave_type_id",
            "date_from",
            "date_to",
            "reason",
        }
        if include_confirmation:
            allowed_fields.add("confirmed")
        parser.reject_unknown_fields(data, allowed_fields)
        values = {
            "employee_id": parser.get_optional_integer(
                data, "employee_id", default=None, minimum=1
            ),
            "leave_type_id": parser.get_required_integer(
                data, "leave_type_id", minimum=1
            ),
            "date_from": parser.get_required_date(data, "date_from"),
            "date_to": parser.get_required_date(data, "date_to"),
            "reason": parser.get_optional_string(data, "reason"),
        }
        if include_confirmation:
            values["confirmed"] = parser.get_optional_boolean(
                data, "confirmed", default=False
            )
        return values
