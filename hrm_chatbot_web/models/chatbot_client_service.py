import json
import logging
import time
from urllib.parse import urlparse

import requests

from odoo import models


_logger = logging.getLogger(__name__)


class ChatbotClientError(Exception):
    """Safe error that may be returned to the authenticated web client."""

    def __init__(self, code, message, http_status):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class HrmChatbotWebClientService(models.AbstractModel):
    _name = "hrm.chatbot.web.client.service"
    _description = "HRM Chatbot FastAPI Client"

    _STATUS_MESSAGES = {
        400: "Dữ liệu gửi không hợp lệ.",
        403: "Bạn không có quyền thực hiện yêu cầu này.",
        404: "Không tìm thấy dữ liệu được yêu cầu.",
        409: "Yêu cầu cần được làm rõ hoặc đang bị xung đột.",
        422: "Yêu cầu không đáp ứng quy tắc nghiệp vụ.",
        502: "Dịch vụ chatbot trả về phản hồi không hợp lệ.",
        503: "Dịch vụ chatbot hoặc một dịch vụ phụ thuộc đang không khả dụng.",
        504: "Dịch vụ chatbot xử lý quá thời gian cho phép.",
    }

    def get_fastapi_config(self):
        parameters = self.env["ir.config_parameter"].sudo()
        enabled_value = parameters.get_param("hrm_chatbot_web.enabled", "True")
        base_url = (
            parameters.get_param(
                "hrm_chatbot_web.fastapi_base_url", "http://localhost:8000"
            )
            or ""
        ).strip().rstrip("/")
        legacy_timeout = parameters.get_param(
            "hrm_chatbot_web.fastapi_timeout", "300"
        )
        connect_timeout_value = parameters.get_param(
            "hrm_chatbot_web.fastapi_connect_timeout", "10"
        )
        stream_timeout_value = parameters.get_param(
            "hrm_chatbot_web.fastapi_stream_timeout", legacy_timeout
        )

        enabled = str(enabled_value).strip().lower() in ("1", "true", "yes", "on")
        parsed_url = urlparse(base_url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            raise ChatbotClientError(
                "CHATBOT_CONFIGURATION_ERROR",
                "Địa chỉ FastAPI chưa được cấu hình hợp lệ.",
                503,
            )

        connect_timeout = self._parse_timeout(
            connect_timeout_value, default=10, minimum=1, maximum=60
        )
        stream_timeout = self._parse_timeout(
            stream_timeout_value, default=300, minimum=1, maximum=3600
        )

        return {
            "enabled": enabled,
            "base_url": base_url,
            "connect_timeout": connect_timeout,
            "stream_timeout": stream_timeout,
            "timeout": stream_timeout,
        }

    def send_message(self, message, conversation_id=None):
        if self.env.uid <= 1:
            raise ChatbotClientError(
                "SUPERUSER_NOT_ALLOWED",
                "Tài khoản quản trị hệ thống (UID 1) không được phép sử dụng chatbot.",
                403,
            )
        config = self.get_fastapi_config()
        if not config["enabled"]:
            raise ChatbotClientError(
                "CHATBOT_DISABLED", "Trợ lý HRM hiện đang bị tắt.", 503
            )

        payload = {
            "message": message,
            "odoo_user_id": self.env.uid,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        started_at = time.monotonic()
        try:
            response = requests.post(
                "%s/api/v1/chat" % config["base_url"],
                json=payload,
                timeout=(config["connect_timeout"], config["stream_timeout"]),
            )
        except requests.Timeout as exc:
            self._log_transport_error("timeout", started_at)
            raise ChatbotClientError(
                "FASTAPI_TIMEOUT", self._STATUS_MESSAGES[504], 504
            ) from exc
        except requests.ConnectionError as exc:
            self._log_transport_error("unavailable", started_at)
            raise ChatbotClientError(
                "FASTAPI_UNAVAILABLE", self._STATUS_MESSAGES[503], 503
            ) from exc
        except requests.RequestException as exc:
            self._log_transport_error("request_error", started_at)
            raise ChatbotClientError(
                "FASTAPI_UNAVAILABLE", self._STATUS_MESSAGES[503], 503
            ) from exc

        return self._validate_fastapi_response(response, started_at)

    def stream_message(self, message, conversation_id=None):
        """Open FastAPI SSE and return an unbuffered, close-safe iterator."""
        if self.env.uid <= 1:
            raise ChatbotClientError(
                "SUPERUSER_NOT_ALLOWED",
                "Tài khoản quản trị hệ thống (UID 1) không được phép sử dụng chatbot.",
                403,
            )
        config = self.get_fastapi_config()
        if not config["enabled"]:
            raise ChatbotClientError(
                "CHATBOT_DISABLED", "Trợ lý HRM hiện đang bị tắt.", 503
            )

        payload = {"message": message, "odoo_user_id": self.env.uid}
        if conversation_id:
            payload["conversation_id"] = conversation_id

        started_at = time.monotonic()
        try:
            upstream = requests.post(
                "%s/api/v1/chat/stream" % config["base_url"],
                json=payload,
                stream=True,
                timeout=(config["connect_timeout"], config["stream_timeout"]),
            )
        except requests.Timeout as exc:
            self._log_transport_error("stream_connect_timeout", started_at)
            raise ChatbotClientError(
                "FASTAPI_TIMEOUT", self._STATUS_MESSAGES[504], 504
            ) from exc
        except requests.ConnectionError as exc:
            self._log_transport_error("stream_unavailable", started_at)
            raise ChatbotClientError(
                "FASTAPI_UNAVAILABLE", self._STATUS_MESSAGES[503], 503
            ) from exc
        except requests.RequestException as exc:
            self._log_transport_error("stream_request_error", started_at)
            raise ChatbotClientError(
                "FASTAPI_UNAVAILABLE", self._STATUS_MESSAGES[503], 503
            ) from exc

        try:
            self._validate_stream_response(upstream, started_at)
        except Exception:
            upstream.close()
            raise
        return self._iter_stream(upstream, started_at)

    def _validate_stream_response(self, response, started_at):
        content_type = (response.headers.get("content-type") or "").lower()
        if not 200 <= response.status_code < 300:
            error = self._safe_upstream_error(response)
            mapped_status = (
                response.status_code
                if response.status_code in self._STATUS_MESSAGES
                else 503
            )
            _logger.warning(
                "FastAPI stream rejected uid=%s status=%s latency_ms=%s",
                self.env.uid,
                response.status_code,
                self._latency_ms(started_at),
            )
            raise ChatbotClientError(
                error.get("code") or "FASTAPI_HTTP_%s" % response.status_code,
                error.get("message") or self._STATUS_MESSAGES[mapped_status],
                mapped_status,
            )
        if "text/event-stream" not in content_type:
            _logger.warning(
                "Invalid FastAPI stream content type uid=%s content_type=%s",
                self.env.uid,
                content_type,
            )
            raise ChatbotClientError(
                "FASTAPI_INVALID_STREAM", self._STATUS_MESSAGES[502], 502
            )

    def _iter_stream(self, upstream, started_at):
        try:
            for chunk in upstream.iter_content(
                chunk_size=None,
                decode_unicode=False,
            ):
                if chunk:
                    yield chunk
        except GeneratorExit:
            _logger.info("Chatbot browser disconnected uid=%s", self.env.uid)
            raise
        except requests.Timeout:
            self._log_transport_error("stream_timeout", started_at)
            yield self._sse_error(
                "FASTAPI_TIMEOUT", self._STATUS_MESSAGES[504], retryable=True
            )
        except requests.RequestException:
            self._log_transport_error("stream_interrupted", started_at)
            yield self._sse_error(
                "FASTAPI_STREAM_INTERRUPTED",
                "Phản hồi từ chatbot bị gián đoạn.",
                retryable=True,
            )
        except Exception:
            _logger.exception("Unexpected FastAPI stream error uid=%s", self.env.uid)
            yield self._sse_error(
                "FASTAPI_STREAM_ERROR",
                "Phản hồi từ chatbot bị gián đoạn.",
                retryable=True,
            )
        finally:
            upstream.close()
            _logger.info(
                "FastAPI stream closed uid=%s latency_ms=%s",
                self.env.uid,
                self._latency_ms(started_at),
            )

    @staticmethod
    def _safe_upstream_error(response):
        try:
            payload = response.json()
        except ValueError:
            return {}
        if not isinstance(payload, dict):
            return {}
        error = payload.get("error")
        if not isinstance(error, dict):
            return {}
        return {
            "code": error.get("code") if isinstance(error.get("code"), str) else None,
            "message": (
                error.get("message")
                if isinstance(error.get("message"), str)
                else None
            ),
        }

    @staticmethod
    def _sse_error(code, message, retryable=False):
        payload = json.dumps(
            {"code": code, "message": message, "retryable": retryable},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return ("event: error\ndata: %s\n\n" % payload).encode("utf-8")

    @staticmethod
    def _parse_timeout(value, default, minimum, maximum):
        try:
            timeout = int(value)
        except (TypeError, ValueError):
            timeout = default
        if not minimum <= timeout <= maximum:
            raise ChatbotClientError(
                "CHATBOT_CONFIGURATION_ERROR",
                "Cấu hình timeout FastAPI không hợp lệ.",
                503,
            )
        return timeout

    def _validate_fastapi_response(self, response, started_at=None):
        latency_ms = self._latency_ms(started_at)
        try:
            envelope = response.json()
        except ValueError as exc:
            _logger.warning(
                "Invalid FastAPI JSON uid=%s status=%s latency_ms=%s",
                self.env.uid,
                response.status_code,
                latency_ms,
            )
            raise ChatbotClientError(
                "FASTAPI_INVALID_RESPONSE", self._STATUS_MESSAGES[502], 502
            ) from exc

        request_id = self._extract_request_id(envelope)
        if not 200 <= response.status_code < 300:
            mapped_status = response.status_code if response.status_code in self._STATUS_MESSAGES else 503
            error = envelope.get("error") if isinstance(envelope, dict) else None
            upstream_code = error.get("code") if isinstance(error, dict) else None
            upstream_message = error.get("message") if isinstance(error, dict) else None
            upstream_code = upstream_code if isinstance(upstream_code, str) else None
            upstream_message = upstream_message if isinstance(upstream_message, str) else None
            _logger.warning(
                "FastAPI request failed uid=%s status=%s request_id=%s latency_ms=%s",
                self.env.uid,
                response.status_code,
                request_id,
                latency_ms,
            )
            raise ChatbotClientError(
                upstream_code or "FASTAPI_HTTP_%s" % response.status_code,
                upstream_message or self._STATUS_MESSAGES[mapped_status],
                mapped_status,
            )

        if not isinstance(envelope, dict) or envelope.get("success") is not True:
            error = envelope.get("error") if isinstance(envelope, dict) else None
            upstream_code = error.get("code") if isinstance(error, dict) else None
            upstream_message = error.get("message") if isinstance(error, dict) else None
            upstream_code = upstream_code if isinstance(upstream_code, str) else None
            upstream_message = upstream_message if isinstance(upstream_message, str) else None
            raise ChatbotClientError(
                upstream_code or "FASTAPI_INVALID_RESPONSE",
                upstream_message or self._STATUS_MESSAGES[502],
                502,
            )

        data = envelope.get("data")
        answer = data.get("answer") if isinstance(data, dict) else None
        if not isinstance(answer, str) or not answer.strip():
            raise ChatbotClientError(
                "FASTAPI_INVALID_RESPONSE", self._STATUS_MESSAGES[502], 502
            )

        pending_action = data.get("pending_action")
        safe_pending_action = None
        if isinstance(pending_action, dict):
            safe_pending_action = {
                "type": pending_action.get("type"),
                "payload": pending_action.get("payload", {}),
            }

        result = {
            "status": data.get("status") or "completed",
            "answer": answer,
            "requires_confirmation": bool(data.get("requires_confirmation")),
            "pending_action": safe_pending_action,
            "request_id": data.get("request_id"),
        }
        _logger.info(
            "FastAPI request completed uid=%s status=%s request_id=%s latency_ms=%s",
            self.env.uid,
            result["status"],
            result["request_id"],
            latency_ms,
        )
        return result

    def _extract_request_id(self, envelope):
        if not isinstance(envelope, dict):
            return None
        data = envelope.get("data")
        if isinstance(data, dict) and data.get("request_id"):
            return data["request_id"]
        error = envelope.get("error")
        if isinstance(error, dict):
            return error.get("request_id")
        return None

    def _log_transport_error(self, error_code, started_at):
        _logger.warning(
            "FastAPI transport error uid=%s error_code=%s latency_ms=%s",
            self.env.uid,
            error_code,
            self._latency_ms(started_at),
        )

    @staticmethod
    def _latency_ms(started_at):
        if started_at is None:
            return None
        return round((time.monotonic() - started_at) * 1000)
