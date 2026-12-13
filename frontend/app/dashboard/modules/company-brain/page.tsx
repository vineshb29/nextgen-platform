"use client";

//export const dynamic = "force-static";

import type React from "react";

import { useSlides } from "@/app/context/SlideContext";
import { ArtifactProvider, useArtifact } from "@/app/context/ArtifactContext";

import Link from "next/link";

import { useSearchParams } from "next/navigation";

import { useState, useRef, useEffect, useCallback, useMemo, useLayoutEffect } from "react";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AnimatePresence, motion } from "framer-motion";

import { Button } from "@/components/ui/button";

import { Input } from "@/components/ui/input";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import {
  Dialog,
  DialogContent,
  DialogClose,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";

import { Progress } from "@/components/ui/progress";

import { fixedPrompts, type FixedPrompt } from "@/lib/fixed-prompts-data";

import ScrollToBottomButton from "@/components/ScrollToBottomButton";
import { ArtifactPanel } from "@/components/artifact-panel";


import {
  BookOpen,
  Brain,
  ChevronDown,
  Check,
  Copy,
  Download,
  FileText,
  Globe,
  Lightbulb, // ?? added
  Paperclip,
  Send,
  Zap, // ?? added
  Trash2, // ?? added for clear conversation
  FileDown, // ?? added for export to PDF
  Search, // ?? added for optimized query
  HelpCircle, // ?? added for clarifying questions
  Sparkles,
  Loader2,
} from "lucide-react";

import {
  generateTaxMemo,
  extractClientNameFromConversation,
  extractSubjectFromConversation,
  extractJurisdictionsFromConversation,
  type TaxMemoResponse,
} from "@/lib/tax-memo-service";

import { usePlan } from "@/app/context/PlanContext";

import { useChatScroll } from "@/hooks/useChatScroll";

import {
  PLAN_ENDPOINT,
  type PlanningResponse,
  type SkyworkStylePlan,
  type PlanMilestone,
  type PlanTask,
  type PlanRisk,
  downloadPowerPoint,
  downloadBlob,
} from "@/lib/ppt-service";

import { useUser } from "@clerk/nextjs";

import {
  extractSlideCount,
  generateMessageId,
  renderSlideSection,
} from "@/lib/company-brain-utils";

import {
  createChat,
  addMessage,
  ChatHistoryError,
  getChats,
  getChat,
  type Chat,
  type ChatSummary,
} from "@/lib/cosmos-chat";
import { API_ROOT } from "@/lib/api-config";
import { useAuth } from "@/contexts/auth-context";

type BackendMessage = {
  role: "system" | "user" | "assistant";

  content: string;
};

type Message = BackendMessage & {
  id: string;

  timestamp: Date | null;

  category?: string;

  research_sources?: Array<{
    title: string;
    url?: string;
    source?: string;
    index?: string;
    snippet?: string;
    source_type?: string;
    sourceType?: string;
  }>;

  optimized_query?: string;

  clarifying_questions?: string[];
};

type ChatResponse = {
  answer?: string;
  content?: string;
  message?: string;
  response?: string;
  output_text?: string;
  final?: string;

  domain?: string;

  route?: Record<string, unknown>;

  history?: Array<{ role: "user" | "assistant"; content?: string; text?: string }>;

  combined_prompt?: string;

  attachments_text?: string;

  research_context?: string;

  research_sources?: Array<{
    title: string;
    url?: string;
    source?: string;
    index?: string;
    snippet?: string;
    source_type?: string;
    sourceType?: string;
  }>;

  optimized_query?: string;

  clarifying_questions?: string[];
  [key: string]: unknown;
};

type AssistantPayload = {
  content: string;
  domain?: string;
  research_sources?: Message["research_sources"];
  optimized_query?: string;
  clarifying_questions?: string[];
};

const isObjectRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null;

const toNonEmptyString = (value: unknown): string | null => {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
};

const getLatestAssistantFromHistory = (history: unknown): string | null => {
  if (!Array.isArray(history)) return null;

  for (let index = history.length - 1; index >= 0; index -= 1) {
    const entry = history[index];
    if (!isObjectRecord(entry)) continue;
    if (entry.role !== "assistant") continue;
    const content = toNonEmptyString(entry.content) ?? toNonEmptyString(entry.text);
    if (content) return content;
  }
  return null;
};

const extractAssistantPayload = (
  raw: unknown,
  streamingFallback = "",
): AssistantPayload => {
  if (!isObjectRecord(raw)) {
    return { content: streamingFallback.trim() };
  }

  const directContent =
    toNonEmptyString(raw.answer) ??
    toNonEmptyString(raw.content) ??
    toNonEmptyString(raw.message) ??
    toNonEmptyString(raw.response) ??
    toNonEmptyString(raw.output_text) ??
    toNonEmptyString(raw.final);

  const historyContent = getLatestAssistantFromHistory(raw.history);
  const resolvedContent = directContent ?? historyContent ?? streamingFallback.trim();

  const resolvedDomain =
    toNonEmptyString(raw.domain) ??
    (isObjectRecord(raw.route) ? toNonEmptyString(raw.route.domain) : null) ??
    undefined;

  return {
    content: resolvedContent,
    domain: resolvedDomain,
    research_sources: Array.isArray(raw.research_sources)
      ? (raw.research_sources as Message["research_sources"])
      : undefined,
    optimized_query: toNonEmptyString(raw.optimized_query) ?? undefined,
    clarifying_questions: Array.isArray(raw.clarifying_questions)
      ? raw.clarifying_questions.filter(
        (question): question is string => typeof question === "string" && question.trim().length > 0,
      )
      : undefined,
  };
};

const toDateValue = (value: any): Date => {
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

const API_BASE = API_ROOT;

const CHAT_ENDPOINT = `${API_BASE}/chat`;

const CHAT_STREAM_ENDPOINT = `${API_BASE}/chat/stream`;
const CHAT_PARSE_ATTACHMENTS_ENDPOINT = `${API_BASE}/chat/parse-attachments`;

// Ensure trailing slash to avoid 307 redirects on POST

const EXECUTION_ENDPOINT = `${API_BASE}/agent/agentic/execute`;

const FINALIZE_ENDPOINT = `${API_BASE}/agent/agentic/generate/`;

// Use the agentic generator endpoint exposed by the backend router
const GENERATE_PPT_ENDPOINT = `${API_BASE}/agent/agentic/generate/`;

const SYSTEM_PROMPT =
  "You are Company Brain, a tax-native assistant for Company tax professionals. Use a clear Company professional tone, answer concisely unless the user asks for depth, and provide structured tax analysis with jurisdiction, period, facts, assumptions, missing facts, source support, uncertainty, and professional review points. When a table improves clarity, use clean markdown tables with short column labels.";

const INITIAL_ASSISTANT_MESSAGE_ID = "company-brain-initial-assistant";

const INITIAL_ASSISTANT_MESSAGE =
  "Hello. I am Company Brain for TaxVelocity. Share the tax question, jurisdiction, period, facts, and source context, and I will help structure a reviewable tax analysis.";

const MORPH_KEY = "companybrain:morph:v1";

type MorphRect = {
  x: number;
  y: number;
  width: number;
  height: number;
};

type MorphState = {
  active: boolean;
  from?: MorphRect;
  to?: MorphRect;
  started: boolean;
};

const STREAM_STATUS_LABELS: Record<string, string> = {
  evaluating_intent: "I will interpret the request and identify the legal issue.",
  performing_research: "I will search external sources for recent updates.",
  analyzing_context: "I will review the provided context and files.",
  generating_answer: "I will draft the response with legal implications.",
};

const buildInitialAssistantMessage = (): Message => ({
  id: INITIAL_ASSISTANT_MESSAGE_ID,

  role: "assistant",

  content: INITIAL_ASSISTANT_MESSAGE,

  timestamp: null,
});

const getSourceHost = (value?: string): string | null => {
  if (!value) return null;
  try {
    const parsed = new URL(value);
    return parsed.host.replace(/^www\./, "");
  } catch {
    return null;
  }
};

const getSourceTrustLabel = (host?: string | null): string => {
  const safeHost = (host || "").toLowerCase();
  if (!safeHost) return "Unverified";
  if (safeHost.includes("wetten.overheid.nl")) return "Dutch Law";
  if (safeHost.includes("eur-lex.europa.eu")) return "EU Law";
  if (safeHost.includes("curia.europa.eu")) return "EU Courts";
  if (safeHost.includes("belastingdienst.nl")) return "Tax Authority";
  if (safeHost.endsWith(".gov") || safeHost.endsWith(".gov.uk")) return "Government";
  return "Reference";
};

interface PlanMessageViewProps {
  content: string;

  messages: Message[];

  currentDomain: string;

  setHtmlManifest: (manifest: any) => void;

  setArtifact?: (artifact: any) => void;

  setMessages?: (messages: Message[] | ((prev: Message[]) => Message[])) => void;

  setCurrentPlan?: (plan: any) => void;

  setSlides?: (slides: any[]) => void;
}

export default function CompanyBrainPage() {
  return (
    <ArtifactProvider>
      <CompanyBrainPageInner />
    </ArtifactProvider>
  )
}

function Typewriter({
  text,
  speed = 28,
  startDelayMs = 0,
  className = "",
}: {
  text: string;
  speed?: number;
  startDelayMs?: number;
  className?: string;
}) {
  const [visibleChars, setVisibleChars] = useState(0);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setPrefersReducedMotion(media.matches);
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    if (prefersReducedMotion) {
      setVisibleChars(text.length);
      return;
    }

    setVisibleChars(0);
    let intervalId: number | null = null;
    const timeoutId = window.setTimeout(() => {
      intervalId = window.setInterval(() => {
        setVisibleChars((prev) => {
          if (prev >= text.length) {
            if (intervalId) window.clearInterval(intervalId);
            return text.length;
          }
          return prev + 1;
        });
      }, Math.max(12, speed));
    }, Math.max(0, startDelayMs));

    return () => {
      window.clearTimeout(timeoutId);
      if (intervalId) window.clearInterval(intervalId);
    };
  }, [text, speed, startDelayMs, prefersReducedMotion]);

  const showCursor = !prefersReducedMotion && visibleChars < text.length;

  return (
    <span className={className}>
      {text.slice(0, visibleChars)}
      {showCursor ? <span className="animate-pulse">|</span> : null}
    </span>
  );
}

function PlanMessageView({
  content,
  messages,
  currentDomain,
  setHtmlManifest,
  setArtifact: setArtifactProp,
  setMessages: setMessagesProp,
  setCurrentPlan: setCurrentPlanProp,
  setSlides: setSlidesProp,
}: PlanMessageViewProps) {
  type ExtendedPlan = SkyworkStylePlan & {
    answers?: string[];

    clarifying_answers?: string[];

    slide_outline?: any[];
  };

  const { currentPlan: planContext, setCurrentPlan: setCurrentPlanContext } = usePlan();

  const { setSlides: setSlideContext } = useSlides();

  const { setArtifact: setArtifactContext } = useArtifact();

  // Use passed props if available, otherwise use context hooks
  const setCurrentPlan = setCurrentPlanProp || setCurrentPlanContext;
  const setSlides = setSlidesProp || setSlideContext;
  const setArtifact = setArtifactProp || setArtifactContext;
  const setMessages = setMessagesProp || (() => {});

  const [localPlan, setLocalPlan] = useState<ExtendedPlan>(() => {
    try {
      return JSON.parse(content) as ExtendedPlan;
    } catch {
      return {} as ExtendedPlan;
    }
  });

  const [isExecuting, setIsExecuting] = useState(false);
  const [progressStage, setProgressStage] = useState<string>("");
  const [progressValue, setProgressValue] = useState(0);
  const [progressDetail, setProgressDetail] = useState<string>("");

  const updateProgress = (
    stage: string,
    value: number,
    detail: string = "",
  ) => {
    setProgressStage(stage);
    setProgressValue(value);
    setProgressDetail(detail);
  };

  // ---------------- Helper: render assumptions ----------------

  const renderAssumptions = () => (
    <div className="rounded-xl border bg-white/60 p-3">
      <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">
        Assumptions
      </p>

      <ul className="ml-5 list-disc space-y-1 text-sm">
        {(localPlan.assumptions || []).map((a, i) => (
          <li key={i}>{a}</li>
        ))}
      </ul>
    </div>
  );

  // ---------------- Main render ----------------

  return (
    <div className="space-y-6">
      {/* Objective */}

      <div className="flex items-center gap-2">
        <Brain className="h-4 w-4 text-sky-600" />

        <h4 className="text-lg font-semibold text-sky-700">
          Plan: {localPlan.objective || "Untitled"}
        </h4>
      </div>

      {renderAssumptions()}

      {/* Clarifying Questions */}

      <div className="rounded-xl border bg-white/60 p-3">
        <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">
          Clarifying Questions
        </p>

        {(localPlan.clarifying_questions || []).map((q, i) => (
          <div key={i} className="mb-4">
            <p className="font-medium text-sm text-foreground">{q}</p>

            <textarea
              className="w-full mt-1 rounded-md border px-2 py-1 text-sm"
              placeholder="Type your answer..."
              value={localPlan.answers?.[i] || ""}
              onChange={(e) => {
                const answer = e.target.value;

                setLocalPlan((prev) => {
                  const updated = [...(prev.answers || [])];

                  updated[i] = answer;

                  return { ...prev, answers: updated };
                });
              }}
            />
          </div>
        ))}

        {/* Submit Button */}

        <Button
          size="sm"
          className="mt-2"
          disabled={isExecuting}
          onClick={async () => {
            setIsExecuting(true);
            updateProgress(
              "Preparing slide plan",
              15,
              "Parsing your answers and building the outline.",
            );

            try {
              // -------------------------------------------------------------

              // 1. PREPARE PLAN FOR EXECUTOR

              // -------------------------------------------------------------

              const dynamicSlideCount = extractSlideCount(
                localPlan.answers || [],
              );

              const existingHints = (localPlan as any).memory_hints || {};

              const planWithAnswers = {
                ...localPlan,

                clarifying_answers: localPlan.answers || [],

                memory_hints: {
                  ...existingHints,

                  presentation: {
                    ...(existingHints.presentation || {}),

                    ...(dynamicSlideCount
                      ? { desired_slide_count: dynamicSlideCount }
                      : {}),
                  },
                },
              };

              console.log(
                "?? Sending updated plan to executor:",
                planWithAnswers,
              );

              // -------------------------------------------------------------

              // 2. RUN EXECUTOR  (/agentic_executor)

              // -------------------------------------------------------------

              const execRes = await fetch(EXECUTION_ENDPOINT, {
                method: "POST",

                headers: { "Content-Type": "application/json" },

                body: JSON.stringify({
                  plan: planWithAnswers,

                  context: {
                    message: "User answered clarifying questions.",

                    clarifying_answers: localPlan.answers || [],

                    source: "frontend-ui",
                  },
                }),
              });

              const rawExec = await execRes.text();

              console.log("?? Executor raw:", rawExec);

              const execData = JSON.parse(rawExec || "{}");

              const outlineFromExec =
                Array.isArray(execData.slide_outline) &&
                execData.slide_outline.length > 0
                  ? execData.slide_outline
                  : [];
              const deckOverview =
                Array.isArray(execData.deck_overview) &&
                execData.deck_overview.length > 0
                  ? execData.deck_overview
                  : outlineFromExec;

              const slideOutline = deckOverview;

              if (slideOutline.length === 0) {
                alert(
                  "? Executor returned no slides. Check backend /agentic_executor.",
                );

                updateProgress(
                  "Generation failed",
                  0,
                  "No slide outline returned from the executor.",
                );
                return;
              }

              console.log("?? Executor produced slides:", slideOutline.length);
              updateProgress(
                "Slide overview ready",
                60,
                "Review and edit the slide content below, then click Download PPTX.",
              );

              setSlides(slideOutline);

              setCurrentPlan(planWithAnswers);

              const deckSpec = buildDeckSpecFromOutline(
                slideOutline,
                planWithAnswers,
                currentDomain || "Tax",
              );

              setArtifact({
                kind: "slides",
                status: "ready",
                content: {
                  deckSpec,
                  plan: planWithAnswers,
                  previewSlides: [],
                  pptxDownloadUrl: "",
                },
              });

              setMessages((prev) => [
                ...prev,
                {
                  id: generateMessageId(),
                  role: "assistant",
                  content: formatOutlineForChat(outlineFromExec),
                  timestamp: new Date(),
                  category: "outline",
                },
              ]);

              return;
            } catch (err) {
              console.error("? Failed during PPT flow:", err);
              updateProgress(
                "Generation failed",
                0,
                "An unexpected error occurred during PPT generation.",
              );

              alert("PPT generation failed ? check console.");
            } finally {
              setIsExecuting(false);
            }
          }}
        >
          {isExecuting
            ? "Updating Slides..."
            : "Submit Answers & Update Slides"}
        </Button>

        {progressStage && (
          <div className="mt-4 rounded-xl border bg-white/70 p-3 shadow-sm">
            <div className="flex items-center gap-2 text-sm font-medium text-foreground">
              {progressValue >= 100 ? (
                <Check className="h-4 w-4 text-emerald-600" />
              ) : (
                <Loader2 className="h-4 w-4 animate-spin text-sky-600" />
              )}
              <span>{progressStage}</span>
            </div>

            <Progress value={progressValue} className="mt-3" />

            <p className="mt-2 text-xs text-muted-foreground">
              {progressDetail ||
                "Generating slides. This usually takes 20-60 seconds depending on complexity."}
            </p>
          </div>
        )}
      </div>

    </div>
  );
}

function EditableSlidesView() {
  const { slides, updateSlide } = useSlides();

  if (!slides.length) return null;

  return (
    <div className="mt-6 space-y-4">
      <h3 className="text-lg font-semibold text-sky-700">Slide Outline</h3>

      {slides.map((slide) => (
        <div
          key={slide.index}
          className="rounded-xl border bg-white/80 p-4 shadow-sm"
        >
          <input
            value={slide.title}
            onChange={(e) =>
              updateSlide(slide.index, { title: e.target.value })
            }
            className="mb-2 w-full rounded-md border px-2 py-1 text-sm font-medium"
          />

          <textarea
            value={slide.description || ""}
            onChange={(e) =>
              updateSlide(slide.index, { description: e.target.value })
            }
            className="mb-2 w-full rounded-md border px-2 py-1 text-sm"
            rows={2}
            placeholder="Describe the purpose or context for this slide..."
          />

          <input
            value={slide.subtitle || ""}
            onChange={(e) =>
              updateSlide(slide.index, { subtitle: e.target.value })
            }
            placeholder="Slide subheading (optional)"
            className="mb-2 w-full rounded-md border px-2 py-1 text-sm"
          />

          <textarea
            value={(slide.content?.paragraphs || []).join("\n")}
            onChange={(e) =>
              updateSlide(slide.index, {
                content: {
                  paragraphs: e.target.value
                    .split(/\r?\n+/)
                    .map((p) => p.trim())
                    .filter(Boolean),
                  bullets: slide.content?.bullets || [],
                },
              })
            }
            className="mb-2 w-full rounded-md border px-2 py-1 text-sm"
            rows={4}
            placeholder="Paragraphs (one per line)"
          />

          <textarea
            value={(slide.content?.bullets || []).join("\n")}
            onChange={(e) =>
              updateSlide(slide.index, {
                content: {
                  paragraphs: slide.content?.paragraphs || [],
                  bullets: e.target.value
                    .split(/\r?\n+/)
                    .map((b) => b.trim())
                    .filter(Boolean),
                },
              })
            }
            className="w-full rounded-md border px-2 py-1 text-sm"
            rows={4}
            placeholder="Bullets (one per line)"
          />

          <div className="mt-2 flex items-center justify-between text-xs text-muted-foreground">
            <span>Type: {slide.type}</span>

            <span>Index: {slide.index + 1}</span>
          </div>
        </div>
      ))}
    </div>
  );
}


const formatOutlineForChat = (slides: any[]) => {
  if (!Array.isArray(slides) || slides.length === 0) return "Outline not available."
  const lines = slides.slice(0, 12).map((s, idx) => {
    const title = s.title || `Slide ${idx + 1}`
    const desc = s.description ? ` — ${s.description}` : ""
    return `${idx + 1}. ${title}${desc}`
  })
  const extra =
    slides.length > 12 ? `\n… and ${slides.length - 12} more slides.` : ""
  return `Outline:\n${lines.join("\n")}${extra}`
}

const formatOutlineSnapshotForChat = (slides: any[]) => {
  if (!Array.isArray(slides) || slides.length === 0) {
    return "Slide deck outline saved."
  }
  const lines = slides.slice(0, 10).map((s, idx) => {
    const title = s.title || `Slide ${idx + 1}`
    const paragraph =
      (s.content?.paragraphs || [])[0] ||
      s.description ||
      ""
    const bullets = (s.content?.bullets || []).slice(0, 2)
    const bulletText = bullets.length ? ` (${bullets.join("; ")})` : ""
    const detail = paragraph ? ` — ${paragraph}` : ""
    return `${idx + 1}. ${title}${detail}${bulletText}`
  })
  const extra =
    slides.length > 10 ? `\n… and ${slides.length - 10} more slides.` : ""
  return `Slide deck outline (saved):\n${lines.join("\n")}${extra}`
}

const buildDeckSpecFromOutline = (
  slides: any[],
  plan: any,
  domain: string,
) => {
  return {
    deck: {
      title: plan?.objective || "Presentation",
      audience: plan?.scope?.audience || "",
      tone: plan?.scope?.tone || "",
      domain: domain || plan?.scope?.domain || "",
    },
    constraints: {
      maxSlides: slides.length,
      bulletsPerSlideMax: 5,
      noNewFacts: true,
    },
    slides: slides.map((s: any, idx: number) => ({
      index: typeof s.index === "number" ? s.index : idx,
      id: s.id || `slide-${idx + 1}`,
      type: s.type || "text",
      layout: s.type || "text",
      title: s.title || `Slide ${idx + 1}`,
      subtitle: s.subtitle || "",
      description: s.description || "",
      bullets: (s.content?.bullets || []).map((b: any) => ({
        text: b.text || b,
        status: "draft",
        evidence: [],
      })),
      notes: (s.content?.paragraphs || []).join("\n"),
      content: s.content || { paragraphs: [], bullets: [] },
      data_hints: s.data_hints || {},
    })),
  }
}

function CompanyBrainPageInner() {

  const [messages, setMessages] = useState<Message[]>([
    buildInitialAssistantMessage(),
  ]);

  const [input, setInput] = useState("");

  const [, setChats] = useState<any[]>([]);

  const [currentChatId, setCurrentChatId] = useState<string | null>(null);

  // Prefer Clerk user; gracefully fall back to app auth context if Clerk is unavailable.
  const { user: authUser } = useAuth();
  let clerkUser: ReturnType<typeof useUser>["user"] = null;
  let isUserLoaded = false;
  try {
    const clerkState = useUser();
    clerkUser = clerkState.user;
    isUserLoaded = clerkState.isLoaded;
  } catch {
    // If Clerk context is missing for this render tree, fallback to app auth state.
    isUserLoaded = true;
  }
  const effectiveUserId = clerkUser?.id ?? authUser?.id ?? null;
  const isUserReady = isUserLoaded || Boolean(authUser?.id);

  const [isLoading, setIsLoading] = useState(false);
  const [chatHistoryError, setChatHistoryError] = useState<string | null>(null);

  const [isStreaming, setIsStreaming] = useState(false); // ?? added

  const [currentStreamingText, setCurrentStreamingText] = useState("");

  const [thinkingMode, setThinkingMode] = useState(false); // ?? added

  const [currentDomain, setCurrentDomain] = useState<string>("Tax");

  const [planPresentationMode, setPlanPresentationMode] = useState(false);

  const [showSuggestions, setShowSuggestions] = useState(false);
  const [showPromptsDialog, setShowPromptsDialog] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(true);
  const [morph, setMorph] = useState<MorphState>({
    active: false,
    started: false,
  });

  const [activeCategory, setActiveCategory] = useState("all");
  const [suggestionSeed, setSuggestionSeed] = useState(0);

  const [isCopied, setIsCopied] = useState(false);
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);
  const [detailsOpenByMessageId, setDetailsOpenByMessageId] = useState<Record<string, boolean>>({});

  const [isDownloadingPpt, setIsDownloadingPpt] = useState(false);

  const [isExportingPdf, setIsExportingPdf] = useState(false);

  const [isGeneratingMemo, setIsGeneratingMemo] = useState(false);

  const searchParams = useSearchParams();
  const hydratedNewChatRef = useRef(false);
  const lastProcessedChatIdRef = useRef<string | null>(null);
  const activeChatIdRef = useRef<string | null>(null);
  const replaceCompanyBrainUrl = useCallback((url = "/dashboard/modules/company-brain") => {
    if (typeof window === "undefined") return;
    window.history.replaceState(window.history.state, "", url);
  }, []);

  // -------------------------
  // Cosmos DB — Load Chats
  // -------------------------
  const loadChats = useCallback(async () => {
    if (!isUserReady || !effectiveUserId) return;

    try {
      console.log("[CompanyBrain] loading chats from Cosmos");
      const chatList = await getChats(effectiveUserId);
      console.log("[CompanyBrain] chats loaded:", chatList.length);
      setChatHistoryError(null);
      setChats(chatList as any[]);
    } catch (err) {
      console.error("[CompanyBrain] failed to load chats:", err);
      setChatHistoryError(
        err instanceof ChatHistoryError
          ? err.message
          : "Chat history is temporarily unavailable."
      );
    }
  }, [isUserReady, effectiveUserId]);

  useEffect(() => {
    loadChats();
  }, [loadChats]);

  const hydrateChatHistory = useCallback((chatDoc: any) => {
    if (!chatDoc?.messages || !Array.isArray(chatDoc.messages)) {
      setMessages([buildInitialAssistantMessage()]);

      return;
    }

    const restoredMessages: Message[] = chatDoc.messages.map(
      (entry: any, index: number) => ({
        id: entry.id ?? `${chatDoc.id}-${index}`,

        role: (entry.role as Message["role"]) || "assistant",

        content: entry.content ?? "",

        timestamp: entry.createdAt ? toDateValue(entry.createdAt) : new Date(),

        category: entry.category,

        research_sources: entry.research_sources,

        optimized_query: entry.optimized_query,

        clarifying_questions: entry.clarifying_questions,
      }),
    );

    // Guard against persisted duplicate IDs (e.g. legacy streamed rows) to keep
    // React keys stable. Keep the latest occurrence for each ID.
    const dedupedRestoredMessages: Message[] = [];
    const seenMessageIds = new Set<string>();
    for (let i = restoredMessages.length - 1; i >= 0; i -= 1) {
      const message = restoredMessages[i];
      if (seenMessageIds.has(message.id)) continue;
      seenMessageIds.add(message.id);
      dedupedRestoredMessages.unshift(message);
    }

    const normalizedHistory =
      dedupedRestoredMessages.length > 0 &&
        dedupedRestoredMessages[0].id === INITIAL_ASSISTANT_MESSAGE_ID
        ? dedupedRestoredMessages
        : [buildInitialAssistantMessage(), ...dedupedRestoredMessages];

    // Avoid setting messages if the current UI already matches to prevent
    // unnecessary re-renders that can trigger update loops.
    try {
      const current = messagesRef.current;
      const same =
        Array.isArray(current) &&
        current.length === normalizedHistory.length &&
        (current.length === 0 || current[0]?.id === normalizedHistory[0]?.id);

      if (Array.isArray(current) && current.length > normalizedHistory.length) {
        return;
      }

      if (!same) {
        setMessages(normalizedHistory);
      }
    } catch (e) {
      setMessages(normalizedHistory);
    }
  }, []);

  // Keep a ref cache of messages to perform shallow comparisons inside
  // callbacks/effects without creating new deps that would force re-creation.
  const messagesRef = useRef<Message[]>(messages);

  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  const visibleMessages = useMemo(
    () => messages.filter((message) => message.role !== "system"),
    [messages],
  );
  const hasUserMessages = useMemo(
    () => visibleMessages.some((message) => message.role === "user"),
    [visibleMessages],
  );
  const hasRenderableMessages = visibleMessages.length > 0;
  const { currentPlan, setCurrentPlan } = usePlan();

  const { slides, setSlides } = useSlides();
  const { artifact, setArtifact, updateArtifactContent } = useArtifact();
  const lastOutlineSnapshotIdRef = useRef<string | null>(null);

  const chatIdFromQuery = searchParams.get("chat");

  useEffect(() => {
    if (typeof window === "undefined") return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setPrefersReducedMotion(media.matches);
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  useLayoutEffect(() => {
    if (typeof window === "undefined") return;
    const rawMorph = window.sessionStorage.getItem(MORPH_KEY);
    if (!rawMorph) return;
    window.sessionStorage.removeItem(MORPH_KEY);
    try {
      const parsed = JSON.parse(rawMorph) as {
        ts?: number;
        pathname?: string;
        from?: MorphRect;
      };
      const isFresh =
        typeof parsed.ts === "number" && Date.now() - parsed.ts <= 2000;
      const samePath =
        !parsed.pathname || parsed.pathname === window.location.pathname;
      if (
        !isFresh ||
        !samePath ||
        !parsed.from ||
        typeof parsed.from.x !== "number" ||
        typeof parsed.from.y !== "number" ||
        typeof parsed.from.width !== "number" ||
        typeof parsed.from.height !== "number"
      ) {
        return;
      }
      setMorph({ active: true, started: false, from: parsed.from });
    } catch {
      // ignore malformed session payloads
    }
  }, []);

  // Reset state when explicitly navigating to ?chat=new
  useEffect(() => {
    if (chatIdFromQuery !== "new") return;

    hydratedNewChatRef.current = false;
    lastProcessedChatIdRef.current = null;

    if (currentChatId !== null) {
      setCurrentChatId(null);
    }

    // Ensure we show a clean conversation when starting a new chat
    if (
      messages.length !== 1 ||
      messages[0]?.id !== INITIAL_ASSISTANT_MESSAGE_ID
    ) {
      setMessages([buildInitialAssistantMessage()]);
    }
  }, [chatIdFromQuery, currentChatId]);

  useEffect(() => {
    console.log("[CompanyBrain] chatIdFromQuery change effect fired", {
      chatIdFromQuery,
      currentChatId,
    });

    if (!chatIdFromQuery || chatIdFromQuery === currentChatId) {
      return;
    }

    if (lastProcessedChatIdRef.current === chatIdFromQuery) {
      return;
    }

    // If the chat id is the placeholder "new", treat it as a fresh session once
    if (chatIdFromQuery === "new") {
      if (!hydratedNewChatRef.current) {
        hydrateChatHistory({ id: "new", messages: [] });
        hydratedNewChatRef.current = true;
      }
      if (currentChatId !== null) {
        setCurrentChatId(null);
      }
      lastProcessedChatIdRef.current = chatIdFromQuery;
      return;
    }
    hydratedNewChatRef.current = false;

    // Fetch full chat with messages from API
    const loadFullChat = async () => {
      if (!effectiveUserId) return;

      try {
        const fullChat = await getChat(chatIdFromQuery, effectiveUserId);
        if (fullChat) {
          setChatHistoryError(null);
          if (currentChatId !== chatIdFromQuery) {
            setCurrentChatId(chatIdFromQuery);
          }
          lastProcessedChatIdRef.current = chatIdFromQuery;
          hydrateChatHistory(fullChat);
        } else {
          // Chat not found, hydrate with empty messages
          if (currentChatId !== chatIdFromQuery) {
            setCurrentChatId(chatIdFromQuery);
          }
          lastProcessedChatIdRef.current = chatIdFromQuery;
          hydrateChatHistory({ id: chatIdFromQuery, messages: [] });
        }
      } catch (err) {
        console.error("[CompanyBrain] failed to load chat:", err);
        setChatHistoryError(
          err instanceof ChatHistoryError
            ? err.message
            : "Chat history is temporarily unavailable."
        );
      }
    };

    loadFullChat();
  }, [chatIdFromQuery, currentChatId, hydrateChatHistory, effectiveUserId]);

  const [attachedFiles, setAttachedFiles] = useState<
    Array<{ name: string; content: string; size: number }>
  >([]);

  const [isProcessingFiles, setIsProcessingFiles] = useState(false);
  const [isDragOverInput, setIsDragOverInput] = useState(false);
  const [pendingUploadNames, setPendingUploadNames] = useState<string[]>([]);

  // Web search and deep research toggles

  const [webSearchEnabled, setWebSearchEnabled] = useState(false);

  const [deepResearchEnabled, setDeepResearchEnabled] = useState(false);
  const [clientContextEnabled, setClientContextEnabled] = useState(false);
  const [reasoningSteps, setReasoningSteps] = useState<string[]>([]);
  const [activeReasoningStep, setActiveReasoningStep] = useState<string | null>(
    null,
  );
  const reasoningTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const webSearchTogglingRef = useRef(false);
  const composerRef = useRef<HTMLDivElement | null>(null);
  const chatTargetRef = useRef<HTMLDivElement | null>(null);
  const suggestionsLayerRef = useRef<HTMLDivElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const isComposingRef = useRef(false);
  const currentStreamingTextRef = useRef("");

  const autoResizeTextarea = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  };

  const handleInputChange = (value: string) => {
    setInput(value);
    autoResizeTextarea();
  };

  const handleToggleSuggestions = () => {
    setShowSuggestions((prev) => !prev);
  };

  const handleToggleClientContext = () => {
    setClientContextEnabled((prev) => !prev);
  };

  const handleDownloadPowerPointClick = () => {
    void handleDownloadPowerPoint();
  };

  const setStreamingText = (value: string | ((prev: string) => string)) => {
    if (typeof value === "function") {
      setCurrentStreamingText((prev) => {
        const next = value(prev);
        currentStreamingTextRef.current = next;
        return next;
      });
    } else {
      currentStreamingTextRef.current = value;
      setCurrentStreamingText(value);
    }
  };

  // Debug: log when attachedFiles changes

  useEffect(() => {
    console.log("?? Attached files:", attachedFiles.length, attachedFiles);
  }, [attachedFiles]);

  // Debug: Log whenever webSearchEnabled changes

  useEffect(() => {
    console.log("?? webSearchEnabled state changed to:", webSearchEnabled);
  }, [webSearchEnabled]);

  // If deep research is enabled, web search is always enabled

  useEffect(() => {
    if (deepResearchEnabled && !webSearchEnabled) {
      setWebSearchEnabled(true);
    }
  }, [deepResearchEnabled, webSearchEnabled]);

  useEffect(() => {
    autoResizeTextarea();
  }, [input]);

  useEffect(() => {
    if (!showSuggestions) return;

    const onPointerDown = (event: MouseEvent) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (suggestionsLayerRef.current?.contains(target)) return;
      setShowSuggestions(false);
    };

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setShowSuggestions(false);
    };

    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [showSuggestions]);

  const messagesContainerRef = useRef<HTMLDivElement | null>(null);

  const { showScrollButton, scrollToBottom } =
    useChatScroll(messagesContainerRef);

  const processedPromptRef = useRef<string | null>(null);

  const streamingAssistantIdRef = useRef<string | null>(null); // ?? added

  const planMessageIdRef = useRef<string | null>(null); // ?? added

  useEffect(() => {
    if (artifact.kind !== "slides" || !artifact.content?.deckSpec) return;
    const spec = artifact.content.deckSpec as any;
    if (Array.isArray(spec)) {
      setSlides(spec);
      return;
    }
    if (spec && Array.isArray(spec.slides)) {
      setSlides(spec.slides);
    }
  }, [artifact, setSlides]);

  useEffect(() => {
    if (artifact.kind !== "slides") return;
    const snapshot = artifact.content?.outlineSnapshot;
    if (!snapshot?.id) return;
    if (lastOutlineSnapshotIdRef.current === snapshot.id) return;
    lastOutlineSnapshotIdRef.current = snapshot.id;

    setMessages((prev) => [
      ...prev,
      {
        id: generateMessageId(),
        role: "assistant",
        content: formatOutlineSnapshotForChat(snapshot.slides || []),
        timestamp: new Date(),
        category: "outline_snapshot",
      },
    ]);
  }, [artifact]);

  const [htmlManifest, setHtmlManifest] = useState<any | null>(null);

  const escapeHtml = (value: unknown) =>
    String(value ?? "")
      .replace(/&/g, "&amp;")

      .replace(/</g, "&lt;")

      .replace(/>/g, "&gt;")

      .replace(/"/g, "&quot;")

      .replace(/'/g, "&#39;");

  const encodeJsonAttr = (value: unknown) =>
    escapeHtml(JSON.stringify(value ?? {}));

  const renderSlideSection = (slide: any, idx: number) => {
    const title = escapeHtml(slide.title ?? `Slide ${idx + 1}`);

    const narrativeHtml =
      typeof slide.narrative_html === "string" && slide.narrative_html.trim()
        ? slide.narrative_html
        : escapeHtml(slide.narrative_md ?? "")
          .replace(/\r?\n\r?\n/g, "</p><p>")

          .replace(/\r?\n/g, "<br />");

    let payloadHtml = "";

    if (slide?.render_payload && typeof slide.render_payload === "object") {
      payloadHtml = Object.entries(slide.render_payload)

        .map(([key, value]) => {
          const escapedKey = escapeHtml(key);

          if (
            typeof value === "string" &&
            (value.startsWith("data:image") ||
              /\.(png|jpg|jpeg|svg)$/i.test(value))
          ) {
            return `

              <div class="slide-preview__payload-item">

                <strong>${escapedKey}</strong><br />

                <img src="${value}" alt="${escapedKey}" style="max-width:100%; border-radius:8px; margin-top:8px;" />

              </div>

                            `;
          }

          if (typeof value === "object" && value !== null) {
            return `

              <details class="slide-preview__payload-item">

                <summary><strong>${escapedKey}</strong></summary>

                <pre>${escapeHtml(JSON.stringify(value, null, 2))}</pre>

              </details>

                            `;
          }

          return `<div class="slide-preview__payload-item"><strong>${escapedKey}:</strong> ${escapeHtml(
            String(value),
          )}</div>`;
        })

        .join("");
    }

    let supplementalHtml = "";

    if (
      slide?.render_payload &&
      typeof slide.render_payload === "object" &&
      Array.isArray(slide.render_payload.headers) &&
      Array.isArray(slide.render_payload.rows)
    ) {
      const headers = slide.render_payload.headers as string[];

      const rows = slide.render_payload.rows as string[][];

      supplementalHtml = `

        <table class="slide-preview__table">

          <thead>

            <tr>${headers.map((h) => `<th>${escapeHtml(h)}</th>`).join("")}</tr>

          </thead>

          <tbody>

            ${rows

          .map(
            (row) =>
              `<tr>${row
                .map((cell) => `<td>${escapeHtml(cell)}</td>`)
                .join("")}</tr>`,
          )

          .join("")}

          </tbody>

        </table>

                    `;
    } else if (
      slide?.render_payload &&
      typeof slide.render_payload === "object" &&
      Array.isArray(slide.render_payload.series) &&
      Array.isArray(slide.render_payload.categories)
    ) {
      const categories = slide.render_payload.categories as unknown[];

      const series = slide.render_payload.series as Array<{
        name?: string;
        values?: unknown[];
      }>;

      supplementalHtml = `

        <div class="slide-preview__chart">

          <div class="slide-preview__chart-meta">

            <span>Chart type: ${escapeHtml(
        slide.render_payload.chart_type || "column",
      )}</span>

            <span>Categories: ${escapeHtml(categories.join(", "))}</span>

          </div>

          <ul class="slide-preview__chart-series">

            ${series

          .map(
            (s) =>
              `<li><strong>${escapeHtml(
                s?.name ?? "Series",
              )}:</strong> ${escapeHtml((s?.values ?? []).join(", "))}</li>`,
          )

          .join("")}

          </ul>

        </div>

                        `;
    }

    const dataAttrs: string[] = [];

    const slideType =
      slide.type || (supplementalHtml.includes("table") ? "table" : "content");

    dataAttrs.push(`data-type="${escapeHtml(slideType)}"`);

    if (slide.layout || slide.layout_variant) {
      dataAttrs.push(
        `data-layout="${escapeHtml(slide.layout || slide.layout_variant)}"`,
      );
    }

    if (slide.render_payload && typeof slide.render_payload === "object") {
      const payload = slide.render_payload;

      if (payload.chart_type)
        dataAttrs.push(`data-chart-type="${escapeHtml(payload.chart_type)}"`);

      if (payload.categories)
        dataAttrs.push(
          `data-categories='${encodeJsonAttr(payload.categories)}'`,
        );

      if (payload.series)
        dataAttrs.push(`data-series='${encodeJsonAttr(payload.series)}'`);

      if (payload.headers)
        dataAttrs.push(`data-headers='${encodeJsonAttr(payload.headers)}'`);

      if (payload.rows)
        dataAttrs.push(`data-rows='${encodeJsonAttr(payload.rows)}'`);

      if (payload.image_description) {
        dataAttrs.push(
          `data-image-description="${escapeHtml(payload.image_description)}"`,
        );
      }

      if (payload.layout)
        dataAttrs.push(`data-layout="${escapeHtml(payload.layout)}"`);
    }

    return `

      <section class="slide-preview" ${dataAttrs.join(" ")}>

        <header class="slide-preview__header">

          <span class="slide-preview__index">${(slide.index ?? idx) + 1}.</span>

          <h3 class="slide-preview__title">${title}</h3>

        </header>

        ${narrativeHtml
        ? `<div class="slide-preview__narrative"><p>${narrativeHtml}</p></div>`
        : ""
      }

        ${supplementalHtml}

        ${payloadHtml
        ? `<div class="slide-preview__payload">${payloadHtml}</div>`
        : ""
      }

      </section>

                    `;
  };

  const buildSlidesMarkup = (manifest: any, fallbackSlides?: any[]) => {
    if (!manifest && (!fallbackSlides || !fallbackSlides.length)) return "";

    if (manifest) {
      if (
        typeof manifest.rendered_html === "string" &&
        manifest.rendered_html.trim()
      ) {
        return manifest.rendered_html;
      }

      if (typeof manifest.html === "string" && manifest.html.trim()) {
        return manifest.html;
      }
    }

    const fromManifest = manifest?.presentation?.slides;

    const slidesSource = Array.isArray(fromManifest)
      ? fromManifest
      : Array.isArray(manifest?.slides)
        ? manifest.slides
        : Array.isArray(fallbackSlides)
          ? fallbackSlides
          : [];

    if (!slidesSource.length) return "";

    return slidesSource

      .map((slide: any, idx: number) => {
        if (
          typeof slide?.html_fragment === "string" &&
          slide.html_fragment.includes("<section")
        ) {
          return slide.html_fragment;
        }

        return renderSlideSection(slide, idx);
      })

      .join("");
  };

  const SLIDE_PREVIEW_STYLES = `

    .slide-preview { border: 1px solid #e2e8f0; border-radius: 16px; background: #ffffff; padding: 16px; margin-bottom: 16px; box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05); }

    .slide-preview__header { display: flex; align-items: baseline; gap: 12px; margin-bottom: 12px; }

    .slide-preview__index { font-size: 0.95rem; font-weight: 600; color: #0f172a; }

    .slide-preview__title { margin: 0; font-size: 1.3rem; font-weight: 600; color: #0f172a; }

    .slide-preview__narrative p { margin: 0.5rem 0; line-height: 1.6; color: #1e293b; }

    .slide-preview__payload { margin-top: 12px; font-size: 0.9rem; color: #334155; display: grid; gap: 12px; }

    .slide-preview__payload-item { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; }

    .slide-preview__payload-item pre { font-size: 0.75rem; max-height: 240px; overflow: auto; margin: 8px 0 0; background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 8px; }

    .slide-preview__payload-item summary { cursor: pointer; }

    .slide-preview__table { width: 100%; border-collapse: collapse; margin-top: 16px; box-shadow: inset 0 0 0 1px #e2e8f0; border-radius: 12px; overflow: hidden; }

    .slide-preview__table th { background: #2A8FBD; color: #fff; padding: 10px; font-weight: 600; text-align: left; }

    .slide-preview__table td { padding: 10px; border-top: 1px solid #e2e8f0; }

    .slide-preview__chart { background: #f1f5f9; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; margin-top: 16px; }

    .slide-preview__chart-meta { display: flex; gap: 12px; font-size: 0.85rem; color: #475569; margin-bottom: 8px; flex-wrap: wrap; }

    .slide-preview__chart-series { margin: 0; padding-left: 18px; color: #1e293b; }

                `;

  const buildPresentationDocument = (
    slidesMarkup: string,
    titleText: string,
    subtitleText: string,
  ) => {
    const safeTitle = escapeHtml(titleText);

    const safeSubtitle = escapeHtml(subtitleText || "Generated by Company Brain");

    return `<!doctype html>

<html>

  <head>

    <meta charset="utf-8" />

    <title>${safeTitle}</title>

    <style>

      body { font-family: Inter, system-ui, -apple-system, Segoe UI, sans-serif; color: #0f172a; margin: 0; padding: 32px; background: #f8fafc; }

      .presentation-wrapper { max-width: 960px; margin: 0 auto; display: grid; gap: 24px; }

      ${SLIDE_PREVIEW_STYLES}

    </style>

  </head>

  <body>

    <main class="presentation-wrapper" data-title="${safeTitle}" data-subtitle="${safeSubtitle}">

      ${slidesMarkup}

    </main>

  </body>

                    </html>`;
  };

  const downloadPresentation = async (
    manifest: any,

    finalizedSlides: any[],

    plan: SkyworkStylePlan,

    domain: string,
  ) => {
    const parseMarkdownSections = (md: string) => {
      const paragraphs: string[] = [];
      const bullets: string[] = [];
      const buffer: string[] = [];

      const flushBuffer = () => {
        if (buffer.length) {
          paragraphs.push(buffer.join(" "));
          buffer.length = 0;
        }
      };

      for (const rawLine of (md || "").split("\n")) {
        const line = rawLine.trim();
        if (!line) {
          flushBuffer();
          continue;
        }
        if (line.startsWith("#")) {
          flushBuffer();
          continue;
        }
        if (line.startsWith("-") || line.startsWith("*")) {
          flushBuffer();
          bullets.push(line.replace(/^[-*]\s*/, ""));
          continue;
        }
        buffer.push(line);
      }
      flushBuffer();
      return { paragraphs, bullets };
    };

    const buildOutlineFromFinalized = (slides: any[]) =>
      slides.map((slide: any, idx: number) => {
        const narrative = slide?.narrative_md || "";
        const sections = parseMarkdownSections(narrative);
        const description =
          sections.paragraphs[0] ||
          (sections.bullets.length ? sections.bullets[0] : "");

        return {
          index: typeof slide?.index === "number" ? slide.index : idx,
          type: slide?.type === "section" ? "section_title" : "text",
          title: slide?.title || `Slide ${idx + 1}`,
          subtitle: "",
          description,
          content: {
            paragraphs: sections.paragraphs,
            bullets: sections.bullets,
          },
          data_hints: slide?.render_payload || {},
        };
      });

    const slidesMarkup = buildSlidesMarkup(manifest, finalizedSlides);

    if (!slidesMarkup) return;

    const titleText = plan.objective || "Company Brain Deck";

    const subtitleText =
      plan.phases && plan.phases.length ? plan.phases.join("  ") : domain;

    const htmlDocument = buildPresentationDocument(
      slidesMarkup,
      titleText,
      subtitleText,
    );

    const desiredSlideCount =
      (plan as any)?.memory_hints?.preferences?.desired_slide_count ??
      (plan as any)?.memory_hints?.presentation?.desired_slide_count ??
      finalizedSlides.length;

    setIsDownloadingPpt(true);

    try {
      const looksLikeOutline =
        Array.isArray(finalizedSlides) &&
        finalizedSlides.length > 0 &&
        finalizedSlides.every(
          (slide: any) =>
            typeof slide?.description === "string" ||
            typeof slide?.content === "object",
        );

      const slideOutline = looksLikeOutline
        ? finalizedSlides
        : buildOutlineFromFinalized(finalizedSlides);

      const generatorBody = {
        plan,
        slide_outline: slideOutline,
        title: titleText,
        subtitle: subtitleText,
        download: true,
        use_html_templates: false,
        use_deckspec_only: true,
        client_name: "Company Client",
      };

      const genRes = await fetch(GENERATE_PPT_ENDPOINT, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(generatorBody),
      });

      if (genRes.ok) {
        const pptBlob = await genRes.blob();
        const filename = `COMPANY_Brain_${new Date().toISOString().split("T")[0]}.pptx`;
        downloadBlob(pptBlob, filename);
        const pptxUrl = URL.createObjectURL(pptBlob);
        updateArtifactContent({ pptxDownloadUrl: pptxUrl });
        return;
      }

      const errText = await genRes.text().catch(() => "");
      console.error("PPT generator failed:", errText);

      const blob = await downloadPowerPoint({
        message: titleText,
        title: titleText,
        subtitle: subtitleText,
        domain,
        history: [],
        html: htmlDocument,
        desired_slide_count: desiredSlideCount,
      });

      const filename = `COMPANY_Brain_${new Date().toISOString().split("T")[0]}.pptx`;
      downloadBlob(blob, filename);
      const pptxUrl = URL.createObjectURL(blob);
      updateArtifactContent({ pptxDownloadUrl: pptxUrl });
    } finally {
      setIsDownloadingPpt(false);
    }
  };

  const suggestions = useMemo(
    () => ({
      all: [
        "Identify the missing facts before answering this Dutch tax question and explain why each fact matters.",
        "Create an issue tree for this client matter with tax area, jurisdiction, period, assumptions, sources needed, and senior review triggers.",
        "Turn these client facts into a preliminary COMPANY ADVISORY tax analysis with assumptions, source support needed, risks, and next steps.",
        "Review this draft tax answer for overstatements, unsupported claims, missing facts, and client-readiness issues.",
      ],
      cit: [
        "Analyze the Dutch participation exemption for this structure and list the ownership, motive, asset mix, and anti-abuse facts still needed.",
        "Assess interest deductibility for an intra-group financing arrangement under Dutch CIT rules, including earnings stripping and anti-base erosion points.",
        "Prepare a Dutch fiscal unity issue note covering eligibility, risks, loss utilization, and transaction impact.",
        "Draft a corporate income tax filing position note with facts, assumptions, risk rating, and source checklist.",
      ],
      vat: [
        "Determine the VAT place of supply for this transaction and identify fixed establishment, exemption, invoicing, and reverse charge facts needed.",
        "Create a VAT treatment matrix for supplies of goods and services involving Dutch and EU parties.",
        "Review whether a transfer of going concern treatment may apply and what facts/documents are required.",
        "Prepare client questions for VAT recovery, pro rata, and partial exemption analysis.",
      ],
      international: [
        "Analyze treaty entitlement and beneficial ownership for this cross-border payment, including PPT, substance, and anti-abuse review points.",
        "Assess permanent establishment risk from these activities and identify the missing facts that could change the conclusion.",
        "Compare domestic Dutch WHT relief, EU directive relief, and treaty relief for this payment flow.",
        "Build a source hierarchy for an international tax memo using Dutch law, treaty articles, OECD commentary, and internal Company guidance.",
      ],
      transactions: [
        "Create a tax due diligence finding with issue, facts, tax impact, risk rating, recommendation, and SPA consideration.",
        "Assess the Dutch tax consequences of this acquisition structure, including financing, fiscal unity, WHT, VAT, and RETT touchpoints.",
        "Draft client information requests for an M&A tax due diligence workstream.",
        "Prepare a transaction step-plan tax risk review for senior manager or partner discussion.",
      ],
      controversy: [
        "Draft a careful response framework for a Dutch tax authority information request, with facts, evidence, source support, and points to avoid.",
        "Review this controversy position for burden of proof, procedural deadlines, penalties, and settlement considerations.",
        "Create an audit defense evidence checklist for this Dutch tax issue.",
        "Identify which statements in this draft may be too absolute for a tax authority response.",
      ],
    }),
    [],
  );

  // File attachment handlers

  const handleFileAttach = () => {
    console.log("?? Paperclip button clicked!");

    console.log("File input ref:", fileInputRef.current);

    fileInputRef.current?.click();

    console.log("File input clicked");
  };

  const processSelectedFiles = async (files: File[]) => {
    if (files.length === 0) return;
    setIsProcessingFiles(true);
    try {
      const formData = new FormData();
      const acceptedNames: string[] = [];
      for (const file of files) {
        if (file.size > 50 * 1024 * 1024) {
          alert(`File ${file.name} is too large. Maximum size is 50MB.`);
          continue;
        }
        formData.append("files", file, file.name);
        acceptedNames.push(file.name);
      }

      if (!formData.has("files")) return;
      setPendingUploadNames(acceptedNames);

      const response = await fetch(CHAT_PARSE_ATTACHMENTS_ENDPOINT, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const errText = await response.text().catch(() => "");
        throw new Error(errText || "Could not parse attachments.");
      }

      const payload = await response.json();
      const parsedAttachments = Array.isArray(payload?.attachments)
        ? payload.attachments
            .filter((item: any) => item?.name && typeof item?.content === "string")
            .map((item: any) => ({
              name: String(item.name),
              content: String(item.content),
              size: Number(item.size) || 0,
            }))
        : [];

      if (parsedAttachments.length > 0) {
        setAttachedFiles((prev) => [...prev, ...parsedAttachments]);
      }

      const parseErrors = Array.isArray(payload?.errors) ? payload.errors : [];
      if (parseErrors.length > 0) {
        alert(`Some files could not be processed:\n\n${parseErrors.join("\n")}`);
      }
    } catch (error) {
      console.error("Error processing files:", error);
      alert("Error processing files. Please try again.");
    } finally {
      setIsProcessingFiles(false);
      setPendingUploadNames([]);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    await processSelectedFiles(files);
  };

  const handleInputDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOverInput(true);
  };

  const handleInputDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOverInput(false);
  };

  const handleInputDrop = async (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOverInput(false);
    const droppedFiles = Array.from(e.dataTransfer.files || []);
    await processSelectedFiles(droppedFiles);
  };

  const removeAttachment = (index: number) => {
    setAttachedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  useEffect(() => {
    if (!showScrollButton) {
      scrollToBottom();
    }

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages, showScrollButton]);

  useEffect(() => {
    scrollToBottom();

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const serializeMessages = useCallback(
    () =>
      messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        createdAt:
          m.timestamp instanceof Date
            ? m.timestamp.toISOString()
            : new Date().toISOString(),
        category: m.category ?? null,
        research_sources: m.research_sources ?? [],
        optimized_query: m.optimized_query ?? null,
        clarifying_questions: m.clarifying_questions ?? [],
      })),
    [messages],
  );

  const persistUserMessage = useCallback(
    async (content: string) => {
      if (!content || !effectiveUserId) return null;

      const baseMessage = {
        role: "user" as const,
        content,
      };

      if (!currentChatId) {
        // Create new chat with first message
        const chatId = await createChat(effectiveUserId, content);
        setCurrentChatId(chatId);
        lastProcessedChatIdRef.current = chatId;
        loadChats(); // Refresh chat list
        return chatId;
      } else {
        // Add message to existing chat
        try {
          await addMessage(currentChatId, effectiveUserId, baseMessage);
          return currentChatId;
        } catch (err: any) {
          console.error("[CompanyBrain] persistUserMessage failed:", err);
          // If chat was deleted, create a new one
          const chatId = await createChat(effectiveUserId, content);
          setCurrentChatId(chatId);
          lastProcessedChatIdRef.current = chatId;
          loadChats();
          return chatId;
        }
      }
    },
    [currentChatId, effectiveUserId, loadChats],
  );

  const persistAssistantMessage = useCallback(
    async (message: Message, chatIdOverride?: string | null) => {
      const targetChatId = chatIdOverride || currentChatId;
      if (!message?.content || !targetChatId || !effectiveUserId) return;

      const baseMessage = {
        role: "assistant" as const,
        content: message.content,
        category: message.category ?? null,
        research_sources: message.research_sources ?? [],
        optimized_query: message.optimized_query ?? null,
        clarifying_questions: message.clarifying_questions ?? [],
      };

      try {
        await addMessage(targetChatId, effectiveUserId, baseMessage);
      } catch (err: any) {
        console.error("[CompanyBrain] persistAssistantMessage failed:", err);
        // If chat was deleted, create a new one with the message
        const chatId = await createChat(effectiveUserId, "Restored chat");
        await addMessage(chatId, effectiveUserId, baseMessage);
        setCurrentChatId(chatId);
        lastProcessedChatIdRef.current = chatId;
        activeChatIdRef.current = chatId;
        loadChats();
      }
    },
    [currentChatId, effectiveUserId, loadChats],
  );

  const buildHistoryForBackend = useCallback(
    (sourceMessages: Message[]): BackendMessage[] =>
      sourceMessages
        .filter(
          (message) =>
            message.id !== INITIAL_ASSISTANT_MESSAGE_ID &&
            message.category !== "plan" &&
            message.category !== "thinking",
        )
        .map((message) => ({
          role: message.role,
          content: message.content,
        })),
    [],
  );

  const sendMessage = useCallback(
    async (rawText: string) => {
      const trimmedInput = rawText.trim();

      if (!trimmedInput) return;

      const activeChatId = await persistUserMessage(trimmedInput);
      activeChatIdRef.current = activeChatId;
      if (activeChatId && (chatIdFromQuery === "new" || !chatIdFromQuery)) {
        replaceCompanyBrainUrl(`/dashboard/modules/company-brain?chat=${activeChatId}`);
      }

      // ?? CRITICAL: Capture attachments IMMEDIATELY before any state updates

      // State updates trigger re-renders which can cause closures to see stale/cleared state

      const attachmentsToSend = [...attachedFiles];

      console.log(
        `?? CAPTURED ${attachmentsToSend.length} attachments at start of sendMessage`,
      );

      if (attachmentsToSend.length > 0) {
        console.log(
          "?? Captured attachment details:",
          attachmentsToSend.map((f) => ({
            name: f.name,
            size: f.size,
            contentLength: f.content.length,
          })),
        );
      }

      const userMessage: Message = {
        id: generateMessageId(),

        role: "user",

        content: trimmedInput,

        timestamp: new Date(),
      };

      // Build history for backend: exclude system prompt and initial assistant message

      // Only send actual conversation messages (user/assistant pairs)

      // Exclude plan and thinking messages as they're UI-only (category="plan" or "thinking")

      // Regular assistant responses from thinking mode don't have a category, so they ARE included

      const historyForBackend: BackendMessage[] = buildHistoryForBackend(messages);

      console.log(
        `?? Sending ${historyForBackend.length} messages in history to backend`,
      );

      console.log(
        `?? Using ${attachmentsToSend.length} attachments (captured at start)`,
      );

      if (attachmentsToSend.length > 0) {
        console.log(
          "?? Attachment details:",
          attachmentsToSend.map((f) => ({
            name: f.name,
            size: f.size,
            contentLength: f.content.length,
          })),
        );
      }

      setMessages((previous) => [...previous, userMessage]);

      setInput("");
      setStreamingText("");
      const useStreamingResponse = !planPresentationMode;
      setIsLoading(planPresentationMode);
      setIsStreaming(useStreamingResponse);
      setReasoningSteps([]);
      setActiveReasoningStep(null);
      if (reasoningTimerRef.current) {
        clearInterval(reasoningTimerRef.current);
        reasoningTimerRef.current = null;
      }

      // DEBUG: Log the toggle states before making the request

      console.log("?? DEBUG: Toggle states before request:", {
        webSearchEnabled,

        deepResearchEnabled,

        thinkingMode,

        planPresentationMode,
      });

      try {
        if (planPresentationMode) {
          try {
            // Construct request body matching backend PPTRequest

            const planRequestBody = {
              message: trimmedInput,

              title: undefined, // optional: you can set from UI

              subtitle: undefined, // optional

              history: historyForBackend.map((msg) => ({
                role: msg.role,

                content: msg.content,
              })),

              domain: currentDomain || "Tax",

              html: undefined, // optional

              attachments: attachmentsToSend.map((f) => f.content),
            };

            console.log(
              "?? Sending plan request:",
              planRequestBody,
              `with ${attachmentsToSend.length} attachments`,
            );

            const response = await fetch(PLAN_ENDPOINT, {
              method: "POST",

              headers: { "Content-Type": "application/json" },

              body: JSON.stringify(planRequestBody),
            });

            if (!response.ok) {
              const text = await response.text().catch(() => "");

              console.error("? Planning API error:", text);

              throw new Error(
                text || `Planning API failed with ${response.status}`,
              );
            }

            const data: PlanningResponse = await response.json();

            console.log("? Planning response received:", data);

            if (!data?.success || !data?.plan) {
              throw new Error("Invalid PlanningResponse structure");
            }

            setCurrentPlan(data.plan);

            const assistantMessage: Message = {
              id: generateMessageId(),
              role: "assistant",
              content: JSON.stringify(data.plan),
              timestamp: new Date(),
              category: "plan",
            };

            setMessages((prev) => [...prev, assistantMessage]);
          } catch (error) {
            console.error("?? Plan flow failed:", error);

            setMessages((prev) => [
              ...prev,

              {
                id: generateMessageId(),

                role: "assistant",

                content:
                  "?? I couldnt generate a plan. Please check your input or try again later.",

                timestamp: new Date(),
              },
            ]);
          } finally {
            setIsLoading(false);

            // setPlanPresentationMode(false)
          }
        } else if (useStreamingResponse) {
          // --- Streaming (SSE) path ---
          const initialSteps = [
            STREAM_STATUS_LABELS.evaluating_intent,
            STREAM_STATUS_LABELS.analyzing_context,
            STREAM_STATUS_LABELS.generating_answer,
          ];
          setReasoningSteps(initialSteps);
          setActiveReasoningStep(initialSteps[0]);

          const streamPayload = {
            message: trimmedInput,

            history: historyForBackend,

            attachments: attachmentsToSend.map((f) => f.content),

            web_search_enabled: webSearchEnabled,

            deep_research_enabled: deepResearchEnabled,
            client_context_enabled: clientContextEnabled,
          };

          console.log("?? Sending streaming request:", {
            message: trimmedInput.substring(0, 50) + "...",

            historyCount: historyForBackend.length,

            attachmentsCount: attachmentsToSend.length,

            webSearchEnabled,

            deepResearchEnabled,
          });

          const response = await fetch(CHAT_STREAM_ENDPOINT, {
            method: "POST",

            headers: {
              "Content-Type": "application/json",

              Accept: "text/event-stream",

              "Cache-Control": "no-cache",
            },

            body: JSON.stringify(streamPayload),

            cache: "no-store",
          });

          if (!response.ok || !response.body) {
            throw new Error("Streaming endpoint failed");
          }

          const reader = response.body.getReader();

          const decoder = new TextDecoder();

          let buffer = "";

          const appendOrCreateAssistant = (chunk: string) => {
            // Remove the plan message when first token arrives

            if (!streamingAssistantIdRef.current && planMessageIdRef.current) {
              const planId = planMessageIdRef.current;

              setMessages((prev) => prev.filter((m) => m.id !== planId));

              planMessageIdRef.current = null;
            }

            if (!streamingAssistantIdRef.current) {
              const id = generateMessageId();

              streamingAssistantIdRef.current = id;
              setStreamingText(chunk);
            } else {
              setStreamingText((prev) => prev + chunk);
            }
          };

          const updateOrCreatePlan = (planText: string) => {
            if (!planMessageIdRef.current) {
              const id = generateMessageId();

              planMessageIdRef.current = id;

              setMessages((prev) => [
                ...prev,

                {
                  id,

                  role: "assistant",

                  content: planText, // Just the plan text, no "Plan:\n" prefix

                  timestamp: new Date(),

                  category: "thinking", // Use "thinking" category for thinking mode plans
                },
              ]);
            } else {
              const id = planMessageIdRef.current;

              setMessages((prev) =>
                prev.map((m) =>
                  m.id === id ? { ...m, content: planText } : m,
                ),
              );
            }
          };

          const appendThinkingToPlan = (step: string) => {
            const id = planMessageIdRef.current;

            if (!id) return;

            setMessages((prev) =>
              prev.map((m) =>
                m.id === id
                  ? {
                    ...m,

                    content: m.content.includes("Thinking:")
                      ? `${m.content}\n- ${step}`
                      : `${m.content}\n\nThinking:\n- ${step}`,
                  }
                  : m,
              ),
            );
          };

          const processFrame = (frame: string) => {
            const lines = frame.split(/\r?\n/);

            let eventName = "message";

            let dataRaw = "";

            for (const line of lines) {
              if (line.startsWith("event:")) eventName = line.slice(6).trim();
              else if (line.startsWith("data:"))
                dataRaw += line.slice(5).trim();
            }

            if (!dataRaw) return;

            try {
              const data = JSON.parse(dataRaw);

              if (eventName === "plan" && data.plan)
                updateOrCreatePlan(String(data.plan));
              else if (eventName === "thinking" && data.message)
                appendThinkingToPlan(String(data.message));
              else if (eventName === "status" && data.stage) {
                const stage = String(data.stage);
                const label =
                  String(data.message || "").trim() ||
                  STREAM_STATUS_LABELS[stage] ||
                  stage;
                setActiveReasoningStep(label);
                setReasoningSteps((prev) =>
                  prev.includes(label) ? prev : [...prev, label],
                );
              }
              else if (eventName === "final") {
                const finalChunk =
                  typeof data.delta === "string"
                    ? data.delta
                    : typeof data.token === "string"
                      ? data.token
                      : typeof data.text === "string"
                        ? data.text
                        : typeof data.content === "string"
                          ? data.content
                          : typeof data.message === "string"
                            ? data.message
                            : null;
                if (finalChunk !== null && finalChunk.length > 0) {
                  appendOrCreateAssistant(finalChunk);
                }
              } else if (eventName === "done") {
                const streamingId = streamingAssistantIdRef.current;
                const finalContent = currentStreamingTextRef.current;

                if (streamingId) {
                  const assistantMessage: Message = {
                    id: streamingId,
                    role: "assistant",
                    content: finalContent,
                    timestamp: new Date(),
                    category: data.domain?.toLowerCase() || "all",
                    research_sources: data.research_sources,
                    optimized_query: data.optimized_query,
                    clarifying_questions: data.clarifying_questions,
                  };

                  setMessages((prev) => {
                    const existingIndex = prev.findIndex((m) => m.id === streamingId);
                    if (existingIndex === -1) {
                      return [...prev, assistantMessage];
                    }

                    const next = [...prev];
                    next[existingIndex] = {
                      ...next[existingIndex],
                      ...assistantMessage,
                    };
                    return next;
                  });
                  void persistAssistantMessage(
                    assistantMessage,
                    activeChatIdRef.current,
                  );
                }

                setStreamingText("");
                streamingAssistantIdRef.current = null;
                planMessageIdRef.current = null;
                setActiveReasoningStep(null);
              }

              const streamDomain =
                toNonEmptyString(data.domain) ??
                (isObjectRecord(data.route)
                  ? toNonEmptyString(data.route.domain)
                  : null);
              if (streamDomain) setCurrentDomain(streamDomain);
            } catch {
              // ignore malformed JSON
            }
          };

          const nextFrameIndex = () => {
            const idxLF = buffer.indexOf("\n\n");

            const idxCRLF = buffer.indexOf("\r\n\r\n");

            if (idxLF === -1 && idxCRLF === -1) return -1;

            if (idxLF === -1) return idxCRLF;

            if (idxCRLF === -1) return idxLF;

            return Math.min(idxLF, idxCRLF);
          };

          while (true) {
            const { value, done } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });

            let boundary = nextFrameIndex();

            while (boundary !== -1) {
              const sep =
                buffer.slice(boundary, boundary + 4) === "\r\n\r\n"
                  ? "\r\n\r\n"
                  : "\n\n";

              const frame = buffer.slice(0, boundary);

              processFrame(frame);

              buffer = buffer.slice(boundary + sep.length);

              boundary = nextFrameIndex();
            }
          }

          const remainingFrame = buffer.trim();
          if (remainingFrame.length > 0) {
            processFrame(remainingFrame);
          }

          // Don't clear attachments - let user manually remove them

          console.log("? Streaming complete, attachments remain in context");
        } else {
          // --- Instant (JSON) path ---

          const lowerInput = trimmedInput.toLowerCase();
          const wantsClientInfo = lowerInput.includes("client");
          const wantsLegal = [
            "law",
            "regulation",
            "case law",
            "directive",
            "statute",
            "ruling",
            "ecli",
          ].some((token) => lowerInput.includes(token));
          const wantsRecency = [
            "latest",
            "recent",
            "current",
            "updated",
            "effective",
          ].some((token) => lowerInput.includes(token));

          const localSteps = [
            STREAM_STATUS_LABELS.evaluating_intent,
            "I will determine the relevant jurisdiction and scope.",
            ...(webSearchEnabled || deepResearchEnabled
              ? [STREAM_STATUS_LABELS.performing_research]
              : []),
            STREAM_STATUS_LABELS.analyzing_context,
            ...(wantsLegal
              ? ["I checked the internal index for applicable rules."]
              : []),
            ...(clientContextEnabled || wantsClientInfo
              ? ["I checked the client list context for relevant details."]
              : []),
            ...(wantsRecency
              ? ["I prioritized the most recent applicable rules and guidance."]
              : []),
            ...(wantsLegal
              ? ["I applied legal hierarchy to weigh sources."]
              : []),
            STREAM_STATUS_LABELS.generating_answer,
            "I will summarize conclusions and next steps.",
          ];
          let stepIndex = 0;
          setReasoningSteps(localSteps);
          setActiveReasoningStep(localSteps[stepIndex]);
          if (reasoningTimerRef.current) {
            clearInterval(reasoningTimerRef.current);
          }
          reasoningTimerRef.current = setInterval(() => {
            stepIndex = Math.min(stepIndex + 1, localSteps.length - 1);
            setActiveReasoningStep(localSteps[stepIndex]);
          }, 1200);

          const requestPayload = {
            message: trimmedInput,

            history: historyForBackend,

            attachments: attachmentsToSend.map((f) => f.content),

            web_search_enabled: webSearchEnabled,

            deep_research_enabled: deepResearchEnabled,
            client_context_enabled: clientContextEnabled,
          };

          console.log("?? Sending chat request:", {
            message: trimmedInput.substring(0, 50) + "...",

            historyCount: historyForBackend.length,

            attachmentsCount: attachmentsToSend.length,

            webSearchEnabled,

            deepResearchEnabled,

            attachmentsSample: attachmentsToSend.map((f) => ({
              name: f.name,
              contentPreview: f.content.substring(0, 100) + "...",
            })),
          });

          console.log("taiki endpoint" + CHAT_ENDPOINT);

          const response = await fetch(CHAT_ENDPOINT, {
            method: "POST",

            headers: {
              "Content-Type": "application/json",
            },

            body: JSON.stringify(requestPayload),
          });

          if (!response.ok) {
            const errorText = await response.text();

            throw new Error(errorText || "Failed to retrieve response");
          }

          const data: ChatResponse = await response.json();
          const parsedAssistant = extractAssistantPayload(data);

          if (!parsedAssistant.content) {
            throw new Error("Backend response did not include assistant content");
          }

          if (parsedAssistant.domain) setCurrentDomain(parsedAssistant.domain);

          const assistantMessage: Message = {
            id: generateMessageId(),

            role: "assistant",

            content: parsedAssistant.content,

            timestamp: new Date(),

            category: parsedAssistant.domain?.toLowerCase() || "all",

            research_sources: parsedAssistant.research_sources,

            optimized_query: parsedAssistant.optimized_query,

            clarifying_questions: parsedAssistant.clarifying_questions,
          };

          // Update messages with the assistant's response

          // The backend returns the full updated history, but we'll add our own message

          // to maintain UI consistency with timestamps and IDs

          setMessages((previous) => [...previous, assistantMessage]);
          void persistAssistantMessage(assistantMessage, activeChatIdRef.current);
          if (reasoningTimerRef.current) {
            clearInterval(reasoningTimerRef.current);
            reasoningTimerRef.current = null;
          }
          setActiveReasoningStep(null);

          // Don't clear attachments - let user manually remove them

          console.log("? Request complete, attachments remain in context");
        }
      } catch (error) {
        if (planPresentationMode) {
          console.error("Planning flow failed", error);

          setMessages((previous) => [
            ...previous,

            {
              id: generateMessageId(),

              role: "assistant",

              content: "?? I couldnt generate a plan. Please try again.",

              timestamp: new Date(),
            },
          ]);
        } else {
          console.error("Chat request failed", error);
          const errorMessage =
            error instanceof Error && error.message.trim().length > 0
              ? error.message
              : "Request failed";

          const fallbackMessage: Message = {
            id: generateMessageId(),

            role: "assistant",

            content: `I could not retrieve a backend response: ${errorMessage}`,

            timestamp: new Date(),
          };

          setMessages((previous) => [...previous, fallbackMessage]);
        }
      } finally {
        setIsLoading(false);

        setIsStreaming(false);
        setStreamingText("");
        setReasoningSteps([]);
        setActiveReasoningStep(null);
        if (reasoningTimerRef.current) {
          clearInterval(reasoningTimerRef.current);
          reasoningTimerRef.current = null;
        }
      }
    },

    [
      messages,

      thinkingMode,

      planPresentationMode,

      attachedFiles,

      currentDomain,

      webSearchEnabled,

      deepResearchEnabled,
      clientContextEnabled,

      persistUserMessage,
      persistAssistantMessage,
      chatIdFromQuery,
      replaceCompanyBrainUrl,

      setStreamingText,
    ],
  );

  const handleExecuteFixedPrompt = useCallback(
    async (prompt: FixedPrompt) => {
      await sendMessage(prompt.prompt);
    },

    [sendMessage],
  );

  const captureMorphFromLanding = useCallback(() => {
    if (typeof window === "undefined") return;
    const conversationStarted = visibleMessages.some(
      (message) => message.id !== INITIAL_ASSISTANT_MESSAGE_ID,
    );
    if (prefersReducedMotion || conversationStarted || morph.active) return;
    const isLandingState = !conversationStarted;
    if (!isLandingState || !composerRef.current) return;

    const rect = composerRef.current.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const from: MorphRect = {
      x: rect.x,
      y: rect.y,
      width: rect.width,
      height: rect.height,
    };

    try {
      window.sessionStorage.setItem(
        MORPH_KEY,
        JSON.stringify({
          ts: Date.now(),
          pathname: window.location.pathname,
          from,
        }),
      );
    } catch {
      // ignore storage write failures
    }

    setMorph({ active: true, started: false, from });
  }, [visibleMessages, morph.active, prefersReducedMotion]);

  const sendCurrentInput = useCallback(async () => {
    captureMorphFromLanding();
    await sendMessage(input);
  }, [captureMorphFromLanding, sendMessage, input]);

  const handleSend = async () => {
    await sendCurrentInput();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (isComposingRef.current) return;
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();

      void sendCurrentInput();
    }
  };

  const handleSuggestionClick = (suggestion: string) => {
    setInput(suggestion);
    requestAnimationFrame(() => {
      autoResizeTextarea();
      textareaRef.current?.focus();
      const cursorPos = suggestion.length;
      textareaRef.current?.setSelectionRange(cursorPos, cursorPos);
    });
  };

  const handleCopyConversation = () => {
    const conversationText = messages

      .map(
        (msg) => `${msg.role === "user" ? "You" : "Company Brain"}: ${msg.content}`,
      )

      .join("\n\n");

    navigator.clipboard.writeText(conversationText);

    setIsCopied(true);

    setTimeout(() => setIsCopied(false), 2000);
  };

  const handleWebSearchToggle = () => {
    if (webSearchTogglingRef.current) {
      console.log("?? Ignoring rapid double-click");
      return;
    }

    webSearchTogglingRef.current = true;
    const newValue = !webSearchEnabled;

    console.log("?? Web Search toggle clicked:", {
      from: webSearchEnabled,
      to: newValue,
    });

    setWebSearchEnabled(newValue);

    setTimeout(() => {
      webSearchTogglingRef.current = false;
    }, 300);
  };

  // Modal state

  const [showMemoDialog, setShowMemoDialog] = useState(false);

  const [memoTitle, setMemoTitle] = useState("");

  const [memoPrompt, setMemoPrompt] = useState("");

  const [clientName, setClientName] = useState("");

  const [consultantName, setConsultantName] = useState("");

  const [jurisdiction, setJurisdiction] = useState("");

  const [includeMemoChatContext, setIncludeMemoChatContext] = useState(true);

  const [includeMemoAttachments, setIncludeMemoAttachments] = useState(true);

  const handleOpenMemoDialog = () => {
    // Optionally prefill from conversation

    setMemoTitle("");

    setMemoPrompt("");

    setClientName("");

    setConsultantName("");

    setJurisdiction("");

    setIncludeMemoChatContext(true);

    setIncludeMemoAttachments(true);

    setShowMemoDialog(true);
  };

  const handleSubmitMemoDialog = async () => {
    try {
      setIsGeneratingMemo(true);

      setShowMemoDialog(false);

      const fullConversationHistory = messages

        .filter(
          (m) =>
            m.id !== INITIAL_ASSISTANT_MESSAGE_ID &&
            m.category !== "plan" &&
            m.category !== "thinking",
        )

        .map((m) => ({ role: m.role, content: m.content }));

      const conversationHistory = includeMemoChatContext
        ? fullConversationHistory
        : [];

      const attachmentContext = includeMemoAttachments
        ? attachedFiles
            .map(
              (file) =>
                `### Attachment: ${file.name}\n${(file.content || "").slice(0, 12000)}`,
            )
            .join("\n\n")
        : "";

      if (
        conversationHistory.length === 0 &&
        memoPrompt.trim().length === 0 &&
        attachmentContext.trim().length === 0
      ) {
        alert(
          "Provide at least one source for the memo: chat context, memo prompt, or attachments.",
        );

        return;
      }

      // Use user input, fallback to extractors if blank

      const client =
        clientName ||
        extractClientNameFromConversation(
          conversationHistory.length > 0
            ? conversationHistory
            : fullConversationHistory,
        );

      const subject =
        memoTitle ||
        extractSubjectFromConversation(
          conversationHistory.length > 0
            ? conversationHistory
            : fullConversationHistory,
        );

      const consultant = consultantName;

      const jurisdictions = jurisdiction
        ? [jurisdiction]
        : extractJurisdictionsFromConversation(
            conversationHistory.length > 0
              ? conversationHistory
              : fullConversationHistory,
          );

      // Show progress message

      console.log("Generating tax memo... This may take 30-60 seconds.");

      const resp: TaxMemoResponse = await generateTaxMemo({
        conversation_history: conversationHistory,

        memo_prompt: memoPrompt,

        client_name: client,

        subject_line: subject,

        preparer_name: consultant,

        focus_jurisdictions: jurisdictions,

        focus_tax_types: [],

        context_json: "",

        attachments_text: attachmentContext,

        include_chat_context: includeMemoChatContext,

        include_attachments: includeMemoAttachments,

        force_regulatory_index: true,
      });

      if (!resp.success) {
        throw new Error(resp.error || "Failed to generate memo");
      }

      alert(
        `? Tax memo successfully generated and downloaded!\n\nClient: ${client}\nSubject: ${subject}\nConsultant: ${consultant}\nJurisdiction: ${jurisdictions.join(
          ", ",
        )}\nChat context: ${includeMemoChatContext ? "Included" : "Excluded"}\nAttachments: ${includeMemoAttachments ? "Included" : "Excluded"}\nSearch index: your-search-index\n\nCheck your Downloads folder for the .docx file.`,
      );
    } catch (err) {
      console.error("Tax memo generation failed:", err);

      const errorMessage =
        err instanceof Error ? err.message : "Unknown error occurred";

      let userMessage = `? Could not generate tax memo.\n\n`;

      if (
        errorMessage.includes("timeout") ||
        errorMessage.includes("timed out")
      ) {
        userMessage +=
          "The request took too long. Try again with a shorter conversation, or wait a moment and retry.";
      } else if (errorMessage.includes("temporarily unavailable")) {
        userMessage +=
          "The AI service is busy. Please wait 30 seconds and try again.";
      } else {
        userMessage += `Error: ${errorMessage}`;
      }

      alert(userMessage);
    } finally {
      setIsGeneratingMemo(false);
    }
  };

  const handleClearConversation = () => {
    setMessages([]);

    setCurrentPlan(null);

    setSlides([]);

    setIsLoading(false);

    setIsStreaming(false);

    setStreamingText("");

    setInput("");
  };

  const handleExportToPDF = async () => {
    if (messages.length <= 1) {
      alert("No conversation to export. Please chat with Company Brain first.");

      return;
    }

    setIsExportingPdf(true);

    try {
      // Filter out system messages and format conversation

      const conversationHistory = messages

        .filter(
          (m) => m.role !== "system" && m.id !== INITIAL_ASSISTANT_MESSAGE_ID,
        )

        .map((m) => ({
          id: m.id,

          role: m.role,

          content: m.content,

          timestamp: m.timestamp?.toISOString() || new Date().toISOString(),
        }));

      const payload = {
        conversation: conversationHistory,
        domain: currentDomain,
        title: `Company Brain Conversation - ${currentDomain}`,
      };

      const endpointCandidates = Array.from(
        new Set([
          `${API_BASE}/export-conversation`,
          `${API_ROOT}/export-conversation`,
        ]),
      );

      let response: Response | null = null;
      let lastError = "";
      for (const endpoint of endpointCandidates) {
        try {
          const candidate = await fetch(endpoint, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
            },
            body: JSON.stringify(payload),
          });
          if (candidate.ok) {
            response = candidate;
            break;
          }
          const errText = await candidate.text().catch(() => "");
          lastError = `HTTP ${candidate.status} at ${endpoint}${errText ? ` - ${errText}` : ""}`;
        } catch (err) {
          lastError = `Network error at ${endpoint}: ${err instanceof Error ? err.message : "unknown error"}`;
        }
      }

      if (!response) {
        throw new Error(lastError || "Export failed on all configured endpoints.");
      }

      // Get the PDF blob

      const blob = await response.blob();

      // Create download link

      const url = window.URL.createObjectURL(blob);

      const a = document.createElement("a");

      a.href = url;

      a.download = `COMPANY_Brain_Conversation_${new Date().toISOString().split("T")[0]
        }.pdf`;

      document.body.appendChild(a);

      a.click();

      document.body.removeChild(a);

      window.URL.revokeObjectURL(url);

      console.log("? PDF exported successfully");
    } catch (error) {
      console.error("? Export to PDF failed:", error);

      alert(
        `Failed to export conversation. ${
          error instanceof Error ? error.message : "Please try again."
        }`,
      );
    } finally {
      setIsExportingPdf(false);
    }
  };

  const handleFinalizeSlides = async () => {
    if (!currentPlan) {
      alert("No plan found to finalize. Please confirm or create one first.");

      return;
    }

    if (!slides || slides.length === 0) {
      alert(
        "No slides found to finalize. Please confirm the slide outline first.",
      );

      return;
    }

    setIsLoading(true);

    try {
      const validSlides = slides.map((s: any, i: number) => ({
        index: s.index ?? i,

        type: s.type ?? "bullets",

        title: s.title ?? `Slide ${i + 1}`,

        description: s.description ?? "",

        data_hints: s.data_hints ?? {},
      }));

      const executionPayload = {
        success: true,

        plan: JSON.parse(JSON.stringify(currentPlan)),

        slide_outline: JSON.parse(JSON.stringify(validSlides)),

        agent_trace: [],

        memory_updates: {},
      };

      const historyForFinalize = messages

        .filter((msg) => msg.id !== INITIAL_ASSISTANT_MESSAGE_ID)

        .slice(-10)

        .map((msg) => ({
          role: msg.role,

          content: msg.content,
        }));

      const body = {
        execution: executionPayload,

        title: currentPlan.objective || "Company Brain Deck",

        subtitle: "Generated by Company Brain",

        domain: currentDomain || "Tax",

        message: "Finalize and generate slides",

        history: historyForFinalize,
      };

      const response = await fetch(FINALIZE_ENDPOINT, {
        method: "POST",

        headers: { "Content-Type": "application/json" },

        body: JSON.stringify(body),
      });

      if (!response.ok) {
        let errText = "";

        try {
          errText = await response.text();

          if (errText) {
            try {
              const parsed = JSON.parse(errText);

              errText = parsed.detail || JSON.stringify(parsed);
            } catch {
              // keep raw text
            }
          }
        } catch {
          // ignore
        }

        throw new Error(errText || `Finalize failed (${response.status})`);
      }

      const data = await response.json();

      console.log("Finalized slides payload:", data);

      const finalizedSlides = Array.isArray(data.slides) ? data.slides : [];

      setSlides(finalizedSlides as any);

      setCurrentPlan(currentPlan);

      setHtmlManifest(data.html_manifest ?? null);

      await downloadPresentation(
        data.html_manifest ?? null,
        finalizedSlides,
        currentPlan,
        currentDomain || "Tax",
      );

      alert("Slides finalized successfully. Download should begin shortly.");
    } catch (err) {
      console.error("Finalization failed:", err);

      setHtmlManifest(null);

      const message =
        err instanceof Error && err.message
          ? err.message
          : "Slide finalization failed. Check console for details.";

      alert(message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDownloadPowerPoint = async () => {
    if (!currentPlan) {
      alert("No plan available. Please finalize a plan first.");

      return;
    }

    try {
      await downloadPresentation(
        htmlManifest,
        slides,
        currentPlan,
        currentDomain || "Tax",
      );
    } catch (error) {
      console.error("Manual PPT download failed:", error);

      alert("Unable to download PowerPoint. Check console for details.");
    }
  };

  const handleUpdateSlide = (index: number, updates: any) => {
    const updatedSlides = slides.map((slide: any) =>
      slide.index === index ? { ...slide, ...updates } : slide,
    );

    setSlides(updatedSlides);
  };

  const promptFromParams = searchParams.get("prompt");

  const promptIdFromParams = searchParams.get("promptId");

  const contextFromParams = searchParams.get("context");

  const contextProcessedRef = useRef<string | null>(null);
  const pendingPromptRef = useRef<string | null>(null);

  useEffect(() => {
    if (!contextFromParams) {
      return;
    }

    if (contextProcessedRef.current === contextFromParams) {
      return;
    }

    contextProcessedRef.current = contextFromParams;
    if (promptFromParams) {
      pendingPromptRef.current = promptFromParams;
    }

    let contextText = contextFromParams;
    try {
      const parsed = JSON.parse(contextFromParams);
      contextText = JSON.stringify(parsed, null, 2);
    } catch {
      contextText = contextFromParams;
    }

    setAttachedFiles((prev) => {
      const exists = prev.some((file) => file.name === "BIS Context");
      if (exists) return prev;
      return [
        ...prev,
        { name: "BIS Context", content: contextText, size: contextText.length },
      ];
    });

    if (!promptFromParams && !promptIdFromParams) {
      replaceCompanyBrainUrl();
    }
  }, [contextFromParams, promptFromParams, promptIdFromParams, replaceCompanyBrainUrl]);

  useEffect(() => {
    if (!pendingPromptRef.current) return;
    const hasContext = attachedFiles.some((file) => file.name === "BIS Context");
    if (!hasContext) return;

    const prompt = pendingPromptRef.current;
    pendingPromptRef.current = null;
    void sendMessage(prompt);
    replaceCompanyBrainUrl();
  }, [attachedFiles, replaceCompanyBrainUrl, sendMessage]);

  useEffect(() => {
    if (!promptFromParams && !promptIdFromParams) {
      processedPromptRef.current = null;

      return;
    }

    if (contextFromParams && promptFromParams) {
      return;
    }

    const processedKey = promptIdFromParams ?? promptFromParams ?? "";

    if (processedKey && processedPromptRef.current === processedKey) {
      return;
    }

    processedPromptRef.current = processedKey;

    const run = async () => {
      if (promptIdFromParams) {
        const matchedPrompt = fixedPrompts.find(
          (prompt) => prompt.id === promptIdFromParams,
        );

        if (matchedPrompt) {
          await handleExecuteFixedPrompt(matchedPrompt);
        } else if (promptFromParams) {
          const fallbackPrompt = fixedPrompts.find(
            (prompt) => prompt.prompt === promptFromParams,
          );

          if (fallbackPrompt) {
            await handleExecuteFixedPrompt(fallbackPrompt);
          } else {
            await sendMessage(promptFromParams);
          }
        }
      } else if (promptFromParams) {
        const matchedPrompt = fixedPrompts.find(
          (prompt) => prompt.prompt === promptFromParams,
        );

        if (matchedPrompt) {
          await handleExecuteFixedPrompt(matchedPrompt);
        } else {
          await sendMessage(promptFromParams);
        }
      }

      replaceCompanyBrainUrl();

      processedPromptRef.current = null;
    };

    void run();
  }, [
    promptFromParams,
    promptIdFromParams,
    handleExecuteFixedPrompt,
    sendMessage,
    replaceCompanyBrainUrl,
    fixedPrompts,
  ]);

  useEffect(() => {
    const handleNewMessage = (event: any) => {
      const incoming = event?.detail;
      if (!incoming?.id) return;
      setMessages((prev) => {
        const existingIndex = prev.findIndex((message) => message.id === incoming.id);
        if (existingIndex === -1) {
          return [...prev, incoming];
        }
        const next = [...prev];
        next[existingIndex] = { ...next[existingIndex], ...incoming };
        return next;
      });
    };

    window.addEventListener("new-chat-message", handleNewMessage);

    return () =>
      window.removeEventListener("new-chat-message", handleNewMessage);
  }, []);

  const formatMessageTime = (value?: Date | null) =>
    value
      ? new Intl.DateTimeFormat("en-GB", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
        timeZone: "UTC",
      }).format(value)
      : "–";

  const renderCompanyBrainAvatar = (pulse = false) => (
    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-sky-100 bg-white shadow-sm">
      <img
        src="/company-brain-icon.png"
        alt=""
        className={`h-7 w-7 rounded-full object-cover ${pulse ? "animate-pulse" : ""}`}
        loading="lazy"
      />
    </div>
  );

  const renderAssistantHeader = (message: Message) => (
    <div className="mb-2 flex items-center gap-2 text-sm font-medium text-foreground">
      {message.id !== INITIAL_ASSISTANT_MESSAGE_ID ? (
        <img
          src="/company-brain-icon.png"
          alt=""
          className="h-5 w-5 rounded-full object-cover"
          loading="lazy"
        />
      ) : null}

      <span>Company Brain</span>
    </div>
  );

  const toggleMessageDetails = useCallback((messageId: string) => {
    setDetailsOpenByMessageId((prev) => ({
      ...prev,
      [messageId]: !prev[messageId],
    }));
  }, []);

  const handleCopyMessage = useCallback(async (message: Message) => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopiedMessageId(message.id);
      window.setTimeout(() => setCopiedMessageId((prev) => (prev === message.id ? null : prev)), 1400);
    } catch (error) {
      console.error("Failed to copy message", error);
    }
  }, []);

  const renderAssistantContentCards = (message: Message) => {
    return (
      <div
        className="chat-prose prose prose-sm md:prose-base max-w-none break-words text-foreground [overflow-wrap:anywhere] prose-headings:mb-3 prose-headings:mt-5 prose-p:my-2 prose-li:my-1 prose-ul:my-2 prose-ol:my-2"
      >
        <ReactMarkdown remarkPlugins={[remarkGfm]}>
          {message.content}
        </ReactMarkdown>
      </div>
    );
  };

  const renderAssistantActions = (message: Message) => {
    const isDetailsOpen = Boolean(detailsOpenByMessageId[message.id]);
    const hasDetails =
      Boolean(message.research_sources?.length) ||
      Boolean(message.optimized_query) ||
      Boolean(message.clarifying_questions?.length);

    return (
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => void handleCopyMessage(message)}
          className="inline-flex h-8 items-center gap-1 rounded-full border border-border bg-muted/40 px-3 text-xs hover:bg-muted"
        >
          {copiedMessageId === message.id ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          {copiedMessageId === message.id ? "Copied" : "Copy"}
        </button>
        {hasDetails ? (
          <button
            type="button"
            onClick={() => toggleMessageDetails(message.id)}
            className="inline-flex h-8 items-center gap-1 rounded-full border border-border bg-muted/40 px-3 text-xs hover:bg-muted"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {isDetailsOpen ? "Hide Details" : "Show Details"}
          </button>
        ) : null}
      </div>
    );
  };

  const renderAssistantExtras = (message: Message) => (
    <>
      {message.optimized_query &&
        message.optimized_query !== message.content && (
          <div className="mt-3 rounded-lg bg-purple-50 dark:bg-purple-950/20 p-3 border border-purple-200 dark:border-purple-800">
            <div className="mb-1 flex items-center gap-2">
              <Search className="h-4 w-4 text-purple-600 dark:text-purple-400" />

              <span className="text-sm font-medium text-purple-900 dark:text-purple-100">
                Optimized Research Query
              </span>
            </div>

            <p className="text-sm text-purple-800 dark:text-purple-200 italic">
              "{message.optimized_query}"
            </p>
          </div>
        )}

      {message.clarifying_questions &&
        message.clarifying_questions.length > 0 && (
          <div className="mt-3 rounded-lg bg-amber-50 dark:bg-amber-950/20 p-3 border border-amber-200 dark:border-amber-800">
            <div className="mb-2 flex items-center gap-2">
              <HelpCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" />

              <span className="text-sm font-medium text-amber-900 dark:text-amber-100">
                To provide better research, please answer:
              </span>
            </div>

            <ol className="list-decimal list-inside space-y-1 text-sm text-amber-800 dark:text-amber-200">
              {message.clarifying_questions.map((question, idx) => (
                <li key={idx}>{question}</li>
              ))}
            </ol>
          </div>
        )}

      {message.research_sources && message.research_sources.length > 0 && (
        <div className="mt-3 rounded-xl border border-sky-200 bg-sky-50/70 p-3">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="inline-flex items-center gap-2">
              <Globe className="h-4 w-4 text-sky-700" />
              <span className="text-sm font-medium text-sky-900">
                Research Sources ({message.research_sources.length})
              </span>
            </div>
            <span className="rounded-full border border-sky-200 bg-white px-2 py-0.5 text-[11px] text-sky-700">
              Click to open
            </span>
          </div>

          <div className="grid gap-2 md:grid-cols-2">
            {message.research_sources.slice(0, 8).map((source, idx) => {
              const sourceUrl = source.url || source.source || "";
              const sourceType = source.source_type || source.sourceType;
              const isKnowledgeHubSource =
                sourceType === "knowledge_hub" || source.index === "knowledge_hub";
              const sourceHost = isKnowledgeHubSource ? null : getSourceHost(sourceUrl);
              const trustLabel = isKnowledgeHubSource ? "Knowledge Hub" : getSourceTrustLabel(sourceHost);
              const sourceLabel = isKnowledgeHubSource
                ? source.source || source.title || "Knowledge Hub"
                : sourceHost || "Unknown source";
              const isClickable =
                Boolean(sourceUrl) &&
                (sourceUrl.startsWith("http") || sourceUrl.startsWith("/api"));

              return (
                <article
                  key={`${source.title || "source"}-${idx}`}
                  className="rounded-lg border border-sky-200/80 bg-white p-3"
                >
                  <div className="mb-2 flex items-start justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      {sourceHost ? (
                        <img
                          src={`https://www.google.com/s2/favicons?sz=32&domain=${sourceHost}`}
                          alt=""
                          className="h-4 w-4 shrink-0 rounded-sm"
                          loading="lazy"
                        />
                      ) : (
                        <Globe className="h-4 w-4 shrink-0 text-sky-600" />
                      )}
                      <p className="line-clamp-2 text-xs font-semibold text-sky-900">
                        {source.title || "Untitled Source"}
                      </p>
                    </div>
                    <span className="shrink-0 rounded-full border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[10px] text-sky-700">
                      {trustLabel}
                    </span>
                  </div>

                  <div className="mb-2 text-[11px] text-muted-foreground">
                    {sourceLabel}
                  </div>

                  {source.snippet ? (
                    <p className="line-clamp-3 text-xs italic text-slate-600">
                      "{source.snippet}"
                    </p>
                  ) : (
                    <p className="text-xs text-slate-500">No snippet preview available.</p>
                  )}

                  {isClickable ? (
                    <a
                      href={sourceUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-2 inline-flex items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2 py-1 text-[11px] font-medium text-sky-700 hover:bg-sky-100"
                      title={`Open: ${sourceUrl}`}
                    >
                      Open source
                    </a>
                  ) : null}
                </article>
              );
            })}
          </div>

          {message.research_sources.length > 8 ? (
            <p className="mt-2 text-xs text-muted-foreground">
              and {message.research_sources.length - 8} more sources
            </p>
          ) : null}
        </div>
      )}
    </>
  );

  const hasConversationMessages = useMemo(
    () =>
      visibleMessages.some(
        (message) => message.id !== INITIAL_ASSISTANT_MESSAGE_ID,
      ),
    [visibleMessages],
  );
  const isEmptyChat = !hasConversationMessages;
  const isLanding = isEmptyChat;
  useEffect(() => {
    if (showSuggestions) {
      setShowSuggestions(false);
    }
  }, [showSuggestions]);
  const chatRailClass = "mx-auto w-full max-w-[1080px] px-4 md:px-6";
  const landingRailClass = "mx-auto w-full max-w-[860px] px-4 md:px-6";
  const controlChipClass =
    "inline-flex h-9 min-w-0 items-center justify-center gap-2 rounded-full border border-border bg-muted/50 px-3 text-sm text-foreground transition hover:bg-muted";
  const controlChipActiveClass = "border-primary/30 bg-primary/10 text-primary";

  const shouldHideRealComposer = morph.active && !prefersReducedMotion;

  useLayoutEffect(() => {
    if (!morph.active || !morph.from || prefersReducedMotion || isLanding) return;
    if (!chatTargetRef.current) return;

    const toRect = chatTargetRef.current.getBoundingClientRect();
    if (!toRect.width || !toRect.height) return;

    const to: MorphRect = {
      x: toRect.x,
      y: toRect.y,
      width: toRect.width,
      height: toRect.height,
    };

    setMorph((prev) => {
      if (!prev.active || !prev.from) return prev;
      const sameTo =
        prev.to &&
        Math.abs(prev.to.x - to.x) < 0.5 &&
        Math.abs(prev.to.y - to.y) < 0.5 &&
        Math.abs(prev.to.width - to.width) < 0.5 &&
        Math.abs(prev.to.height - to.height) < 0.5;
      if (sameTo) return prev;
      return { ...prev, to };
    });
  }, [isLanding, morph.active, morph.from, prefersReducedMotion]);

  useEffect(() => {
    if (!morph.active || !morph.to || prefersReducedMotion) return;
    const frame = window.requestAnimationFrame(() => {
      setMorph((prev) => (prev.active ? { ...prev, started: true } : prev));
    });
    return () => window.cancelAnimationFrame(frame);
  }, [morph.active, morph.to, prefersReducedMotion]);

  useEffect(() => {
    if (!morph.active) return;
    const timeoutId = window.setTimeout(() => {
      setMorph((prev) => (prev.active ? { active: false, started: false } : prev));
    }, 2400);
    return () => window.clearTimeout(timeoutId);
  }, [morph.active]);

  const overlayStyle = useMemo(() => {
    if (!morph.active || !morph.from) return undefined;
    const from = morph.from;
    const to = morph.to;
    const dx = to ? to.x - from.x : 0;
    const dy = to ? to.y - from.y : 0;
    const sx = to && from.width ? to.width / from.width : 1;
    const sy = to && from.height ? to.height / from.height : 1;

    return {
      position: "fixed",
      left: from.x,
      top: from.y,
      width: from.width,
      pointerEvents: "none",
      zIndex: 50,
      transformOrigin: "top left",
      transform:
        morph.started && to
          ? `translate3d(${dx}px, ${dy}px, 0) scale(${sx}, ${sy})`
          : "translate3d(0, 0, 0) scale(1, 1)",
      transition: "transform 420ms cubic-bezier(.2,.8,.2,1), opacity 150ms ease",
    } as const;
  }, [morph.active, morph.from, morph.started, morph.to]);

  const renderAttachedFiles = () => {
    if (attachedFiles.length === 0) return null;

    return (
      <div className="rounded-xl border border-primary/15 bg-muted/20 p-3">
        <div className="mb-2 flex items-center gap-2 text-sm text-muted-foreground">
          <FileText className="h-4 w-4" />
          <span className="font-medium">
            Documents in Context ({attachedFiles.length})
          </span>
        </div>

        <div className="flex flex-wrap gap-2">
          {attachedFiles.map((file, index) => (
            <div
              key={index}
              className="flex items-center gap-2 rounded-lg border border-primary/20 bg-background px-3 py-2 text-sm"
            >
              <FileText className="h-4 w-4 text-primary" />
              <span className="max-w-[200px] truncate font-medium">
                {file.name}
              </span>
              <span className="text-xs text-muted-foreground">
                ({(file.size / 1024).toFixed(1)}KB)
              </span>
              <button
                onClick={() => removeAttachment(index)}
                className="ml-1 text-muted-foreground transition-colors hover:text-destructive"
                disabled={isLoading || isStreaming}
                title="Remove document from context"
              >
                <Trash2 className="h-3 w-3" />
              </button>
            </div>
          ))}
        </div>
      </div>
    );
  };

  const renderSuggestionsPanel = (floating = true) => (
    <AnimatePresence initial={false}>
      {showSuggestions ? (
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          className={`${floating ? "absolute bottom-full left-0 right-0 z-10 mb-2" : "relative z-10 mt-3"} mx-auto w-full max-w-[860px] rounded-2xl border border-border/80 bg-gradient-to-b from-background to-muted/20 p-4 shadow-sm`}
        >
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary/10 text-primary">
                <Sparkles className="h-3.5 w-3.5" />
              </span>
              <div>
                <p className="text-sm font-medium leading-none">Suggested prompts</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Pick one to prefill the composer, then tailor it.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setSuggestionSeed((prev) => prev + 1)}
              className="inline-flex h-8 items-center rounded-full border border-border/70 bg-background px-3 text-xs text-muted-foreground transition hover:bg-muted hover:text-foreground"
            >
              Refresh picks
            </button>
          </div>
          <Tabs value={activeCategory} onValueChange={setActiveCategory}>
            <TabsList className="grid h-auto w-full grid-cols-3 gap-2 rounded-xl bg-muted/30 p-1 md:grid-cols-6">
              <TabsTrigger value="all" className="h-8 rounded-full px-3 text-xs">All ({suggestions.all.length})</TabsTrigger>
              <TabsTrigger value="cit" className="h-8 rounded-full px-3 text-xs">CIT ({suggestions.cit.length})</TabsTrigger>
              <TabsTrigger value="vat" className="h-8 rounded-full px-3 text-xs">VAT ({suggestions.vat.length})</TabsTrigger>
              <TabsTrigger value="international" className="h-8 rounded-full px-3 text-xs">International ({suggestions.international.length})</TabsTrigger>
              <TabsTrigger value="transactions" className="h-8 rounded-full px-3 text-xs">M&amp;A ({suggestions.transactions.length})</TabsTrigger>
              <TabsTrigger value="controversy" className="h-8 rounded-full px-3 text-xs">Controversy ({suggestions.controversy.length})</TabsTrigger>
            </TabsList>
            {Object.entries(suggestions).map(([key, list]) => (
              <TabsContent key={key} value={key} className="mt-3">
                <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                  {(() => {
                    const offset = list.length > 0 ? suggestionSeed % list.length : 0;
                    return [...list.slice(offset), ...list.slice(0, offset)];
                  })().map((suggestion, index) => (
                    <motion.button
                      key={`${key}-${suggestion}`}
                      type="button"
                      initial={{ opacity: 0, y: 8, scale: 0.99 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      transition={{ duration: 0.2, delay: index * 0.03 }}
                      whileHover={{ y: -2, scale: 1.01 }}
                      whileTap={{ scale: 0.99 }}
                      onClick={() => handleSuggestionClick(suggestion)}
                      className="group rounded-xl border border-border/70 bg-background p-3 text-left transition hover:border-primary/40 hover:bg-primary/[0.04] hover:shadow-sm"
                    >
                      <p className="line-clamp-2 text-sm font-medium leading-snug">{suggestion}</p>
                      <p className="mt-2 inline-flex items-center gap-1 text-xs text-muted-foreground transition group-hover:text-primary">
                        <Send className="h-3 w-3" />
                        Insert into composer
                      </p>
                    </motion.button>
                  ))}
                </div>
              </TabsContent>
            ))}
          </Tabs>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );

  const renderComposerCard = ({
    attachMeasureRef = false,
    interactive = true,
    className = "",
  }: {
    attachMeasureRef?: boolean;
    interactive?: boolean;
    className?: string;
  }) => {
    const controlsDisabled = !interactive || isLoading || isStreaming;

    return (
      <div
        ref={attachMeasureRef ? composerRef : undefined}
        className={`w-full rounded-2xl border bg-background p-3 md:p-4 shadow-sm transition focus-within:ring-2 focus-within:ring-primary/20 ${className}`}
        onDragOver={interactive ? handleInputDragOver : undefined}
        onDragEnter={interactive ? handleInputDragOver : undefined}
        onDragLeave={interactive ? handleInputDragLeave : undefined}
        onDrop={interactive ? handleInputDrop : undefined}
      >
        <div className="flex items-end gap-2 md:gap-3">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleFileAttach}
            disabled={controlsDisabled || isProcessingFiles}
            className="h-10 shrink-0 rounded-full px-3 text-sm"
          >
            <span className="text-base leading-none">+</span>
            <span>Attach</span>
          </Button>
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={interactive ? handleKeyDown : undefined}
            onCompositionStart={() => {
              isComposingRef.current = true;
            }}
            onCompositionEnd={() => {
              isComposingRef.current = false;
            }}
            placeholder="Ask a tax question. Include jurisdiction, tax period, facts, assumptions, and source context where possible..."
            className="min-h-[72px] md:min-h-[84px] max-h-[200px] w-full resize-none overflow-y-auto rounded-xl border bg-background px-4 py-3 text-[15px] leading-relaxed outline-none"
            rows={2}
            disabled={!interactive}
          />
          <Button
            size="icon"
            onClick={handleSend}
            disabled={controlsDisabled || !input.trim()}
            className="h-10 w-10 shrink-0 rounded-full bg-sky-500 text-white hover:bg-sky-600 md:h-11 md:w-11"
          >
            <Send className="h-4 w-4" />
          </Button>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setClientContextEnabled((prev) => !prev)}
            className={`${controlChipClass} min-w-[140px] ${clientContextEnabled ? controlChipActiveClass : ""}`}
            disabled={controlsDisabled}
            title="Force local client KB context"
          >
            <Paperclip className="h-4 w-4" />
            <span className="truncate">Context ({attachedFiles.length})</span>
            <ChevronDown className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={handleWebSearchToggle}
            disabled={controlsDisabled || deepResearchEnabled}
            className={`${controlChipClass} min-w-[92px] ${webSearchEnabled ? controlChipActiveClass : ""}`}
          >
            <Globe className="h-4 w-4" />
            Web
          </button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                className={`${controlChipClass} min-w-[110px] md:ml-auto`}
                disabled={!interactive}
              >
                <Sparkles className="h-4 w-4" />
                Tools
                <ChevronDown className="h-4 w-4" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              align="end"
              side="bottom"
              className="w-[240px] rounded-xl border bg-background p-2 shadow-md"
            >
              <div className="px-2 pb-1 pt-1 text-xs font-medium text-muted-foreground">Tools</div>
              <div className="grid gap-1">
                <button
                  type="button"
                  onClick={() => setShowPromptsDialog(true)}
                  className="w-full justify-start gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted inline-flex items-center"
                >
                  <Sparkles className="h-4 w-4 text-muted-foreground" />
                  <span className="leading-none">Prompt Library</span>
                </button>
              </div>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>

        <p className="mt-2 text-center text-xs text-muted-foreground">
          Company Brain can make mistakes. Verify important details before relying on outputs.
        </p>

        {isDragOverInput ? (
          <p className="mt-2 text-xs text-sky-700">
            Drop files here to attach them to this conversation context.
          </p>
        ) : null}

        {isProcessingFiles ? (
          <div className="mt-2 w-full rounded-xl border border-sky-200 bg-sky-50/70 px-3 py-2">
            <p className="animate-pulse text-xs font-medium text-sky-800">
              Attaching and reading document content...
            </p>
            {pendingUploadNames.length > 0 ? (
              <div className="mt-2 flex flex-wrap gap-2">
                {pendingUploadNames.map((name) => (
                  <span
                    key={name}
                    className="animate-pulse rounded-full border border-sky-300 bg-white/70 px-2 py-0.5 text-[11px] text-sky-800"
                  >
                    {name}
                  </span>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    );
  };

  return (
    <div className="min-h-screen w-full bg-background bg-gradient-to-b from-background to-muted/30 text-[15px] leading-6 text-foreground">
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.doc,.docx,.txt,.ppt,.pptx,.xls,.xlsx,.csv,.json,.md,.rtf"
        multiple
        onChange={handleFileChange}
        className="hidden"
      />

      {chatHistoryError ? (
        <div className="mx-auto mb-3 w-full max-w-6xl rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          {chatHistoryError}
        </div>
      ) : null}

      <div className="flex min-h-[calc(100vh-5rem)] w-full gap-4">
        <div
          className={`flex min-w-0 flex-1 flex-col ${artifact.kind === "slides" ? "xl:basis-[60%]" : ""}`}
        >
            {isLanding ? (
              <div className="flex min-h-[calc(100vh-140px)] flex-col items-center justify-center py-8 md:py-10">
                <div className={`${landingRailClass} space-y-4`}>
                  <div className="text-center">
                    <img
                      src="/company-transparent.png"
                      alt="Company"
                      className="mx-auto h-10 w-auto"
                    />
                    <div className="mt-4">
                      <Typewriter
                        text="Company Brain"
                        speed={34}
                        className="inline-block text-3xl font-semibold tracking-tight"
                      />
                    </div>
                    <div className="mt-2">
                      <Typewriter
                        text="Start with a prompt and tune mode, context, and domain in one place."
                        speed={16}
                        startDelayMs={520}
                        className="inline-block max-w-2xl text-sm leading-relaxed text-muted-foreground md:text-base"
                      />
                    </div>
                  </div>

                  {renderAttachedFiles()}
                  <div ref={suggestionsLayerRef} className="relative">
                    {renderComposerCard({
                      attachMeasureRef: true,
                      interactive: !shouldHideRealComposer,
                      className: shouldHideRealComposer ? "pointer-events-none opacity-0" : "",
                    })}
                  </div>
                </div>
              </div>
            ) : (
              <>
            <div className="relative flex-1 overflow-hidden">
              <div
                className="h-full overflow-y-auto overflow-x-hidden"
                ref={messagesContainerRef}
              >
                <div className={`${chatRailClass} space-y-6 py-6 pb-8 md:pb-10 text-[15px] leading-relaxed md:text-[16px]`}>
                  {!hasRenderableMessages && hasUserMessages && (
                    <div className="flex w-full items-start gap-3">
                      <div className="w-full max-w-[980px] rounded-2xl border border-border/70 bg-background px-5 py-4 shadow-sm">
                        <div className="text-[15px] leading-relaxed text-slate-700">
                          {INITIAL_ASSISTANT_MESSAGE}
                        </div>
                      </div>
                    </div>
                  )}

                  <AnimatePresence initial={false}>
                  {visibleMessages.map((message) => {
                    if (!hasUserMessages && message.id === INITIAL_ASSISTANT_MESSAGE_ID) {
                      return null;
                    }

                    const timestamp =
                      message.id === INITIAL_ASSISTANT_MESSAGE_ID
                        ? ""
                        : formatMessageTime(message.timestamp);

                    if (message.role === "user") {
                      return (
                        <motion.div
                          key={message.id}
                          initial={{ opacity: 0, y: 8 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -8 }}
                          transition={{ duration: 0.2 }}
                          className="flex items-end gap-2 ml-auto max-w-[84%] justify-end"
                        >
                          <div className="text-[11px] text-muted-foreground">
                            {timestamp}
                          </div>

                          <div className="rounded-xl bg-blue-500 text-white px-4 py-2.5 max-w-[78%] border border-blue-500/30">
                            <span className="text-[15px] leading-relaxed">
                              {message.content}
                            </span>
                          </div>
                        </motion.div>
                      );
                    }

                    if (message.category === "thinking") {
                      return (
                        <motion.div
                          key={message.id}
                          initial={{ opacity: 0, y: 8 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -8 }}
                          transition={{ duration: 0.2 }}
                          className="flex w-full items-start gap-3"
                        >
                          {renderCompanyBrainAvatar(true)}

                          <div className="space-y-1">
                            <div className="w-full max-w-[980px] rounded-2xl border border-border/70 bg-background px-5 py-4 shadow-sm">
                              {renderAssistantHeader(message)}
                              <div className="rounded-lg border border-sky-100 bg-sky-50 p-3">
                                <div className="mb-2 flex items-center gap-2">
                                  <Loader2 className="h-3.5 w-3.5 animate-spin text-sky-600" />
                                  <span className="text-[12px] font-medium text-sky-900">
                                    Company Brain is structuring the answer<span className="typing-dot" />
                                  </span>
                                </div>
                                <div className="chat-prose prose prose-sm md:prose-base max-w-none break-words text-sky-800 [overflow-wrap:anywhere]">
                                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                    {message.content}
                                  </ReactMarkdown>
                                </div>
                              </div>
                            </div>

                            <div className="text-[11px] text-muted-foreground mt-1">
                              {timestamp}
                            </div>
                          </div>
                        </motion.div>
                      );
                    }

                    const isPlanMessage = message.category === "plan";

                    return (
                      <motion.div
                        key={message.id}
                        initial={{ opacity: 0, y: 8 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, y: -8 }}
                        transition={{ duration: 0.2 }}
                        className="flex w-full items-start gap-3"
                      >
                        {renderCompanyBrainAvatar()}

                        <div className="space-y-1">
                          <div className="w-full max-w-[980px] rounded-2xl border border-border/70 bg-background px-5 py-4 shadow-sm">
                            {renderAssistantHeader(message)}
                            {isPlanMessage ? (
                              <div className="max-h-[62vh] overflow-y-auto pr-2">
                                <PlanMessageView
                                  content={message.content}
                                  messages={messages}
                                  currentDomain={currentDomain}
                                  setHtmlManifest={setHtmlManifest}
                                  setArtifact={setArtifact}
                                  setMessages={setMessages}
                                  setCurrentPlan={setCurrentPlan}
                                  setSlides={setSlides}
                                />
                              </div>
                            ) : (
                              <>
                                {renderAssistantContentCards(message)}
                                {renderAssistantActions(message)}
                                {detailsOpenByMessageId[message.id] ? renderAssistantExtras(message) : null}
                              </>
                            )}
                          </div>

                          {timestamp ? (
                            <div className="text-[11px] text-muted-foreground mt-1">
                              {timestamp}
                            </div>
                          ) : null}
                        </div>
                      </motion.div>
                    );
                  })}
                  </AnimatePresence>

                  {(isStreaming || isLoading) && currentStreamingText.trim().length === 0 && (
                    <motion.div
                      key="assistant-loading"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.2 }}
                      className="flex w-full items-start gap-3"
                    >
                      {renderCompanyBrainAvatar(true)}

                      <div className="space-y-1">
                        <div className="w-full max-w-[980px] rounded-2xl border border-border/70 bg-background px-5 py-4 shadow-sm">
                          <div className="mb-2 flex items-center gap-2 text-sm font-medium text-foreground">
                            <img
                              src="/company-brain-icon.png"
                              alt=""
                              className="h-5 w-5 rounded-full object-cover"
                              loading="lazy"
                            />
                            <span>Company Brain</span>
                          </div>
                          <div className="flex items-center gap-2 rounded-lg border border-sky-100 bg-sky-50 px-3 py-2 text-sm text-slate-700">
                            <Loader2 className="h-4 w-4 animate-spin text-sky-600" />
                            <span>Preparing a concise tax answer<span className="typing-dot" /></span>
                          </div>
                        </div>
                      </div>
                    </motion.div>
                  )}

                  {currentStreamingText.trim().length > 0 && (
                    <motion.div
                      key="streaming-preview"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.2 }}
                      className="flex w-full items-start gap-3"
                    >
                      {renderCompanyBrainAvatar()}

                      <div className="space-y-1">
                        <div className="w-full max-w-[980px] rounded-2xl border border-border/70 bg-background px-5 py-4 shadow-sm">
                          <div className="mb-2 flex items-center gap-2 text-sm font-medium text-foreground">
                            <img
                              src="/company-brain-icon.png"
                              alt=""
                              className="h-5 w-5 rounded-full object-cover"
                              loading="lazy"
                            />
                            <span>Company Brain</span>
                            <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[11px] font-medium text-blue-700">
                              Live
                            </span>
                          </div>
                          <div className="pr-1">
                            <div className="chat-prose prose prose-sm md:prose-base max-w-none text-foreground prose-headings:mb-3 prose-headings:mt-5 prose-p:my-2 prose-li:my-1 prose-ul:my-2 prose-ol:my-2 [overflow-wrap:anywhere]">
                              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                {currentStreamingText}
                              </ReactMarkdown>
                              <span className="ml-0.5 inline-block h-[1em] w-[2px] animate-pulse rounded-sm bg-blue-400 align-[-0.12em]" />
                            </div>
                          </div>
                        </div>
                      </div>
                    </motion.div>
                  )}
                </div>
              </div>

              <ScrollToBottomButton
                visible={showScrollButton}
                onClick={scrollToBottom}
              />
            </div>

            <div className="sticky bottom-0 z-20 relative border-t border-border/40 bg-background/80 backdrop-blur supports-[backdrop-filter]:bg-background/70">
              <div className="pointer-events-none absolute inset-x-0 -top-6 h-6 bg-gradient-to-t from-background/80 to-transparent" />
              <div className={`${chatRailClass} space-y-2 py-4`}>
                {renderAttachedFiles()}
                <div ref={suggestionsLayerRef} className="relative">
                  <div ref={chatTargetRef}>
                    {renderComposerCard({
                      interactive: !shouldHideRealComposer,
                      className: shouldHideRealComposer ? "pointer-events-none opacity-0" : "",
                    })}
                  </div>
                </div>
              </div>
            </div>
          </>
        )}
        </div>

        {artifact.kind === "slides" && (
          <div className="hidden min-w-0 xl:block xl:basis-[40%]">
            <ArtifactPanel />
          </div>
        )}
      </div>

      <Dialog open={showPromptsDialog} onOpenChange={setShowPromptsDialog}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Prompt Library</DialogTitle>
            <DialogDescription>
              Choose a curated prompt and run it directly in Company Brain.
            </DialogDescription>
          </DialogHeader>
          <div className="grid max-h-[60vh] grid-cols-1 gap-3 overflow-y-auto pr-1 md:grid-cols-2">
            {fixedPrompts.map((prompt) => (
              <button
                key={prompt.id}
                type="button"
                onClick={() => {
                  setShowPromptsDialog(false);
                  void handleExecuteFixedPrompt(prompt);
                }}
                className="rounded-xl border bg-background p-3 text-left transition hover:bg-muted/20"
              >
                <p className="text-sm font-medium">{prompt.title}</p>
                <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                  {prompt.description}
                </p>
              </button>
            ))}
          </div>
        </DialogContent>
      </Dialog>

      {morph.active && morph.from && !prefersReducedMotion && overlayStyle ? (
        <div
          style={overlayStyle}
          onTransitionEnd={(event) => {
            if (event.propertyName !== "transform") return;
            setMorph({ active: false, started: false });
          }}
        >
          {renderComposerCard({ interactive: false })}
        </div>
      ) : null}

      <Dialog open={showMemoDialog} onOpenChange={setShowMemoDialog}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Generate Tax Memo</DialogTitle>
            <DialogDescription>
              Add optional details before generating the memo from this conversation.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-3">
            <textarea
              value={memoPrompt}
              onChange={(e) => setMemoPrompt(e.target.value)}
              placeholder="Memo prompt / drafting instructions (optional)"
              className="min-h-[96px] w-full rounded-md border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary/20"
            />
            <Input
              value={memoTitle}
              onChange={(e) => setMemoTitle(e.target.value)}
              placeholder="Subject / Title (optional)"
            />
            <Input
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              placeholder="Client name (optional)"
            />
            <Input
              value={consultantName}
              onChange={(e) => setConsultantName(e.target.value)}
              placeholder="Consultant name (optional)"
            />
            <Input
              value={jurisdiction}
              onChange={(e) => setJurisdiction(e.target.value)}
              placeholder="Jurisdiction (optional)"
            />
            <label className="flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={includeMemoChatContext}
                onChange={(e) => setIncludeMemoChatContext(e.target.checked)}
              />
              Include chat context
            </label>
            <label className="flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={includeMemoAttachments}
                onChange={(e) => setIncludeMemoAttachments(e.target.checked)}
              />
              Include attachments
            </label>
            <p className="text-xs text-muted-foreground">
              Regulatory index is enforced for memo enrichment (`your-search-index`).
            </p>
          </div>

          <div className="flex justify-end gap-2">
            <DialogClose asChild>
              <Button variant="outline" type="button">
                Cancel
              </Button>
            </DialogClose>
            <Button
              type="button"
              onClick={() => void handleSubmitMemoDialog()}
              disabled={isGeneratingMemo}
            >
              {isGeneratingMemo ? "Generating..." : "Generate"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      <style jsx global>{`
        .chat-prose {
          line-height: 1.75;
        }
        .chat-prose p {
          margin-top: 0.7rem;
          margin-bottom: 0.7rem;
        }
        .chat-prose h1,
        .chat-prose h2,
        .chat-prose h3 {
          margin-top: 1.1rem;
          margin-bottom: 0.5rem;
          line-height: 1.3;
        }
        .chat-prose ul,
        .chat-prose ol {
          margin-top: 0.55rem;
          margin-bottom: 0.75rem;
          padding-left: 1.2rem;
        }
        .chat-prose li {
          margin-top: 0.3rem;
          margin-bottom: 0.3rem;
        }
        .chat-prose strong {
          font-weight: 600;
        }
        .chat-prose code {
          border-radius: 0.35rem;
          background: hsl(var(--muted));
          padding: 0.1rem 0.35rem;
          font-size: 0.9em;
        }
        .chat-prose table {
          display: block;
          width: 100%;
          overflow-x: auto;
          border-collapse: separate;
          border-spacing: 0;
          border: 1px solid #d9e2ec;
          border-radius: 0.65rem;
          margin: 1rem 0;
          background: #ffffff;
        }
        .chat-prose thead {
          background: #1b2a4a;
          color: #ffffff;
        }
        .chat-prose th {
          padding: 0.7rem 0.8rem;
          font-size: 0.78rem;
          font-weight: 650;
          text-align: left;
          white-space: nowrap;
        }
        .chat-prose td {
          border-top: 1px solid #e6edf4;
          padding: 0.7rem 0.8rem;
          vertical-align: top;
        }
        .chat-prose tbody tr:nth-child(even) {
          background: #f7fafc;
        }
        .typing-dot::after {
          content: "";
          animation: typingBlink 1.4s infinite both;
        }

        @keyframes typingBlink {
          0% {
            content: ".";
          }
          33% {
            content: "..";
          }
          66% {
            content: "...";
          }
          100% {
            content: "";
          }
        }
      `}</style>
    </div>
  );
}









