/** @odoo-module **/

import { registry } from "@web/core/registry";

import { parseSSEStream } from "./sse_parser";

const MAX_ERROR_BODY_LENGTH = 2048;

function unwrapResponse(response) {
    if (response?.success === true && response.data) {
        return response.data;
    }
    const error = new Error(response?.error?.code || "CHATBOT_REQUEST_FAILED");
    error.code = response?.error?.code;
    error.httpStatus = response?.error?.http_status;
    error.chatbotMessage =
        response?.error?.message || "Dịch vụ Trợ lý HRM hiện không khả dụng.";
    throw error;
}

function createChatbotError(code, message, httpStatus = null) {
    const error = new Error(code);
    error.code = code;
    error.httpStatus = httpStatus;
    error.chatbotMessage =
        message || "Dịch vụ Trợ lý HRM hiện không khả dụng.";
    return error;
}

async function readLimitedError(response) {
    if (!response.body) {
        return "";
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let result = "";
    try {
        while (result.length < MAX_ERROR_BODY_LENGTH) {
            const { value, done } = await reader.read();
            if (done) {
                break;
            }
            result += decoder.decode(value, { stream: true });
            if (result.length >= MAX_ERROR_BODY_LENGTH) {
                await reader.cancel();
                break;
            }
        }
        result += decoder.decode();
        return result.slice(0, MAX_ERROR_BODY_LENGTH);
    } finally {
        reader.releaseLock();
    }
}

function parseEventPayload(event) {
    if (!event.data) {
        return {};
    }
    try {
        const payload = JSON.parse(event.data);
        if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
            throw new Error("SSE_EVENT_PAYLOAD_NOT_OBJECT");
        }
        return payload;
    } catch {
        throw createChatbotError(
            "INVALID_SSE_EVENT",
            "Dịch vụ chatbot trả về dữ liệu streaming không hợp lệ."
        );
    }
}

async function dispatchSSE(response, callbacks) {
    let terminalEventReceived = false;
    for await (const event of parseSSEStream(response.body)) {
        if (event.event === "heartbeat") {
            callbacks.onHeartbeat?.();
            continue;
        }
        const payload = parseEventPayload(event);
        const eventName =
            event.event === "message" && typeof payload.type === "string"
                ? payload.type
                : event.event;
        switch (eventName) {
            case "connected":
                callbacks.onConnected?.(payload);
                break;
            case "status":
                callbacks.onStatus?.(payload);
                break;
            case "metadata":
                callbacks.onMetadata?.(payload);
                break;
            case "token":
                if (typeof payload.content === "string" && payload.content) {
                    callbacks.onToken?.(payload);
                }
                break;
            case "done":
                terminalEventReceived = true;
                callbacks.onDone?.(payload);
                return;
            case "error":
                terminalEventReceived = true;
                callbacks.onError?.(payload);
                return;
            default:
                // Unknown events are ignored for forward compatibility.
                break;
        }
    }
    if (!terminalEventReceived) {
        throw createChatbotError(
            "SSE_STREAM_ENDED",
            "Phản hồi từ chatbot kết thúc không đầy đủ."
        );
    }
}

export const hrmChatbotService = {
    dependencies: ["rpc"],
    start(env, { rpc }) {
        return {
            async getConfig() {
                return unwrapResponse(await rpc("/hrm_chatbot_web/config"));
            },
            async sendMessage(message, conversationId) {
                return unwrapResponse(
                    await rpc("/hrm_chatbot_web/chat", {
                        message,
                        conversation_id: conversationId,
                    })
                );
            },
            async streamMessage({
                message,
                conversationId,
                signal,
                onConnected,
                onStatus,
                onMetadata,
                onToken,
                onHeartbeat,
                onDone,
                onError,
            }) {
                const response = await fetch("/hrm_chatbot_web/chat/stream", {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json",
                        Accept: "text/event-stream",
                    },
                    body: JSON.stringify({
                        message,
                        conversation_id: conversationId,
                    }),
                    signal,
                });
                const contentType = response.headers.get("content-type") || "";
                if (!response.ok || !contentType.includes("text/event-stream")) {
                    const body = await readLimitedError(response);
                    let payload = null;
                    if (contentType.includes("application/json") && body) {
                        try {
                            payload = JSON.parse(body);
                        } catch {
                            payload = null;
                        }
                    }
                    throw createChatbotError(
                        payload?.error?.code || `CHATBOT_HTTP_${response.status}`,
                        payload?.error?.message ||
                            "Không thể kết nối với dịch vụ chatbot.",
                        response.status
                    );
                }
                return dispatchSSE(response, {
                    onConnected,
                    onStatus,
                    onMetadata,
                    onToken,
                    onHeartbeat,
                    onDone,
                    onError,
                });
            },
        };
    },
};

registry.category("services").add("hrm_chatbot", hrmChatbotService);
