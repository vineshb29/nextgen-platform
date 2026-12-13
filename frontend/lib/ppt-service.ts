/**
 * PowerPoint Generation Service
 * Handles API calls for generating PowerPoint presentations
 */

import { API_ENDPOINTS } from './api-config'

// Use centralized API configuration
const PPT_API_BASE = API_ENDPOINTS.PPT_BASE
export const PLAN_ENDPOINT = API_ENDPOINTS.PPT_PLAN

// ---------- EXISTING TYPES (unchanged) ----------
export interface PPTGenerateRequest {
  message: string
  title?: string
  subtitle?: string
  history?: Array<{ role: string; content: string }>
  domain?: string
  html?: string
  attachments?: string[]
  desired_slide_count?: number
}

export interface SlideContent {
  type: "bullet_points" | "section_header" | "two_column" | "table" | "title_and_content" | "chart" | "image"
  title: string
  subtitle?: string
  content?: string[]
  bullets?: Array<string | { text: string; level: number; sub_bullets?: string[] }>
  left_column?: string[]
  right_column?: string[]
  headers?: string[]
  rows?: string[][]
  chart_type?: "column" | "bar" | "line" | "pie" | "area"
  categories?: string[]
  series?: Array<{ name: string; values: number[] }>
  image_description?: string
  caption?: string
}

export interface PPTStructuredRequest {
  title: string
  subtitle?: string
  slides: SlideContent[]
}

export interface PPTResponse {
  success: boolean
  message: string
  filename: string
  slide_count: number
  structured_content?: {
    title: string
    subtitle: string
    slides: SlideContent[]
  }
  html_content?: string
}

// ---------- NEW: Agentic Planning Types ----------
export type AgentTraceEvent = {
  ts: string
  phase: string
  message: string
  payload?: Record<string, any>
}

export type PlanTool = {
  name: string
  purpose: string
  inputs?: Record<string, any>
  outputs?: Record<string, any>
}

export type PlanArtifact = {
  name: string
  kind: string
  description?: string
  path_hint?: string
}

export type PlanRisk = {
  name: string
  description: string
  mitigation: string
  trigger_signals?: string[]
}

export type PlanMilestone = {
  id: string
  name: string
  success_criteria: string[]
  eta_hint?: string
  artifacts_expected: string[]
}

export type PlanTask = {
  id: string
  name: string
  owner: string
  description: string
  inputs: Record<string, any>
  outputs: Record<string, any>
  tools: PlanTool[]
  produces_artifacts: string[]
  depends_on: string[]
  acceptance_tests: string[]
}

export type EvaluationRubric = {
  dimensions: string[]
  checks: string[]
}

export type PlanMemoryHints = {
  preferences: Record<string, any>
  project_context: Record<string, any>
  recall_keys: string[]
}

export type SkyworkStylePlan = {
  run_id: string
  created_at: string
  project_id?: string

  objective: string
  scope: Record<string, any>
  assumptions: string[]
  constraints: string[]

  phases: string[]
  milestones: PlanMilestone[]
  tasks: PlanTask[]

  artifacts: PlanArtifact[]
  tools_catalog: PlanTool[]
  risks: PlanRisk[]
  evaluation: EvaluationRubric
  clarifying_questions: string[]
  memory_hints: PlanMemoryHints

  next_actions: string[]
}

export type PlanningResponse = {
  success: boolean
  plan: SkyworkStylePlan
  agent_trace: AgentTraceEvent[]
}

// ---------- NEW: Planning-first API ----------
export async function planPowerPoint(
  request: PPTGenerateRequest
): Promise<PlanningResponse> {
  const res = await fetch(PLAN_ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  })
  if (!res.ok) {
    const txt = await res.text().catch(() => "")
    throw new Error(txt || `Planning failed with ${res.status}`)
  }
  return res.json()
}

function normalizeSlideOutline(slides: any[]): any[] {
  return slides.map((slide, index) => ({
    index: typeof slide?.index === "number" ? slide.index : index,
    type: slide?.type || "text",
    title: slide?.title || `Slide ${index + 1}`,
    description: slide?.description || slide?.subtitle || "",
    content: slide?.content || {},
    data_hints: slide?.data_hints || {},
  }))
}

async function executePowerPointPlan(plan: SkyworkStylePlan, request: PPTGenerateRequest): Promise<any[]> {
  const res = await fetch(API_ENDPOINTS.PPT_EXECUTE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      plan,
      context: {
        message: request.message,
        title: request.title,
        subtitle: request.subtitle,
        domain: request.domain || "Tax",
        history: request.history || [],
        attachments: request.attachments || [],
        source: "slide-generator-page",
      },
    }),
  })

  const text = await res.text().catch(() => "")
  if (!res.ok) {
    throw new Error(text || `Slide planning failed with ${res.status}`)
  }

  const data = text ? JSON.parse(text) : {}
  const outline = Array.isArray(data.deck_overview) && data.deck_overview.length > 0
    ? data.deck_overview
    : Array.isArray(data.slide_outline)
      ? data.slide_outline
      : []

  if (!outline.length) {
    throw new Error("Slide planning returned no slides.")
  }

  return normalizeSlideOutline(outline)
}

async function downloadAgenticPowerPoint(
  request: PPTGenerateRequest,
  plan: SkyworkStylePlan,
  slideOutline: any[]
): Promise<Blob> {
  const res = await fetch(API_ENDPOINTS.PPT_AGENTIC_GENERATE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      plan,
      slide_outline: slideOutline,
      title: request.title || plan.objective || "Company Presentation",
      subtitle: request.subtitle || "Generated by Company Brain",
      context: request,
      download: true,
      use_html_templates: false,
      use_deckspec_only: true,
      client_name: request.title || "Company Client",
    }),
  })

  if (!res.ok) {
    const text = await res.text().catch(() => "")
    throw new Error(text || `PowerPoint generation failed with ${res.status}`)
  }

  const contentType = res.headers.get("content-type") || ""
  if (contentType.includes("application/json") || contentType.startsWith("text/")) {
    const text = await res.text()
    throw new Error(text || "PowerPoint generation returned an unexpected response.")
  }

  return res.blob()
}

// ---------- EXISTING CALLS (kept for compatibility) ----------
/**
 * Generate PowerPoint presentation from user message
 */
export async function generatePowerPoint(
  request: PPTGenerateRequest
): Promise<PPTResponse> {
  try {
    const response = await fetch(`${PPT_API_BASE}/generate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
    })

    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText || "Failed to generate PowerPoint")
    }

    const data = await response.json()
    return data as PPTResponse
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(error.message || "Failed to generate PowerPoint")
    }
    throw new Error("Failed to generate PowerPoint")
  }
}

/**
 * Generate PowerPoint from pre-structured content
 */
export async function generatePowerPointStructured(
  request: PPTStructuredRequest
): Promise<PPTResponse> {
  try {
    const response = await fetch(`${PPT_API_BASE}/generate-structured`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
    })

    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText || "Failed to generate PowerPoint")
    }

    const data = await response.json()
    return data as PPTResponse
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(error.message || "Failed to generate PowerPoint")
    }
    throw new Error("Failed to generate PowerPoint")
  }
}

/**
 * Download PowerPoint presentation from user message
 * If request includes html, it will be used directly; otherwise generates from message.
 */
export async function downloadPowerPoint(
  request: PPTGenerateRequest
): Promise<Blob> {
  try {
    // Build payload - use html if provided, otherwise include message for generation
    const payload: any = {
      title: request.title || "Company Presentation",
      subtitle: request.subtitle || "Generated by Company Brain",
      domain: request.domain || "Tax",
    }

    if (typeof request.desired_slide_count === "number") {
      payload.desired_slide_count = request.desired_slide_count
    }
    
    // If HTML is provided, use download endpoint; otherwise use generate endpoint
    if (request.html) {
      payload.html = request.html
    } else {
      payload.message = request.message
      payload.history = request.history || []
    }

    const response = await fetch(`${PPT_API_BASE}/download`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    })

    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText || "Failed to download PowerPoint")
    }

    // If server returned JSON, it's likely an error body instead of a PPTX
    const contentType = response.headers.get("content-type") || ""
    if (contentType.includes("application/json") || contentType.startsWith("text/")) {
      const text = await response.text()
      throw new Error(text || "Failed to download PowerPoint (unexpected response)")
    }

    const blob = await response.blob()
    return blob
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(error.message || "Failed to download PowerPoint")
    }
    throw new Error("Failed to download PowerPoint")
  }
}

/**
 * Download PowerPoint from pre-structured content
 */
export async function downloadPowerPointStructured(
  request: PPTStructuredRequest
): Promise<Blob> {
  try {
    const response = await fetch(`${PPT_API_BASE}/download-structured`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
    })

    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(errorText || "Failed to download PowerPoint")
    }

    const blob = await response.blob()
    return blob
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(error.message || "Failed to download PowerPoint")
    }
    throw new Error("Failed to download PowerPoint")
  }
}

/**
 * Helper function to trigger file download in browser
 */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(url)
}

/**
 * Generate and download PowerPoint in one step
 */
export async function generateAndDownloadPowerPoint(
  request: PPTGenerateRequest,
  filenamePrefix?: string
): Promise<void> {
  const planning = await planPowerPoint(request)
  const plan = planning.plan
  const slideOutline = await executePowerPointPlan(plan, request)
  const blob = await downloadAgenticPowerPoint(request, plan, slideOutline)
  const filename = filenamePrefix
    ? `${filenamePrefix}_${new Date().toISOString().split('T')[0]}.pptx`
    : `COMPANY_Presentation_${new Date().toISOString().split('T')[0]}.pptx`
  downloadBlob(blob, filename)
}
