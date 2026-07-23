/** @odoo-module **/

/**
 * Incrementally parse a POST fetch ReadableStream using the SSE line grammar.
 *
 * The parser deliberately operates after TextDecoder streaming so split UTF-8
 * code points, split lines, and multiple events in one network chunk are safe.
 */
export async function* parseSSEStream(readableStream) {
    if (!readableStream || typeof readableStream.getReader !== "function") {
        throw new Error("SSE_STREAM_UNAVAILABLE");
    }

    const reader = readableStream.getReader();
    const decoder = new TextDecoder("utf-8");
    let streamComplete = false;
    let buffer = "";
    let eventName = "";
    let dataLines = [];

    const dispatchEvent = () => {
        if (!dataLines.length) {
            eventName = "";
            return null;
        }
        const event = {
            event: eventName || "message",
            data: dataLines.join("\n"),
        };
        eventName = "";
        dataLines = [];
        return event;
    };

    const consumeLine = (line) => {
        if (line === "") {
            return dispatchEvent();
        }
        if (line.startsWith(":")) {
            return null;
        }
        const separator = line.indexOf(":");
        const field = separator === -1 ? line : line.slice(0, separator);
        let value = separator === -1 ? "" : line.slice(separator + 1);
        if (value.startsWith(" ")) {
            value = value.slice(1);
        }
        if (field === "event") {
            eventName = value;
        } else if (field === "data") {
            dataLines.push(value);
        }
        return null;
    };

    const consumeBuffer = (flush = false) => {
        const events = [];
        let consumed = 0;
        let index = 0;
        while (index < buffer.length) {
            const character = buffer[index];
            if (character !== "\n" && character !== "\r") {
                index += 1;
                continue;
            }
            if (character === "\r" && index + 1 === buffer.length && !flush) {
                break;
            }
            const line = buffer.slice(consumed, index);
            if (character === "\r" && buffer[index + 1] === "\n") {
                index += 1;
            }
            index += 1;
            consumed = index;
            const event = consumeLine(line);
            if (event) {
                events.push(event);
            }
        }
        buffer = buffer.slice(consumed);
        if (flush) {
            if (buffer) {
                const event = consumeLine(buffer);
                if (event) {
                    events.push(event);
                }
                buffer = "";
            }
            const event = dispatchEvent();
            if (event) {
                events.push(event);
            }
        }
        return events;
    };

    try {
        while (true) {
            const { value, done } = await reader.read();
            if (done) {
                streamComplete = true;
                break;
            }
            buffer += decoder.decode(value, { stream: true });
            for (const event of consumeBuffer()) {
                yield event;
            }
        }
        buffer += decoder.decode();
        for (const event of consumeBuffer(true)) {
            yield event;
        }
    } finally {
        if (!streamComplete) {
            try {
                await reader.cancel();
            } catch {
                // The connection may already be closed by an abort/disconnect.
            }
        }
        reader.releaseLock();
    }
}
