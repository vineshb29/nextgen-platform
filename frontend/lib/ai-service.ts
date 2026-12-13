const DEFAULT_ERROR_MESSAGE =
  "AI execution failed. Please verify your AI endpoint configuration and try again."

const FIXED_PROMPTS_API_URL = process.env.NEXT_PUBLIC_FIXED_PROMPTS_API_URL

export function isApiKeyConfigured(): boolean {
  return Boolean(process.env.NEXT_PUBLIC_OPENAI_API_KEY)
}

export async function executePromptWithAI(prompt: string): Promise<string> {
  if (!FIXED_PROMPTS_API_URL) {
    return "AI endpoint is not configured. Set NEXT_PUBLIC_FIXED_PROMPTS_API_URL to enable analysis."
  }

  try {
    const response = await fetch(FIXED_PROMPTS_API_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ prompt }),
    })

    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText || DEFAULT_ERROR_MESSAGE)
    }

    const data = (await response.json()) as { result?: string; answer?: string }

    if (typeof data.result === "string" && data.result.trim().length > 0) {
      return data.result
    }

    if (typeof data.answer === "string" && data.answer.trim().length > 0) {
      return data.answer
    }

    return "The AI service responded but did not include a result."
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(error.message || DEFAULT_ERROR_MESSAGE)
    }

    throw new Error(DEFAULT_ERROR_MESSAGE)
  }
}
