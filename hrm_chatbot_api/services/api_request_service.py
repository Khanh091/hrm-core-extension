# -*- coding: utf-8 -*-

from datetime import date
from json import JSONDecodeError

from odoo import api, models
from odoo.http import request

from ..exceptions import ApiValidationError


class HrmChatbotApiRequestService(models.AbstractModel):
    _name = "hrm.chatbot.api.request.service"
    _description = "HRM Chatbot API Request Parser"

    @api.model
    def get_json_body(self):
        try:
            data = request.get_json_data()
        except (JSONDecodeError, UnicodeDecodeError) as error:
            raise ApiValidationError(
                "Request body must contain valid JSON.",
                code="INVALID_JSON_BODY",
                http_status=400,
            ) from error
        if not isinstance(data, dict):
            raise ApiValidationError(
                "JSON request body must be an object.",
                code="INVALID_JSON_BODY",
                http_status=400,
            )
        return data

    @api.model
    def reject_unknown_fields(self, data, allowed_fields):
        unknown = sorted(set(data) - set(allowed_fields))
        if unknown:
            raise ApiValidationError(
                "Request contains unsupported fields.",
                code="UNSUPPORTED_FIELDS",
                details={"fields": unknown},
            )

    @api.model
    def get_required_string(self, data, field_name):
        if field_name not in data:
            self._raise_required(field_name)
        value = data[field_name]
        if not isinstance(value, str) or not value.strip():
            self._raise_type(field_name, "a non-empty string")
        return value.strip()

    @api.model
    def get_optional_string(self, data, field_name, default=None):
        value = data.get(field_name, default)
        if value is None:
            return None
        if not isinstance(value, str):
            self._raise_type(field_name, "a string or null")
        value = value.strip()
        return value or None

    @api.model
    def get_optional_integer(
        self, data, field_name, default=None, minimum=None, maximum=None
    ):
        value = data.get(field_name, default)
        if value is None:
            return None
        return self.parse_integer(value, field_name, minimum, maximum)

    @api.model
    def get_required_integer(self, data, field_name, minimum=None, maximum=None):
        if field_name not in data or data[field_name] is None:
            self._raise_required(field_name)
        return self.parse_integer(data[field_name], field_name, minimum, maximum)

    @api.model
    def get_optional_boolean(self, data, field_name, default=None):
        value = data.get(field_name, default)
        if value is None:
            return None
        return self.parse_boolean(value, field_name)

    @api.model
    def get_optional_date(self, data, field_name, default=None):
        value = data.get(field_name, default)
        if value is None:
            return None
        return self.parse_date(value, field_name)

    @api.model
    def get_required_date(self, data, field_name):
        if field_name not in data or data[field_name] is None:
            self._raise_required(field_name)
        return self.parse_date(data[field_name], field_name)

    @api.model
    def get_query_integer(
        self, field_name, default=None, minimum=None, maximum=None
    ):
        value = request.httprequest.args.get(field_name)
        if value in (None, ""):
            return default
        return self.parse_integer(value, field_name, minimum, maximum)

    @api.model
    def get_query_boolean(self, field_name, default=None):
        value = request.httprequest.args.get(field_name)
        if value in (None, ""):
            return default
        return self.parse_boolean(value, field_name)

    @api.model
    def get_query_date(self, field_name, default=None):
        value = request.httprequest.args.get(field_name)
        if value in (None, ""):
            return default
        return self.parse_date(value, field_name)

    @api.model
    def parse_integer(self, value, field_name, minimum=None, maximum=None):
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            self._raise_type(field_name, "an integer")
        try:
            result = int(value)
        except (TypeError, ValueError) as error:
            raise ApiValidationError(
                f"Field '{field_name}' must be an integer.",
                details={"field": field_name},
            ) from error
        if minimum is not None and result < minimum:
            self._raise_range(field_name, minimum, maximum)
        if maximum is not None and result > maximum:
            self._raise_range(field_name, minimum, maximum)
        return result

    @api.model
    def parse_boolean(self, value, field_name):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1"}:
                return True
            if normalized in {"false", "0"}:
                return False
        raise ApiValidationError(
            f"Field '{field_name}' must be a boolean.",
            details={"field": field_name},
        )

    @api.model
    def parse_date(self, value, field_name):
        if not isinstance(value, str):
            self._raise_type(field_name, "an ISO date string")
        try:
            return date.fromisoformat(value)
        except ValueError as error:
            raise ApiValidationError(
                f"Field '{field_name}' must use YYYY-MM-DD format.",
                details={"field": field_name},
            ) from error

    def _raise_required(self, field_name):
        raise ApiValidationError(
            f"Field '{field_name}' is required.",
            code="REQUIRED_FIELD_MISSING",
            details={"field": field_name},
        )

    def _raise_type(self, field_name, expected):
        raise ApiValidationError(
            f"Field '{field_name}' must be {expected}.",
            details={"field": field_name},
        )

    def _raise_range(self, field_name, minimum, maximum):
        details = {"field": field_name, "minimum": minimum, "maximum": maximum}
        raise ApiValidationError(
            f"Field '{field_name}' is outside the allowed range.",
            details=details,
        )
