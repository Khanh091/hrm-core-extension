# -*- coding: utf-8 -*-

from odoo.http import request


def handle_api_call(callback, *, action, require_user=True):
    return request.env["hrm.chatbot.api.response.service"].handle_api_call(
        callback, action=action, require_user=require_user
    )


from . import attendance_controller
from . import context_controller
from . import contract_controller
from . import department_controller
from . import employee_controller
from . import health_controller
from . import leave_controller
from . import resolver_controller
