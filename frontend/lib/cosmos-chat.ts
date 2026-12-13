// lib/cosmos-chat.ts
// Chat history service using backend Cosmos DB API

import { API_ROOT } from "./api-config"

const CHATS_ENDPOINT = `${API_ROOT}/chats`
const CHAT_HISTORY_TIMEOUT_MS = 25000
const CHAT_HISTORY_TIMEOUT_REASON = new DOMException(
    `Chat history request timed out after ${CHAT_HISTORY_TIMEOUT_MS}ms`,
    "TimeoutError"
)

export class ChatHistoryError extends Error {
    status?: number
    operation: string

    constructor(message: string, operation: string, status?: number) {
        super(message)
        this.name = "ChatHistoryError"
        this.operation = operation
        this.status = status
    }
}

function isAbortLikeError(error: unknown): boolean {
    if (!(error instanceof Error)) return false
    return error.name === "AbortError" || error.name === "TimeoutError"
}

async function readErrorMessage(res: Response, fallback: string): Promise<string> {
    try {
        const text = await res.text()
        if (!text) return fallback
        try {
            const parsed = JSON.parse(text) as { detail?: unknown; message?: unknown }
            if (typeof parsed.detail === "string" && parsed.detail.trim()) return parsed.detail
            if (typeof parsed.message === "string" && parsed.message.trim()) return parsed.message
        } catch {
            // plain-text response
        }
        return text.trim() || fallback
    } catch {
        return fallback
    }
}

async function fetchWithTimeout(input: string, init?: RequestInit): Promise<Response> {
    const controller = new AbortController()
    const timeoutId = setTimeout(
        () => controller.abort(CHAT_HISTORY_TIMEOUT_REASON),
        CHAT_HISTORY_TIMEOUT_MS
    )

    const signals = [controller.signal, init?.signal].filter(
        (signal): signal is AbortSignal => Boolean(signal)
    )
    const signal = signals.length === 1 ? signals[0] : AbortSignal.any(signals)

    try {
        return await fetch(input, {
            cache: "no-store",
            ...init,
            signal,
        })
    } finally {
        clearTimeout(timeoutId)
    }
}

// Types
export interface ChatMessage {
    id: string
    role: "user" | "assistant"
    content: string
    createdAt: string
    category?: string | null
    research_sources?: Array<{
        title: string
        url?: string
        source?: string
        index?: string
        snippet?: string
    }>
    optimized_query?: string | null
    clarifying_questions?: string[]
}

export interface Chat {
    id: string
    userId: string
    title: string
    createdAt: string
    updatedAt: string
    messages: ChatMessage[]
}

export interface ChatSummary {
    id: string
    title: string
    updatedAt: string
}

// Generate clean human-friendly chat titles (client-side fallback)
export const generateChatTitle = (text: string): string => {
    if (!text) return "New Chat"

    const cleaned = text
        .replace(/^(hi|hello|hey|please|can you|help|i need|we need)/i, "")
        .replace(/\s+/g, " ")
        .trim()

    return cleaned.length > 40 ? cleaned.slice(0, 40) + "..." : cleaned || "New Chat"
}

/**
 * Create a new chat with an initial message
 */
export async function createChat(userId: string, firstMessage: string): Promise<string> {
    const res = await fetchWithTimeout(CHATS_ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ userId, firstMessage }),
    })

    if (!res.ok) {
        const errText = await res.text().catch(() => "")
        console.error("[cosmos-chat] createChat failed:", errText)
        throw new Error("Failed to create chat")
    }

    const data = await res.json()
    return data.id
}

/**
 * List all chats for a user
 */
export async function getChats(userId: string): Promise<ChatSummary[]> {
    let res: Response
    try {
        res = await fetchWithTimeout(`${CHATS_ENDPOINT}?userId=${encodeURIComponent(userId)}`)
    } catch (error) {
        if (isAbortLikeError(error)) {
            throw new ChatHistoryError(
                `Chat history request timed out after ${CHAT_HISTORY_TIMEOUT_MS}ms`,
                "list"
            )
        }
        throw new ChatHistoryError("Chat history request failed before response.", "list")
    }

    if (!res.ok) {
        throw new ChatHistoryError(
            await readErrorMessage(res, `Chat history request failed with ${res.status}.`),
            "list",
            res.status
        )
    }

    return res.json()
}

/**
 * Get a single chat with all messages
 */
export async function getChat(chatId: string, userId: string): Promise<Chat | null> {
    let res: Response
    try {
        res = await fetchWithTimeout(
            `${CHATS_ENDPOINT}/${chatId}?userId=${encodeURIComponent(userId)}`
        )
    } catch (error) {
        if (isAbortLikeError(error)) {
            throw new ChatHistoryError(
                `Chat history request timed out after ${CHAT_HISTORY_TIMEOUT_MS}ms`,
                "get"
            )
        }
        throw new ChatHistoryError("Chat history request failed before response.", "get")
    }

    if (!res.ok) {
        if (res.status === 404) return null
        throw new ChatHistoryError(
            await readErrorMessage(res, `Chat history request failed with ${res.status}.`),
            "get",
            res.status
        )
    }

    return res.json()
}

/**
 * Add a message to an existing chat
 */
export async function addMessage(
    chatId: string,
    userId: string,
    message: {
        role: "user" | "assistant"
        content: string
        category?: string | null
        research_sources?: any[]
        optimized_query?: string | null
        clarifying_questions?: string[]
    }
): Promise<void> {
    const res = await fetchWithTimeout(
        `${CHATS_ENDPOINT}/${chatId}?userId=${encodeURIComponent(userId)}`,
        {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message }),
        }
    )

    if (!res.ok) {
        const errText = await res.text().catch(() => "")
        console.error("[cosmos-chat] addMessage failed:", errText)
        throw new Error("Failed to add message")
    }
}

/**
 * Rename a chat
 */
export async function renameChat(
    chatId: string,
    userId: string,
    newTitle: string
): Promise<void> {
    const res = await fetchWithTimeout(
        `${CHATS_ENDPOINT}/${chatId}?userId=${encodeURIComponent(userId)}`,
        {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title: newTitle || "Untitled Chat" }),
        }
    )

    if (!res.ok) {
        const errText = await res.text().catch(() => "")
        console.error("[cosmos-chat] renameChat failed:", errText)
        throw new Error("Failed to rename chat")
    }
}

/**
 * Delete a single chat
 */
export async function deleteChat(chatId: string, userId: string): Promise<void> {
    const res = await fetchWithTimeout(
        `${CHATS_ENDPOINT}/${chatId}?userId=${encodeURIComponent(userId)}`,
        { method: "DELETE" }
    )

    if (!res.ok && res.status !== 204) {
        console.error("[cosmos-chat] deleteChat failed:", res.status)
        throw new Error("Failed to delete chat")
    }
}

/**
 * Clear all chats for a user
 */
export async function clearAllChats(userId: string): Promise<void> {
    const res = await fetchWithTimeout(`${CHATS_ENDPOINT}?userId=${encodeURIComponent(userId)}`, {
        method: "DELETE",
    })

    if (!res.ok && res.status !== 204) {
        console.error("[cosmos-chat] clearAllChats failed:", res.status)
        throw new Error("Failed to clear chats")
    }
}
