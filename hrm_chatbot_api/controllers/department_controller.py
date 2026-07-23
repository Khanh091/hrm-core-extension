# -*- coding: utf-8 -*-

from odoo import http

from ..exceptions import ApiValidationError
from . import handle_api_call


class HrmChatbotDepartmentController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/departments/hierarchy",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def department_hierarchy(self, **_query_params):
        def callback(env):
            parser = env["hrm.chatbot.api.request.service"]
            root_id = parser.get_query_integer(
                "root_department_id", default=None, minimum=1
            )
            return env[
                "hrm.chatbot.department.query.service"
            ].get_department_hierarchy(root_id)

        return handle_api_call(callback, action="departments.hierarchy")

    @http.route(
        "/api/hrm/chatbot/v1/departments",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def departments(self, **_query_params):
        def callback(env):
            active_only = env[
                "hrm.chatbot.api.request.service"
            ].get_query_boolean("active_only", default=True)
            return env["hrm.chatbot.department.query.service"].list_departments(
                active_only=active_only
            )

        return handle_api_call(callback, action="departments.list")

    @http.route(
        "/api/hrm/chatbot/v1/departments/<int:department_id>",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def department_detail(self, department_id):
        return handle_api_call(
            lambda env: env[
                "hrm.chatbot.department.query.service"
            ].get_department_detail(department_id),
            action="departments.detail",
        )

    @http.route(
        "/api/hrm/chatbot/v1/departments/<int:department_id>/manager",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def department_manager(self, department_id):
        return handle_api_call(
            lambda env: env[
                "hrm.chatbot.department.query.service"
            ].get_department_manager(department_id),
            action="departments.manager",
        )

    @http.route(
        "/api/hrm/chatbot/v1/departments/<int:department_id>/children",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def department_children(self, department_id):
        return handle_api_call(
            lambda env: env[
                "hrm.chatbot.department.query.service"
            ].get_department_children(department_id),
            action="departments.children",
        )

    @http.route(
        "/api/hrm/chatbot/v1/departments/<int:department_id>/jobs",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def department_jobs(self, department_id):
        return handle_api_call(
            lambda env: env[
                "hrm.chatbot.department.query.service"
            ].list_department_jobs(department_id),
            action="departments.jobs",
        )

    @http.route(
        "/api/hrm/chatbot/v1/departments/<int:department_id>/employees",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def department_employees(self, department_id, **_query_params):
        def callback(env):
            include_children = env[
                "hrm.chatbot.api.request.service"
            ].get_query_boolean("include_children", default=False)
            if include_children:
                raise ApiValidationError(
                    "Including child departments is not supported by the core service.",
                    code="INCLUDE_CHILDREN_NOT_SUPPORTED",
                )
            department = env[
                "hrm.chatbot.department.query.service"
            ].get_department_detail(department_id)
            employees = env["hrm.employee.service"].list_department_employees(
                department_id
            )
            return {
                "department": {
                    "id": department["id"],
                    "name": department["name"],
                },
                "total": len(employees),
                "employees": employees,
            }

        return handle_api_call(callback, action="departments.employees")
