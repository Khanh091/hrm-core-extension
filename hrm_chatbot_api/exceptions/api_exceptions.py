# -*- coding: utf-8 -*-


class HrmChatbotApiError(Exception):
    """Base exception exposed as a normalized API error."""

    code = "HRM_CHATBOT_API_ERROR"
    http_status = 400

    def __init__(self, message, *, code=None, details=None, http_status=None):
        super().__init__(message)
        self.message = message
        self.code = code or self.code
        self.details = details or {}
        self.http_status = http_status or self.http_status


class ApiAuthenticationError(HrmChatbotApiError):
    code = "API_AUTHENTICATION_FAILED"
    http_status = 401


class ApiPermissionError(HrmChatbotApiError):
    code = "API_PERMISSION_DENIED"
    http_status = 403


class ApiValidationError(HrmChatbotApiError):
    code = "API_VALIDATION_ERROR"
    http_status = 422


class ApiNotFoundError(HrmChatbotApiError):
    code = "RESOURCE_NOT_FOUND"
    http_status = 404


class ApiConflictError(HrmChatbotApiError):
    code = "RESOURCE_CONFLICT"
    http_status = 409
