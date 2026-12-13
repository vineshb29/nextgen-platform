const RECENT_PROMPTS_KEY = "recent_fixed_prompts"
const RECENT_PROMPTS_LIMIT = 5

type RecentPromptEntry = {
  id: string
  timestamp: number
}

const isBrowser = () => typeof window !== "undefined"

const parseEntries = (raw: string | null): RecentPromptEntry[] => {
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed
      .map((entry) => (typeof entry?.id === "string" ? { id: entry.id, timestamp: Number(entry.timestamp) || Date.now() } : null))
      .filter((entry): entry is RecentPromptEntry => entry !== null)
  } catch {
    return []
  }
}

const readEntries = (): RecentPromptEntry[] => {
  if (!isBrowser()) return []
  const raw = window.localStorage.getItem(RECENT_PROMPTS_KEY)
  return parseEntries(raw)
}

const writeEntries = (entries: RecentPromptEntry[]) => {
  if (!isBrowser()) return
  window.localStorage.setItem(RECENT_PROMPTS_KEY, JSON.stringify(entries))
}

export const getRecentPromptIds = (): string[] => {
  return readEntries()
    .sort((a, b) => b.timestamp - a.timestamp)
    .map((entry) => entry.id)
}

export const addRecentPrompt = (id: string) => {
  if (!isBrowser()) return
  const existing = readEntries()
  const filtered = existing.filter((entry) => entry.id !== id)
  const updated: RecentPromptEntry[] = [{ id, timestamp: Date.now() }, ...filtered].slice(0, RECENT_PROMPTS_LIMIT)
  writeEntries(updated)
}

export const clearRecentPrompts = () => {
  if (!isBrowser()) return
  window.localStorage.removeItem(RECENT_PROMPTS_KEY)
}

export const removeRecentPrompt = (id: string) => {
  if (!isBrowser()) return
  const existing = readEntries()
  const updated = existing.filter((entry) => entry.id !== id)
  writeEntries(updated)
}
