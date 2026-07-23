# -*- coding: utf-8 -*-

from odoo import api, models

from ..exceptions import ApiNotFoundError


class HrmChatbotDepartmentQueryService(models.AbstractModel):
    _name = "hrm.chatbot.department.query.service"
    _description = "HRM Chatbot Department Query Service"

    _MAX_HIERARCHY_DEPTH = 20

    @api.model
    def list_departments(self, active_only=True):
        domain = [("active", "=", True)] if active_only else []
        departments = self.env["hr.department"].search(
            domain, order="complete_name, id"
        )
        return [self._serialize_department(item) for item in departments]

    @api.model
    def get_department_detail(self, department_id):
        department = self._get_department(department_id)
        return self._serialize_department(department, include_description=True)

    @api.model
    def get_department_manager(self, department_id):
        department = self._get_department(department_id)
        if not department.manager_id:
            return None
        manager = self.env["hr.employee"].search(
            [("id", "=", department.manager_id.id)], limit=1
        )
        if not manager:
            return None
        return {
            "id": manager.id,
            "employee_code": manager.employee_code,
            "name": manager.name,
        }

    @api.model
    def get_department_children(self, department_id):
        department = self._get_department(department_id)
        children = self.env["hr.department"].search(
            [("parent_id", "=", department.id)], order="name, id"
        )
        return [self._serialize_department(item) for item in children]

    @api.model
    def get_department_hierarchy(self, root_department_id=None):
        if root_department_id:
            roots = self._get_department(root_department_id)
        else:
            roots = self.env["hr.department"].search(
                [("parent_id", "=", False), ("active", "=", True)],
                order="name, id",
            )
        visited = set()
        return [self._serialize_tree(root, visited, 0) for root in roots]

    @api.model
    def list_department_jobs(self, department_id):
        department = self._get_department(department_id)
        jobs = self.env["hr.job"].search(
            [("department_id", "=", department.id)], order="name, id"
        )
        return [
            {
                "id": job.id,
                "name": job.name,
                "department": {"id": department.id, "name": department.name},
            }
            for job in jobs
        ]

    @api.model
    def _get_department(self, department_id):
        department = self.env["hr.department"].browse(department_id).exists()
        if not department:
            raise ApiNotFoundError(
                "Department was not found.", code="DEPARTMENT_NOT_FOUND"
            )
        department.check_access_rights("read")
        department.check_access_rule("read")
        return department

    @api.model
    def _serialize_department(self, department, include_description=False):
        result = {
            "id": department.id,
            "department_code": department.department_code,
            "name": department.name,
            "complete_name": department.complete_name,
            "company": self._many2one(department.company_id),
            "parent": self._many2one(department.parent_id),
        }
        if include_description:
            result["description"] = department.description or None
        return result

    @api.model
    def _serialize_tree(self, department, visited, depth):
        if depth >= self._MAX_HIERARCHY_DEPTH or department.id in visited:
            return {
                "id": department.id,
                "department_code": department.department_code,
                "name": department.name,
                "children": [],
                "truncated": True,
            }
        visited.add(department.id)
        children = self.env["hr.department"].search(
            [("parent_id", "=", department.id), ("active", "=", True)],
            order="name, id",
        )
        result = {
            "id": department.id,
            "department_code": department.department_code,
            "name": department.name,
            "children": [
                self._serialize_tree(child, visited, depth + 1) for child in children
            ],
            "truncated": False,
        }
        return result

    @api.model
    def _many2one(self, record):
        return {"id": record.id, "name": record.name} if record else None
