# -*- coding: utf-8 -*-
{
    "name": "HRM Core Extension",
    "summary": "Core HRM extensions and reusable services for Odoo 17",
    "version": "17.0.1.0.0",
    "category": "Human Resources",
    "license": "LGPL-3",
    "depends": [
        "hr",
        "hr_contract",
        "hr_holidays",
        "hr_attendance",
        "mail",
    ],
    "data": [
        "security/hrm_security.xml",
        "security/ir.model.access.csv",
        "data/employee_sequence.xml",
        "data/leave_type_data.xml",
        "data/contract_cron.xml",
        "views/hr_employee_views.xml",
        "views/hr_department_views.xml",
        "views/hr_contract_views.xml",
        "views/hr_leave_views.xml",
        "views/hrm_menus.xml",
    ],
    "demo": [
        "data/hrm_demo_data.xml",
    ],
    "application": True,
    "installable": True,
}
