import { API_ROOT } from "./api-config"

export type PromptBuilderState = {
  scenarioName: string
  objective: string
  taxArea: string
  jurisdiction: string
  deliverable: string
  tone: string
  facts: string
  constraints: string
  outputFormat: string
}

export type SavedPromptCategory = "COMPLIANCE" | "TAX PLANNING" | "REPORTING" | "CORPORATE TAX" | "ADVISORY"

export type SavedPrompt = {
  id: string
  userId: string
  title: string
  description: string
  category: SavedPromptCategory
  tags: string[]
  prompt: string
  createdAt: string
  updatedAt: string
  source: "builder"
  builderState: PromptBuilderState
}

export type CreatePromptPayload = {
  userId: string
  title: string
  description: string
  category: SavedPromptCategory
  tags: string[]
  prompt: string
  builderState: PromptBuilderState
}

const PROMPTS_ENDPOINT = `${API_ROOT}/prompts`
const PROMPT_LIBRARY_TIMEOUT_MS = 25000

async function readErrorMessage(response: Response, fallback: string): Promise<string> {
  const text = await response.text().catch(() => "")
  if (!text) return fallback
  try {
    const parsed = JSON.parse(text) as { detail?: unknown; message?: unknown }
    if (typeof parsed.detail === "string" && parsed.detail.trim()) return parsed.detail
    if (typeof parsed.message === "string" && parsed.message.trim()) return parsed.message
  } catch {
    // plain text response
  }
  return text.trim() || fallback
}

async function fetchWithTimeout(input: string, init?: RequestInit): Promise<Response> {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), PROMPT_LIBRARY_TIMEOUT_MS)
  const signals = [controller.signal, init?.signal].filter((signal): signal is AbortSignal => Boolean(signal))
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

export async function getSavedPrompts(userId: string): Promise<SavedPrompt[]> {
  const response = await fetchWithTimeout(`${PROMPTS_ENDPOINT}?userId=${encodeURIComponent(userId)}`)
  if (!response.ok) {
    throw new Error(await readErrorMessage(response, `Prompt library request failed with ${response.status}.`))
  }
  return response.json()
}

export async function savePrompt(payload: CreatePromptPayload): Promise<SavedPrompt> {
  const response = await fetchWithTimeout(PROMPTS_ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })

  if (!response.ok) {
    throw new Error(await readErrorMessage(response, `Prompt save failed with ${response.status}.`))
  }
  return response.json()
}

export async function deletePrompt(promptId: string, userId: string): Promise<void> {
  const response = await fetchWithTimeout(`${PROMPTS_ENDPOINT}/${promptId}?userId=${encodeURIComponent(userId)}`, {
    method: "DELETE",
  })

  if (!response.ok && response.status !== 204) {
    throw new Error(await readErrorMessage(response, `Prompt delete failed with ${response.status}.`))
  }
}
