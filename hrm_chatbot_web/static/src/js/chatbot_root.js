/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import {
    Component,
    onPatched,
    onWillStart,
    onWillUnmount,
    useRef,
    useState,
} from "@odoo/owl";

import {
    createConversationId,
    createMessage,
    getErrorMessage,
} from "./chatbot_message_utils";

const STAGE_MESSAGES = {
    selecting_tool: "Đang tìm chức năng phù hợp...",
    tool_selection: "Đang tìm chức năng phù hợp...",
    understanding: "Đang xác định yêu cầu...",
    analyzing: "Đang xác định yêu cầu...",
    executing_tool: "Đang truy xuất dữ liệu HRM...",
    querying_hrm: "Đang truy xuất dữ liệu HRM...",
    generating_answer: "Đang tạo câu trả lời...",
    final_answer: "Đang tạo câu trả lời...",
};

export class HrmChatbotRoot extends Component {
    static template = "hrm_chatbot_web.HrmChatbotRoot";

    setup() {
        this.chatbot = useService("hrm_chatbot");
        this.messagesRef = useRef("messages");
        this.composerRef = useRef("composer");
        this.activeAbortController = null;
        this._scrollFrame = null;
        this._lastScrollSignature = "";
        this.state = useState({
            enabled: false,
            isOpen: false,
            isMinimized: false,
            isLoading: false,
            inputText: "",
            messages: [],
            error: null,
            conversationId: createConversationId(),
        });

        onWillStart(async () => {
            try {
                const config = await this.chatbot.getConfig();
                this.state.enabled = Boolean(config.enabled);
            } catch (error) {
                this.state.enabled = true;
                this.state.error = getErrorMessage(error);
            }
        });

        onPatched(() => {
            const signature = `${this.state.messages.length}:${this.state.isOpen}:${this.state.isMinimized}`;
            if (signature !== this._lastScrollSignature) {
                this._lastScrollSignature = signature;
                this.scheduleScroll(true);
            }
        });

        onWillUnmount(() => {
            this.activeAbortController?.abort();
            if (this._scrollFrame !== null) {
                cancelAnimationFrame(this._scrollFrame);
            }
        });
    }

    get canSend() {
        const length = this.state.inputText.length;
        return (
            !this.state.isLoading &&
            Boolean(this.state.inputText.trim()) &&
            length <= 4000
        );
    }

    get showCharacterCount() {
        return this.state.inputText.length >= 3500;
    }

    toggleChat() {
        if (!this.state.isOpen) {
            this.state.isOpen = true;
            this.state.isMinimized = false;
            return;
        }
        if (this.state.isMinimized) {
            this.state.isMinimized = false;
            return;
        }
        this.closeChat();
    }

    closeChat() {
        // Closing only hides the popup; the active stream continues.
        this.state.isOpen = false;
        this.state.isMinimized = false;
    }

    toggleMinimize() {
        this.state.isMinimized = !this.state.isMinimized;
    }

    stopStreaming() {
        this.activeAbortController?.abort();
    }

    onInput(event) {
        const textarea = event.target;
        textarea.style.height = "auto";
        textarea.style.height = `${Math.min(textarea.scrollHeight, 140)}px`;
    }

    onKeydown(event) {
        if (
            event.key === "Enter" &&
            !event.shiftKey &&
            !event.isComposing &&
            this.canSend
        ) {
            event.preventDefault();
            this.sendMessage();
        }
    }

    async sendMessage() {
        if (!this.canSend) {
            return;
        }
        const content = this.state.inputText.trim();
        const userMessage = createMessage("user", content, "sent");
        const assistantMessage = createMessage("assistant", "", "connecting", {
            stage: "connecting",
            stageMessage: "Đang xác định yêu cầu...",
        });
        this.state.messages.push(userMessage, assistantMessage);
        this.state.inputText = "";
        this.state.error = null;
        this.resetComposerHeight();
        this.scheduleScroll(true);
        await this._requestAnswer(userMessage, assistantMessage.id);
    }

    async _requestAnswer(userMessage, assistantMessageId) {
        const abortController = new AbortController();
        this.activeAbortController = abortController;
        this.state.isLoading = true;
        let terminalEventReceived = false;
        try {
            await this.chatbot.streamMessage({
                message: userMessage.content,
                conversationId: this.state.conversationId,
                signal: abortController.signal,
                onConnected: (data) => {
                    this._updateMessage(assistantMessageId, {
                        status: "processing",
                        requestId:
                            typeof data.request_id === "string"
                                ? data.request_id
                                : null,
                    });
                },
                onStatus: (data) => {
                    const stage =
                        typeof data.stage === "string" ? data.stage : null;
                    const upstreamMessage =
                        typeof data.message === "string"
                            ? data.message
                            : typeof data.stage_message === "string"
                            ? data.stage_message
                            : null;
                    this._updateMessage(assistantMessageId, {
                        status: "processing",
                        stage,
                        stageMessage:
                            upstreamMessage ||
                            STAGE_MESSAGES[stage] ||
                            "Đang xử lý yêu cầu...",
                    });
                },
                onMetadata: (data) => {
                    this._updateMessage(assistantMessageId, {
                        selectedTool:
                            typeof data.selected_tool === "string"
                                ? data.selected_tool
                                : null,
                        requiresConfirmation: Boolean(
                            data.requires_confirmation
                        ),
                        pendingAction:
                            data.pending_action &&
                            typeof data.pending_action === "object"
                                ? data.pending_action
                                : null,
                    });
                },
                onToken: (data) => {
                    const content =
                        typeof data.content === "string" ? data.content : "";
                    if (!content) {
                        return;
                    }
                    const shouldScroll = this.isNearBottom();
                    this._updateMessage(assistantMessageId, (message) => ({
                        status: "streaming",
                        stage: null,
                        stageMessage: null,
                        content: message.content + content,
                    }));
                    if (shouldScroll) {
                        this.scheduleScroll();
                    }
                },
                onDone: (data) => {
                    terminalEventReceived = true;
                    const message = this._findMessage(assistantMessageId);
                    const hasContent = Boolean(message?.content);
                    this._updateMessage(assistantMessageId, {
                        status: hasContent ? "completed" : "error",
                        content: hasContent
                            ? message.content
                            : "Không nhận được nội dung trả lời.",
                        stage: null,
                        stageMessage: null,
                        requiresConfirmation: Boolean(
                            data.requires_confirmation ??
                                message?.requiresConfirmation
                        ),
                        pendingAction:
                            data.pending_action || message?.pendingAction || null,
                    });
                    this.scheduleScroll();
                },
                onError: (data) => {
                    terminalEventReceived = true;
                    this._setStreamError(
                        assistantMessageId,
                        typeof data.message === "string"
                            ? data.message
                            : "Phản hồi từ chatbot bị gián đoạn."
                    );
                },
            });
            if (!terminalEventReceived) {
                this._setStreamError(
                    assistantMessageId,
                    "Phản hồi từ chatbot kết thúc không đầy đủ."
                );
            }
        } catch (error) {
            if (error?.name === "AbortError") {
                this._updateMessage(assistantMessageId, (message) => ({
                    status: "aborted",
                    content: message.content || "Đã dừng phản hồi.",
                    stage: null,
                    stageMessage: null,
                    interruptionMessage: message.content
                        ? "Phản hồi đã được dừng."
                        : null,
                }));
            } else {
                const message = getErrorMessage(error);
                this._setStreamError(assistantMessageId, message);
                this.state.error = message;
            }
        } finally {
            if (this.activeAbortController === abortController) {
                this.activeAbortController = null;
                this.state.isLoading = false;
            }
            this.scheduleScroll();
        }
    }

    _setStreamError(messageId, safeMessage) {
        this._updateMessage(messageId, (message) => ({
            status: "error",
            content: message.content || safeMessage,
            stage: null,
            stageMessage: null,
            interruptionMessage: message.content
                ? "Phản hồi bị gián đoạn."
                : null,
        }));
    }

    _findMessage(messageId) {
        return this.state.messages.find((message) => message.id === messageId);
    }

    _updateMessage(messageId, changes) {
        const index = this.state.messages.findIndex(
            (message) => message.id === messageId
        );
        if (index === -1) {
            return;
        }
        const current = this.state.messages[index];
        const nextChanges =
            typeof changes === "function" ? changes(current) : changes;
        this.state.messages[index] = { ...current, ...nextChanges };
    }

    resetComposerHeight() {
        if (this.composerRef.el) {
            this.composerRef.el.style.height = "auto";
        }
    }

    isNearBottom() {
        const element = this.messagesRef.el;
        if (!element) {
            return true;
        }
        return (
            element.scrollHeight - element.scrollTop - element.clientHeight < 80
        );
    }

    scheduleScroll(force = false) {
        if (!force && !this.isNearBottom()) {
            return;
        }
        if (this._scrollFrame !== null) {
            return;
        }
        this._scrollFrame = requestAnimationFrame(() => {
            this._scrollFrame = null;
            this.scrollToBottom();
        });
    }

    scrollToBottom() {
        const element = this.messagesRef.el;
        if (element && this.state.isOpen && !this.state.isMinimized) {
            element.scrollTop = element.scrollHeight;
        }
    }
}

registry.category("main_components").add("HrmChatbotRoot", {
    Component: HrmChatbotRoot,
});
