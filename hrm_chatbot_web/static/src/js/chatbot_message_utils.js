/** @odoo-module **/

let localSequence = 0;

export function createLocalId(prefix = "message") {
    localSequence += 1;
    return `${prefix}-${Date.now()}-${localSequence}-${Math.random().toString(16).slice(2)}`;
}

export function createConversationId() {
    if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
        return globalThis.crypto.randomUUID();
    }
    return createLocalId("conversation");
}

export function createMessage(role, content, status = "sent", extra = {}) {
    return {
        id: createLocalId(role),
        role,
        content,
        createdAt: new Date().toISOString(),
        status,
        stage: null,
        stageMessage: null,
        requestId: null,
        selectedTool: null,
        requiresConfirmation: false,
        pendingAction: null,
        interruptionMessage: null,
        ...extra,
    };
}

export function getErrorMessage(error) {
    return (
        error?.chatbotMessage ||
        error?.data?.message ||
        "Không thể kết nối với Trợ lý HRM. Vui lòng thử lại."
    );
}
