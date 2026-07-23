# -*- coding: utf-8 -*-

import hmac

from odoo import SUPERUSER_ID, api, models
from odoo.http import request

from ..exceptions import ApiAuthenticationError


class HrmChatbotApiAuthService(models.AbstractModel):
    _name = "hrm.chatbot.api.auth.service"
    _description = "HRM Chatbot API Authentication Service"

    _API_KEY_HEADER = "X-HRM-Chatbot-Key"
    _USER_ID_HEADER = "X-Odoo-User-Id"
    _CONFIG_KEY = "hrm_chatbot_api.internal_api_key"

    @api.model
    def validate_internal_api_key(self):
        """Validate the internal key without logging or returning its value."""
        supplied_key = request.httprequest.headers.get(self._API_KEY_HEADER, "")
        configured_key = (
            self.env["ir.config_parameter"].sudo().get_param(self._CONFIG_KEY, "")
        )
        if not configured_key or not supplied_key:
            raise ApiAuthenticationError("Internal API authentication failed.")
        if not hmac.compare_digest(str(supplied_key), str(configured_key)):
            raise ApiAuthenticationError("Internal API authentication failed.")
        return True

    @api.model
    def get_requested_user(self):
        raw_user_id = request.httprequest.headers.get(self._USER_ID_HEADER)
        if not raw_user_id:
            raise ApiAuthenticationError(
                "The X-Odoo-User-Id header is required.",
                code="ODOO_USER_REQUIRED",
            )
        try:
            user_id = int(raw_user_id)
        except (TypeError, ValueError) as error:
            raise ApiAuthenticationError(
                "The X-Odoo-User-Id header must be an integer.",
                code="INVALID_ODOO_USER",
            ) from error
        if user_id <= 0 or user_id == SUPERUSER_ID:
            raise ApiAuthenticationError(
                "The requested Odoo user is invalid.",
                code="INVALID_ODOO_USER",
            )

        user_model = self.env["res.users"].with_user(user_id)
        user = user_model.browse(user_id).exists()
        if not user or not user.active:
            raise ApiAuthenticationError(
                "The requested Odoo user does not exist or is inactive.",
                code="INVALID_ODOO_USER",
            )
        return user

    @api.model
    def build_user_environment(self, user):
        """Return a non-sudo environment restricted to the user's main company."""
        user.ensure_one()
        context = dict(self.env.context)
        context.update(
            {
                "allowed_company_ids": [user.company_id.id],
                "lang": user.lang or "en_US",
                "tz": user.tz or "UTC",
            }
        )
        return self.env(user=user, context=context, su=False)
