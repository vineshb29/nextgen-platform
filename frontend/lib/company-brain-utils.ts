export type BackendMessage = {
  role: "system" | "user" | "assistant";
  content: string;
};

export type Message = BackendMessage & {
  id: string;
  timestamp: Date | null;
  category?: string;
  research_sources?: Array<{
    title: string;
    url?: string;
    source?: string;
    index?: string;
    snippet?: string;
  }>;
  optimized_query?: string;
  clarifying_questions?: string[];
};

export const INITIAL_ASSISTANT_MESSAGE_ID = "company-brain-initial-assistant";

export const INITIAL_ASSISTANT_MESSAGE =
  "Hello. I am Company Brain for TaxVelocity. Share the tax question, jurisdiction, period, facts, and source context, and I will help structure a reviewable tax analysis.";

export const toDateValue = (value: any): Date => {
  if (!value) return new Date();

  if (value instanceof Date) return value;

  if (typeof value === "object" && typeof value.toDate === "function") {
    return value.toDate();
  }

  if (typeof value === "object" && typeof value.seconds === "number") {
    return new Date(value.seconds * 1000);
  }

  const parsed = new Date(value);

  return Number.isNaN(parsed.getTime()) ? new Date() : parsed;
};

export const buildInitialAssistantMessage = (): Message => ({
  id: INITIAL_ASSISTANT_MESSAGE_ID,
  role: "assistant",
  content: INITIAL_ASSISTANT_MESSAGE,
  timestamp: null,
});

export const generateMessageId = () => {
  if (
    typeof crypto !== "undefined" &&
    typeof crypto.randomUUID === "function"
  ) {
    return crypto.randomUUID();
  }

  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

export const extractSlideCount = (answers: string[] = []): number | null => {
  for (const answer of answers) {
    const match = answer.match(/\b(\d{1,2})\b/);
    if (match) {
      return parseInt(match[1], 10);
    }
  }

  const words: Record<string, number> = {
    eight: 8,
    nine: 9,
    ten: 10,
    eleven: 11,
    twelve: 12,
  };

  for (const answer of answers) {
    const lower = answer.toLowerCase();
    for (const [word, value] of Object.entries(words)) {
      if (lower.includes(word)) {
        return value;
      }
    }
  }

  return null;
};

type SlidePreview = {
  title?: string | null;
  type?: string | null;
  description?: string | null;
};

export const renderSlideSection = (slide: SlidePreview, idx: number) => {
  const title = slide.title ?? `Slide ${idx + 1}`;
  const type = slide.type ?? "content";
  const desc = slide.description || "No description provided.";

  return `
      <section class="slide-preview" data-type="${type}">
        <header class="slide-preview__header">
          <span class="slide-preview__index">${idx + 1}.</span>
          <h3 class="slide-preview__title">${title}</h3>
        </header>
        <div class="slide-preview__narrative"><p>${desc}</p></div>
        </section>`;
};
