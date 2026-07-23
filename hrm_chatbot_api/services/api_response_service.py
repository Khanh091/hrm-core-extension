# -*- coding: utf-8 -*-

import logging
import time

from odoo import api, models
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from ..exceptions import HrmChatbotApiError

_logger = logging.getLogger(__name__)


class HrmChatbotApiResponseService(models.AbstractModel):
    _name = "hrm.chatbot.api.response.service"
    _description = "HRM Chatbot API Response Service"

    @api.model
    def handle_api_call(self, callback, *, action, require_user=True):
        started_at = time.monotonic()
        user_id = None
        try:
            auth_service = self.env["hrm.chatbot.api.auth.service"]
            auth_service.validate_internal_api_key()
            callback_env = self.env
            if require_user:
                user = auth_service.get_requested_user()
                user_id = user.id
                callback_env = auth_service.build_user_environment(user)
            with self.env.cr.savepoint():
                data = callback(callback_env)
            elapsed_ms = round((time.monotonic() - started_at) * 1000, 2)
            _logger.info(
                "HRM chatbot API success action=%s user_id=%s elapsed_ms=%s",
                action,
                user_id,
                elapsed_ms,
            )
            return self.success(data)
        except HrmChatbotApiError as error:
            self._log_expected_failure(action, user_id, error.code)
            return self.failure(
                error.code,
                error.message,
                error.details,
                status=error.http_status,
            )
        except AccessError:
            self._log_expected_failure(action, user_id, "API_PERMISSION_DENIED")
            return self.failure(
                "API_PERMISSION_DENIED",
                "You do not have permission to perform this operation.",
                status=403,
            )
        except MissingError:
            self._log_expected_failure(action, user_id, "RESOURCE_NOT_FOUND")
            return self.failure(
                "RESOURCE_NOT_FOUND",
                "The requested resource was not found.",
                status=404,
            )
        except ValidationError as error:
            self._log_expected_failure(action, user_id, "BUSINESS_VALIDATION_ERROR")
            return self.failure(
                "BUSINESS_VALIDATION_ERROR",
                str(error),
                status=422,
            )
        except UserError as error:
            self._log_expected_failure(action, user_id, "BUSINESS_ERROR")
            return self.failure("BUSINESS_ERROR", str(error), status=400)
        except Exception:
            _logger.exception(
                "Unexpected HRM chatbot API error action=%s user_id=%s",
                action,
                user_id,
            )
            return self.failure(
                "INTERNAL_SERVER_ERROR",
                "An unexpected server error occurred.",
                status=500,
            )

    @api.model
    def success(self, data, status=200):
        return request.make_json_response(
            {"success": True, "data": data, "error": None}, status=status
        )

    @api.model
    def failure(self, code, message, details=None, status=400):
        return request.make_json_response(
            {
                "success": False,
                "data": None,
                "error": {
                    "code": code,
                    "message": message,
                    "details": details or {},
                },
            },
            status=status,
        )

    @api.model
    def _log_expected_failure(self, action, user_id, error_code):
        _logger.warning(
            "HRM chatbot API failure action=%s user_id=%s code=%s",
            action,
            user_id,
            error_code,
        )
