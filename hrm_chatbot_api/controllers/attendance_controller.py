# -*- coding: utf-8 -*-

from odoo import http

from ..exceptions import ApiValidationError
from . import handle_api_call


class HrmChatbotAttendanceController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/attendances/me/open",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def attendance_me_open(self):
        return handle_api_call(
            lambda env: env[
                "hrm.attendance.service"
            ].get_employee_open_attendance(),
            action="attendances.me.open",
        )

    @http.route(
        "/api/hrm/chatbot/v1/attendances/me/summary",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def attendance_me_summary(self, **_query_params):
        return handle_api_call(
            lambda env: self._attendance_summary(env),
            action="attendances.me.summary",
        )

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>/attendances/open",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_attendance_open(self, employee_id):
        return handle_api_call(
            lambda env: env[
                "hrm.attendance.service"
            ].get_employee_open_attendance(employee_id),
            action="employees.attendances.open",
        )

    @http.route(
        "/api/hrm/chatbot/v1/employees/<int:employee_id>/attendances/summary",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def employee_attendance_summary(self, employee_id, **_query_params):
        return handle_api_call(
            lambda env: self._attendance_summary(env, employee_id),
            action="employees.attendances.summary",
        )

    def _attendance_summary(self, env, employee_id=None):
        parser = env["hrm.chatbot.api.request.service"]
        date_from = parser.get_query_date("date_from")
        date_to = parser.get_query_date("date_to")
        if date_from and date_to and date_to < date_from:
            raise ApiValidationError(
                "date_to cannot be earlier than date_from.",
                code="INVALID_DATE_RANGE",
            )
        return env["hrm.attendance.service"].get_employee_attendance_summary(
            employee_id=employee_id,
            date_from=date_from,
            date_to=date_to,
        )
