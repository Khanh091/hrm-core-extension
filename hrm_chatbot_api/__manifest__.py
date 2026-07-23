# -*- coding: utf-8 -*-
{
    "name": "HRM Chatbot API",
    "version": "17.0.1.0.0",
    "category": "Human Resources",
    "summary": "Internal API layer for the HRM AI chatbot",
    "description": """
Internal HTTP/JSON API that connects a trusted AI service to the reusable
HRM service layer while preserving Odoo user access rights and record rules.
    """,
    "depends": [
        "base",
        "web",
        "hr",
        "hr_contract",
        "hr_holidays",
        "hr_attendance",
        "hrm_core_extension",
    ],
    "data": [
        "security/ir.model.access.csv",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
