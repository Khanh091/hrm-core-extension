from json import JSONDecodeError
import logging

from odoo import http
from odoo.http import Response, request

from ..models.chatbot_client_service import ChatbotClientError


_logger = logging.getLogger(__name__)


class HrmChatbotController(http.Controller):
    _STREAM_FIELDS = {"message", "conversation_id"}

    @http.route(
        "/hrm_chatbot_web/config",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def chatbot_config(self):
        try:
            config = request.env["hrm.chatbot.web.client.service"].get_fastapi_config()
            return {"success": True, "data": {"enabled": config["enabled"]}, "error": None}
        except ChatbotClientError as exc:
            return self._error_response(exc)
        except Exception:
            _logger.exception("Unable to load chatbot configuration uid=%s", request.env.uid)
            return self._unexpected_error()

    @http.route(
        "/hrm_chatbot_web/chat",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def chat(self, message=None, conversation_id=None, **kwargs):
        uid = request.env.uid
        if uid <= 1:
            return self._error_response(
                ChatbotClientError(
                    "SUPERUSER_NOT_ALLOWED",
                    "Tài khoản quản trị hệ thống (UID 1) không được phép sử dụng chatbot.",
                    403,
                )
            )
        if not isinstance(message, str) or not message.strip():
            return self._error_response(
                ChatbotClientError(
                    "INVALID_MESSAGE", "Nội dung tin nhắn không được để trống.", 400
                )
            )
        if len(message) > 4000:
            return self._error_response(
                ChatbotClientError(
                    "MESSAGE_TOO_LONG", "Tin nhắn không được vượt quá 4000 ký tự.", 400
                )
            )
        if conversation_id is not None and (
            not isinstance(conversation_id, str) or len(conversation_id) > 128
        ):
            return self._error_response(
                ChatbotClientError(
                    "INVALID_CONVERSATION_ID", "Mã hội thoại không hợp lệ.", 400
                )
            )

        try:
            data = request.env["hrm.chatbot.web.client.service"].send_message(
                message.strip(), conversation_id=conversation_id
            )
            return {"success": True, "data": data, "error": None}
        except ChatbotClientError as exc:
            return self._error_response(exc)
        except Exception:
            _logger.exception("Unexpected chatbot proxy error uid=%s", uid)
            return self._unexpected_error()

    @http.route(
        "/hrm_chatbot_web/chat/stream",
        type="http",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def chat_stream(self, **_kwargs):
        uid = request.env.uid
        try:
            message, conversation_id = self._parse_stream_request(uid)
            stream = request.env[
                "hrm.chatbot.web.client.service"
            ].stream_message(message, conversation_id=conversation_id)
            return Response(
                stream,
                status=200,
                headers=[
                    ("Content-Type", "text/event-stream; charset=utf-8"),
                    ("Cache-Control", "no-cache, no-transform"),
                    ("X-Accel-Buffering", "no"),
                ],
                direct_passthrough=True,
            )
        except ChatbotClientError as exc:
            return self._http_error_response(exc)
        except (JSONDecodeError, UnicodeDecodeError):
            return self._http_error_response(
                ChatbotClientError(
                    "INVALID_JSON", "Nội dung request JSON không hợp lệ.", 400
                )
            )
        except Exception:
            _logger.exception("Unexpected chatbot stream proxy error uid=%s", uid)
            return self._http_error_response(
                ChatbotClientError(
                    "CHATBOT_INTERNAL_ERROR",
                    "Không thể xử lý yêu cầu chatbot lúc này.",
                    503,
                )
            )

    def _parse_stream_request(self, uid):
        if uid <= 1:
            raise ChatbotClientError(
                "SUPERUSER_NOT_ALLOWED",
                "Tài khoản quản trị hệ thống (UID 1) không được phép sử dụng chatbot.",
                403,
            )
        data = request.get_json_data()
        if not isinstance(data, dict):
            raise ChatbotClientError(
                "INVALID_JSON", "JSON body phải là một object.", 400
            )
        unknown_fields = sorted(set(data) - self._STREAM_FIELDS)
        if unknown_fields:
            raise ChatbotClientError(
                "UNSUPPORTED_FIELDS",
                "Request chứa field không được hỗ trợ.",
                400,
            )
        message = data.get("message")
        if not isinstance(message, str) or not message.strip():
            raise ChatbotClientError(
                "INVALID_MESSAGE", "Nội dung tin nhắn không được để trống.", 400
            )
        message = message.strip()
        if len(message) > 4000:
            raise ChatbotClientError(
                "MESSAGE_TOO_LONG", "Tin nhắn không được vượt quá 4000 ký tự.", 400
            )
        conversation_id = data.get("conversation_id")
        if conversation_id is not None and (
            not isinstance(conversation_id, str)
            or not conversation_id.strip()
            or len(conversation_id) > 128
        ):
            raise ChatbotClientError(
                "INVALID_CONVERSATION_ID", "Mã hội thoại không hợp lệ.", 400
            )
        return message, conversation_id.strip() if conversation_id else None

    @classmethod
    def _http_error_response(cls, error):
        return request.make_json_response(
            cls._error_response(error), status=error.http_status
        )

    @staticmethod
    def _error_response(error):
        return {
            "success": False,
            "data": None,
            "error": {
                "code": error.code,
                "message": error.message,
                "http_status": error.http_status,
            },
        }

    @staticmethod
    def _unexpected_error():
        return {
            "success": False,
            "data": None,
            "error": {
                "code": "CHATBOT_INTERNAL_ERROR",
                "message": "Không thể xử lý yêu cầu chatbot lúc này.",
                "http_status": 503,
            },
        }
