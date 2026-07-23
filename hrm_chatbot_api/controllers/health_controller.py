# -*- coding: utf-8 -*-

from odoo import http

from . import handle_api_call


class HrmChatbotHealthController(http.Controller):

    @http.route(
        "/api/hrm/chatbot/v1/health",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    def health(self):
        return handle_api_call(
            lambda env: {
                "status": "ok",
                "module": "hrm_chatbot_api",
                "version": "17.0.1.0.0",
            },
            action="health",
            require_user=False,
        )
