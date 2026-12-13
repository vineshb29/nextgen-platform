"use client"
export const dynamic = "force-static"

import Link from "next/link"
import { useEffect, useMemo, useRef, useState } from "react"
import {
  ArrowLeft,
  CheckCircle2,
  Circle,
  CircleDashed,
  FileText,
  Loader2,
  Monitor,
  RefreshCcw,
  Search,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

import { API_ROOT } from "@/lib/api-config"

const DEFAULT_API_BASE = API_ROOT
const buildEndpoint = (base: string, path: string) =>
  `${base}${path.startsWith("/") ? "" : "/"}${path}`

type ReviewStep = {
  id: string
  label: string
  status: "pending" | "running" | "completed"
  progress: number
  detail?: string
}

type DocumentSummary = {
  doc_id: string
  file_name: string
  summary: {
    block_count: number
    structure_count: number
    structure_type: string
  }
  structure: Array<{
    id: string
    title: string
    type: string
    location?: Record<string, number | string>
  }>
}

type Finding = {
  id: string
  severity: "low" | "medium" | "high"
  category: string
  title: string
  description: string
  location?: Record<string, number | string>
  evidence_snippets?: string[]
  recommended_fix?: string
  confidence?: number
  needs_human_judgment?: boolean
}

type Claim = {
  id: string
  type: string
  text: string
  location?: Record<string, number | string>
  status: "pending" | "verified" | "verified_secondary" | "not_found" | "skipped" | "weak_sources" | "error"
  sources: Array<{ title?: string; url?: string; snippet?: string }>
}

const DEFAULT_STEPS: ReviewStep[] = [
  { id: "parse", label: "Ingestion + tax normalization", status: "pending", progress: 0 },
  { id: "partner_scan", label: "Senior tax quick scan", status: "pending", progress: 0 },
  { id: "technical", label: "Tax reasoning pack", status: "pending", progress: 0 },
  { id: "evidence", label: "Claim/source support pack", status: "pending", progress: 0 },
  { id: "verify", label: "Authority hierarchy check", status: "pending", progress: 0 },
  { id: "risk", label: "Limitations and review triggers", status: "pending", progress: 0 },
  { id: "readiness", label: "Client-work readiness", status: "pending", progress: 0 },
  { id: "quality", label: "Output quality and usability", status: "pending", progress: 0 },
  { id: "pack", label: "Review Pack", status: "pending", progress: 0 },
]

const SEVERITY_LABELS: Record<string, string> = {
  high: "High",
  medium: "Medium",
  low: "Low",
}

export default function ReviewerAgentPage() {
  const [file, setFile] = useState<File | null>(null)
  const [docId, setDocId] = useState<string | null>(null)
  const [reviewId, setReviewId] = useState<string | null>(null)
  const [steps, setSteps] = useState<ReviewStep[]>(DEFAULT_STEPS)
  const [findings, setFindings] = useState<Finding[]>([])
  const [claims, setClaims] = useState<Claim[]>([])
  const [documentSummary, setDocumentSummary] = useState<DocumentSummary | null>(null)
  const [domains, setDomains] = useState<string[]>([])
  const [jurisdictions, setJurisdictions] = useState<string[]>([])
  const [statusMessage, setStatusMessage] = useState<string>("")
  const [isUploading, setIsUploading] = useState(false)
  const [isStarting, setIsStarting] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [startError, setStartError] = useState<string | null>(null)
  const [enableWebVerification, setEnableWebVerification] = useState(false)
  const [severityFilter, setSeverityFilter] = useState<string>("all")
  const [searchQuery, setSearchQuery] = useState("")
  const [clientName, setClientName] = useState("")
  const [preparedBy, setPreparedBy] = useState("Reviewer Agent")
  const [subjectLine, setSubjectLine] = useState("")
  const [isDownloadingReviewed, setIsDownloadingReviewed] = useState(false)
  const [isDownloadingFindings, setIsDownloadingFindings] = useState(false)
  const [apiBase, setApiBase] = useState(DEFAULT_API_BASE)
  const eventSourceRef = useRef<EventSource | null>(null)
  const reconnectTimeoutRef = useRef<number | null>(null)
  const pollingRef = useRef<number | null>(null)
  const retryRef = useRef(0)

  const resetState = () => {
    eventSourceRef.current?.close()
    setDocId(null)
    setReviewId(null)
    setSteps(DEFAULT_STEPS)
    setFindings([])
    setClaims([])
    setDocumentSummary(null)
    setDomains([])
    setJurisdictions([])
    setStatusMessage("")
    setUploadError(null)
    setStartError(null)
  }

  useEffect(() => {
    let isMounted = true
    const candidates = Array.from(
      new Set([
        DEFAULT_API_BASE,
        DEFAULT_API_BASE.replace(/\/api$/, ""),
        DEFAULT_API_BASE.endsWith("/api") ? DEFAULT_API_BASE : `${DEFAULT_API_BASE}/api`,
      ]),
    ).filter(Boolean)

    const probe = async (base: string) => {
      const controller = new AbortController()
      const timeoutId = window.setTimeout(() => controller.abort(), 3500)
      try {
        const response = await fetch(buildEndpoint(base, "/health"), {
          method: "GET",
          signal: controller.signal,
        })
        window.clearTimeout(timeoutId)
        return response.ok
      } catch {
        window.clearTimeout(timeoutId)
        return false
      }
    }

    const resolveBase = async () => {
      for (const base of candidates) {
        const ok = await probe(base)
        if (ok) {
          if (isMounted) {
            setApiBase(base)
          }
          return
        }
      }
    }

    resolveBase()
    return () => {
      isMounted = false
    }
  }, [])

  const handleUpload = async () => {
    if (!file) return
    setIsUploading(true)
    setUploadError(null)
    try {
      const controller = new AbortController()
      const timeoutId = window.setTimeout(() => controller.abort(), 120000)
      const formData = new FormData()
      formData.append("file", file)
      const response = await fetch(buildEndpoint(apiBase, "/reviewer/upload"), {
        method: "POST",
        body: formData,
        signal: controller.signal,
      })
      window.clearTimeout(timeoutId)
      if (!response.ok) {
        const detail = await response.text().catch(() => "")
        throw new Error(detail || "Upload failed.")
      }
      const payload = await response.json()
      setDocId(payload.doc_id)
      setStatusMessage("Upload complete. Ready to start review.")
    } catch (error) {
      const message =
        error instanceof DOMException && error.name === "AbortError"
          ? "Upload timed out. Check backend availability and file size."
          : error instanceof Error
            ? error.message
            : "Upload failed."
      setUploadError(message)
      setStatusMessage("Upload failed. Check the error below.")
      console.error(error)
    } finally {
      setIsUploading(false)
    }
  }

  const handleStartReview = async () => {
    if (!docId) return
    setIsStarting(true)
    setStartError(null)
    try {
      const controller = new AbortController()
      const timeoutId = window.setTimeout(() => controller.abort(), 20000)
      const response = await fetch(buildEndpoint(apiBase, "/reviewer/reviews"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          doc_id: docId,
          enable_web_verification: enableWebVerification,
        }),
        signal: controller.signal,
      })
      window.clearTimeout(timeoutId)
      if (!response.ok) {
        const detail = await response.text().catch(() => "")
        throw new Error(detail || "Review start failed.")
      }
      const payload = await response.json()
      setReviewId(payload.review_id)
      setStatusMessage("Review started. Streaming updates...")
    } catch (error) {
      const message =
        error instanceof DOMException && error.name === "AbortError"
          ? "Review start timed out. Backend may be unavailable."
          : error instanceof Error
            ? error.message
            : "Review start failed."
      setStartError(message)
      setStatusMessage("Review start failed. Check the error below.")
      console.error(error)
    } finally {
      setIsStarting(false)
    }
  }

  useEffect(() => {
    if (!reviewId) return
    const stopPolling = () => {
      if (pollingRef.current) {
        window.clearInterval(pollingRef.current)
        pollingRef.current = null
      }
    }

    const startPolling = () => {
      if (pollingRef.current) return
      pollingRef.current = window.setInterval(async () => {
        try {
          const response = await fetch(buildEndpoint(apiBase, `/reviewer/reviews/${reviewId}`))
          if (!response.ok) return
          const data = await response.json()
          if (Array.isArray(data?.steps)) setSteps(data.steps)
          if (Array.isArray(data?.findings)) setFindings(data.findings)
          if (Array.isArray(data?.claims)) setClaims(data.claims)
        } catch {
          // ignore polling errors; SSE will retry separately
        }
      }, 4000)
    }

    const scheduleReconnect = () => {
      retryRef.current += 1
      const attempt = retryRef.current
      if (attempt > 5) {
        setStatusMessage("Review stream disconnected. Refresh or restart if needed.")
        return
      }
      const delay = Math.min(1000 * 2 ** attempt, 15000)
      setStatusMessage("Review stream disconnected. Reconnecting...")
      reconnectTimeoutRef.current = window.setTimeout(connectStream, delay)
    }

    const connectStream = () => {
      eventSourceRef.current?.close()
      const eventSource = new EventSource(buildEndpoint(apiBase, `/reviewer/reviews/${reviewId}/events`))
      eventSourceRef.current = eventSource

      eventSource.onopen = () => {
        retryRef.current = 0
        stopPolling()
      }

      const parseEvent = (event: MessageEvent, handler: (data: any) => void) => {
        try {
          handler(JSON.parse(event.data))
        } catch (error) {
          console.error("Reviewer event parse failed", error)
        }
      }

      eventSource.addEventListener("status", (event) =>
        parseEvent(event, (data) => {
          if (data?.message) setStatusMessage(data.message)
        }),
      )
      eventSource.addEventListener("step", (event) =>
        parseEvent(event, (data) => {
          setSteps((prev) =>
            prev.map((step) => (step.id === data.id ? { ...step, ...data } : step)),
          )
        }),
      )
      eventSource.addEventListener("document", (event) =>
        parseEvent(event, (data) => {
          setDocumentSummary(data)
        }),
      )
      eventSource.addEventListener("routing", (event) =>
        parseEvent(event, (data) => {
          if (Array.isArray(data?.domains)) setDomains(data.domains)
          if (Array.isArray(data?.jurisdictions)) setJurisdictions(data.jurisdictions)
        }),
      )
      eventSource.addEventListener("finding", (event) =>
        parseEvent(event, (data) => {
          setFindings((prev) => {
            const existing = prev.find((item) => item.id === data.id)
            if (!existing) return [...prev, data]
            return prev.map((item) => (item.id === data.id ? { ...item, ...data } : item))
          })
        }),
      )
      eventSource.addEventListener("claim", (event) =>
        parseEvent(event, (data) => {
          setClaims((prev) => {
            const existing = prev.find((item) => item.id === data.id)
            if (!existing) return [...prev, data]
            return prev.map((item) => (item.id === data.id ? { ...item, ...data } : item))
          })
        }),
      )
      eventSource.addEventListener("done", () => {
        setStatusMessage("Review completed. Export the review pack when ready.")
        stopPolling()
        eventSource.close()
      })
      eventSource.onerror = () => {
        eventSource.close()
        startPolling()
        scheduleReconnect()
      }
    }

    retryRef.current = 0
    connectStream()

    return () => {
      eventSourceRef.current?.close()
      stopPolling()
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current)
        reconnectTimeoutRef.current = null
      }
    }
  }, [reviewId, apiBase])

  const filteredFindings = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    return findings.filter((finding) => {
      const matchesSeverity = severityFilter === "all" || finding.severity === severityFilter
      const matchesQuery =
        !query ||
        finding.title.toLowerCase().includes(query) ||
        finding.description.toLowerCase().includes(query)
      return matchesSeverity && matchesQuery
    })
  }, [findings, severityFilter, searchQuery])

  const findingSummary = useMemo(() => {
    return findings.reduce(
      (acc, finding) => {
        acc.total += 1
        acc[finding.severity] += 1
        return acc
      },
      { total: 0, high: 0, medium: 0, low: 0 },
    )
  }, [findings])

  const claimSummary = useMemo(() => {
    return claims.reduce(
      (acc, claim) => {
        acc.total += 1
        if (claim.status === "verified" || claim.status === "verified_secondary") {
          acc.verified += 1
        }
        if (claim.status === "weak_sources") {
          acc.weak += 1
        }
        return acc
      },
      { total: 0, verified: 0, weak: 0 },
    )
  }, [claims])

  const completedSteps = steps.filter((step) => step.status === "completed").length
  const [visibleStepCount, setVisibleStepCount] = useState(0)

  const timelinePercent = useMemo(() => {
    if (!steps.length) return 0
    return Math.round((completedSteps / steps.length) * 100)
  }, [completedSteps, steps.length])

  const targetVisibleStepCount = useMemo(() => {
    if (!reviewId && completedSteps === 0) return 0
    const runningIndex = steps.findIndex((step) => step.status === "running")
    if (runningIndex >= 0) return Math.max(completedSteps + 1, runningIndex + 1)
    if (completedSteps > 0) return Math.max(completedSteps, visibleStepCount)
    return reviewId ? 1 : 0
  }, [reviewId, steps, completedSteps, visibleStepCount])

  useEffect(() => {
    if (targetVisibleStepCount < visibleStepCount) {
      setVisibleStepCount(targetVisibleStepCount)
      return
    }
    if (targetVisibleStepCount === visibleStepCount) return
    const timer = window.setInterval(() => {
      setVisibleStepCount((count) => {
        if (count >= targetVisibleStepCount) return count
        return count + 1
      })
    }, 220)
    return () => window.clearInterval(timer)
  }, [targetVisibleStepCount, visibleStepCount])

  const visibleSteps = steps.slice(0, visibleStepCount)

  const downloadExport = async (
    endpointPath: string,
    fallbackFileName: string,
    mode: "reviewed" | "findings",
  ) => {
    if (!reviewId) return
    if (mode === "reviewed") setIsDownloadingReviewed(true)
    else setIsDownloadingFindings(true)
    try {
      const params = new URLSearchParams()
      if (clientName.trim()) params.set("client_name", clientName.trim())
      if (preparedBy.trim()) params.set("consultant_name", preparedBy.trim())
      if (subjectLine.trim()) params.set("subject", subjectLine.trim())
      const paramString = params.toString()
      const url = paramString
        ? buildEndpoint(apiBase, `${endpointPath}?${paramString}`)
        : buildEndpoint(apiBase, endpointPath)
      const response = await fetch(url)
      if (!response.ok) {
        throw new Error("Export failed.")
      }
      const blob = await response.blob()
      const disposition = response.headers.get("content-disposition") || ""
      const match = disposition.match(/filename=\"?([^\";]+)\"?/)
      const filename = match?.[1] || fallbackFileName
      const downloadUrl = URL.createObjectURL(blob)
      const anchor = document.createElement("a")
      anchor.href = downloadUrl
      anchor.download = filename
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(downloadUrl)
    } catch (error) {
      console.error(error)
    } finally {
      if (mode === "reviewed") setIsDownloadingReviewed(false)
      else setIsDownloadingFindings(false)
    }
  }

  const downloadReviewPack = async () => {
    if (!reviewId) return
    await downloadExport(
      `/reviewer/reviews/${reviewId}/pack`,
      `Review_Pack_${reviewId}.docx`,
      "reviewed",
    )
  }

  const downloadFindingsOnly = async () => {
    if (!reviewId) return
    await downloadExport(
      `/reviewer/reviews/${reviewId}/findings`,
      `Findings_Evidence_${reviewId}.docx`,
      "findings",
    )
  }

  const canExport = Boolean(reviewId)
  const isExporting = isDownloadingReviewed || isDownloadingFindings

  return (
    <div className="space-y-8">
      <header className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="space-y-2">
          <Button variant="ghost" size="sm" className="w-fit" asChild>
            <Link href="/dashboard/modules">
              <ArrowLeft className="mr-2 h-4 w-4" /> Back to Applications
            </Link>
          </Button>
          <div>
            <h1 className="text-3xl font-bold">Reviewer Agent</h1>
            <p className="text-muted-foreground">
              Tax technical review for missing facts, weak reasoning, source gaps, uncertainty, and client readiness.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={resetState} disabled={isUploading || isStarting}>
            <RefreshCcw className="mr-2 h-4 w-4" /> Reset
          </Button>
          <Button variant="outline" size="sm" onClick={downloadFindingsOnly} disabled={!canExport || isExporting}>
            {isDownloadingFindings ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <FileText className="mr-2 h-4 w-4" />
            )}
            Export Findings Only
          </Button>
        </div>
      </header>

      <div className="grid gap-4 md:grid-cols-4">
        <Card className="border border-border/70 bg-muted/30 transition-shadow hover:shadow-md">
          <CardContent className="space-y-1 p-4">
            <p className="text-xs text-muted-foreground">Workflow progress</p>
            <p className="text-lg font-semibold">
              {completedSteps}/{steps.length} steps
            </p>
          </CardContent>
        </Card>
        <Card className="border border-border/70 bg-muted/30 transition-shadow hover:shadow-md">
          <CardContent className="space-y-1 p-4">
            <p className="text-xs text-muted-foreground">Findings flagged</p>
            <p className="text-lg font-semibold">{findingSummary.total}</p>
            <p className="text-xs text-muted-foreground">
              {findingSummary.high} high · {findingSummary.medium} medium · {findingSummary.low} low
            </p>
          </CardContent>
        </Card>
        <Card className="border border-border/70 bg-muted/30 transition-shadow hover:shadow-md">
          <CardContent className="space-y-1 p-4">
            <p className="text-xs text-muted-foreground">Claims verified</p>
            <p className="text-lg font-semibold">
              {claimSummary.verified}/{claimSummary.total}
            </p>
            <p className="text-xs text-muted-foreground">{claimSummary.weak} weak sources</p>
          </CardContent>
        </Card>
        <Card className="border border-border/70 bg-muted/30 transition-shadow hover:shadow-md">
          <CardContent className="space-y-1 p-4">
            <p className="text-xs text-muted-foreground">Current status</p>
            <p className="text-sm font-medium">
              {statusMessage || "Ready to upload and start."}
            </p>
          </CardContent>
        </Card>
      </div>

      <Card className="border border-border/70 transition-shadow hover:shadow-md">
        <CardHeader>
          <CardTitle>Upload and configure</CardTitle>
          <CardDescription>Supported: PDF, DOCX, PPTX. Review runs in a structured multi-step flow.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 lg:grid-cols-[2fr,1fr]">
          <div className="space-y-4">
            <Label htmlFor="reviewer-upload">Document file</Label>
            <div className="rounded-xl border border-dashed border-border/70 bg-muted/20 p-4">
              <Input
                id="reviewer-upload"
                type="file"
                accept=".pdf,.docx,.pptx"
                onChange={(event) => {
                  const nextFile = event.target.files?.[0] ?? null
                  setFile(nextFile)
                  if (nextFile && !subjectLine.trim()) {
                    setSubjectLine(`Review Pack - ${nextFile.name}`)
                  }
                  resetState()
                }}
              />
              {file ? (
                <p className="mt-2 text-xs text-muted-foreground">
                  Selected: <span className="font-medium text-foreground">{file.name}</span> ({(file.size / 1024).toFixed(1)}
                  KB)
                </p>
              ) : (
                <p className="mt-2 text-xs text-muted-foreground">Drag a file here or click to browse.</p>
              )}
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="reviewer-client">Client name</Label>
                <Input
                  id="reviewer-client"
                  placeholder="Company Client"
                  value={clientName}
                  onChange={(event) => setClientName(event.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="reviewer-prepared-by">Prepared by</Label>
                <Input
                  id="reviewer-prepared-by"
                  placeholder="Reviewer Agent"
                  value={preparedBy}
                  onChange={(event) => setPreparedBy(event.target.value)}
                />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="reviewer-subject">Subject line</Label>
              <Input
                id="reviewer-subject"
                placeholder="Review Pack - Document name"
                value={subjectLine}
                onChange={(event) => setSubjectLine(event.target.value)}
              />
            </div>
          </div>
          <div className="space-y-4 rounded-lg border border-border/70 p-4">
            <div className="flex items-center justify-between">
              <Label className="text-sm">Enable web verification</Label>
              <Switch checked={enableWebVerification} onCheckedChange={setEnableWebVerification} />
            </div>
            <p className="text-xs text-muted-foreground">
              When enabled, claims tagged as regulatory or standards references are verified via Firecrawl-backed search.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button onClick={handleUpload} disabled={!file || isUploading} className="flex-1">
                {isUploading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <FileText className="mr-2 h-4 w-4" />}
                Upload
              </Button>
              <Button onClick={handleStartReview} disabled={!docId || isStarting} className="flex-1">
                {isStarting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <ShieldCheck className="mr-2 h-4 w-4" />}
                Start Review
              </Button>
            </div>
            {uploadError && <p className="text-xs text-red-600">Upload error: {uploadError}</p>}
            {startError && <p className="text-xs text-red-600">Start error: {startError}</p>}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 xl:grid-cols-[2fr,1fr,2fr]">
        <Card className="border border-border/70 transition-shadow hover:shadow-md">
          <CardHeader>
            <CardTitle>Document viewer</CardTitle>
            <CardDescription>Outline and anchors for review findings.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {documentSummary ? (
              <>
                <div className="rounded-lg border border-border/70 p-3 text-sm">
                  <p className="font-medium">{documentSummary.file_name}</p>
                  <div className="mt-2 flex flex-wrap gap-2 text-xs text-muted-foreground">
                    <span>Blocks: {documentSummary.summary.block_count}</span>
                    <span>Sections: {documentSummary.summary.structure_count}</span>
                    <span>Type: {documentSummary.summary.structure_type}</span>
                  </div>
                  {domains.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {domains.map((domain) => (
                        <Badge key={domain} variant="secondary">
                          {domain}
                        </Badge>
                      ))}
                    </div>
                  )}
                  {jurisdictions.length > 0 && (
                    <div className="mt-2 text-xs text-muted-foreground">
                      Jurisdictions: {jurisdictions.join(", ")}
                    </div>
                  )}
                </div>
                <ScrollArea className="h-[360px] rounded-lg border border-border/70 bg-white/70 p-3">
                  <div className="space-y-2 text-sm">
                    {documentSummary.structure.map((section) => (
                      <div key={section.id} className="flex items-start gap-2">
                        <Circle className="mt-1 h-3 w-3 text-muted-foreground" />
                        <div>
                          <p className="font-medium">{section.title}</p>
                          <p className="text-xs text-muted-foreground">{section.type}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              </>
            ) : (
              <div className="rounded-lg border border-dashed border-border/70 p-6 text-center text-sm text-muted-foreground">
                Upload a document to generate the outline and block anchors.
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border border-border/70 transition-shadow hover:shadow-md">
          <CardHeader>
            <CardTitle>Workflow timeline</CardTitle>
            <CardDescription>Real-time execution of reviewer steps.</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            <div className="h-full rounded-3xl border border-slate-200 bg-slate-100 p-3 shadow-lg">
              <div className="h-full rounded-2xl border border-slate-300 bg-white">
                <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2">
                  <div className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full bg-red-400" />
                    <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                    <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                  </div>
                  <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
                    <Monitor className="h-3.5 w-3.5 text-sky-600" />
                    Reviewer Live Workflow
                  </div>
                </div>

                <div className="relative flex h-[560px] flex-col space-y-4 overflow-hidden bg-slate-950 p-4 text-slate-100">
                  <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_20%_20%,rgba(14,165,233,0.12),transparent_45%),radial-gradient(circle_at_85%_80%,rgba(56,189,248,0.10),transparent_50%)]" />
                  <div className="rounded-lg border border-sky-500/30 bg-sky-500/10 px-3 py-2">
                    <p className="text-xs uppercase tracking-wide text-sky-300">Current activity</p>
                    <p className="mt-1 text-sm font-medium">
                      {statusMessage || "Waiting for review steps to start."}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                      <span className="rounded border border-sky-500/40 bg-slate-900/60 px-2 py-0.5 text-sky-200">
                        Steps: {completedSteps}/{steps.length}
                      </span>
                    </div>
                  </div>

                  <div>
                    <div className="mb-1 flex items-center justify-between text-xs text-slate-300">
                      <span>Workflow completion</span>
                      <span>{timelinePercent}%</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-800">
                      <div
                        className="h-2 rounded-full bg-sky-500 transition-all duration-500"
                        style={{ width: `${timelinePercent}%` }}
                      />
                    </div>
                  </div>

                  <div className="relative flex-1 space-y-2 overflow-y-auto pr-1">
                    {visibleSteps.map((step) => {
                      const isDone = step.status === "completed"
                      const isActive = step.status === "running"
                      return (
                        <div
                          key={step.id}
                          className={`flex items-start gap-2 rounded-md border px-2 py-1.5 ${
                            isActive
                              ? "border-sky-500/40 bg-sky-900/20 shadow-[0_0_0_1px_rgba(14,165,233,0.2)]"
                              : "border-slate-800 bg-slate-900"
                          }`}
                        >
                          {isDone ? (
                            <CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-400" />
                          ) : isActive ? (
                            <Loader2 className="mt-0.5 h-4 w-4 animate-spin text-sky-400" />
                          ) : (
                            <CircleDashed className="mt-0.5 h-4 w-4 text-slate-500" />
                          )}
                          <div>
                            <p className="text-xs font-medium text-slate-100">{step.label}</p>
                            <p className="text-[11px] text-slate-400">
                              {step.detail || step.status}
                            </p>
                            <div className="mt-1 h-1 rounded-full bg-slate-800">
                              <div
                                className="h-1 rounded-full bg-sky-500 transition-all duration-500"
                                style={{ width: `${Math.max(0, Math.min(step.progress, 100))}%` }}
                              />
                            </div>
                          </div>
                        </div>
                      )
                    })}
                    {visibleSteps.length === 0 ? (
                      <div className="rounded-md border border-slate-800 bg-slate-900 px-2 py-2 text-xs text-slate-400">
                        Waiting for review to start. Steps will appear live.
                      </div>
                    ) : null}
                  </div>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border border-border/70 transition-shadow hover:shadow-md">
          <CardHeader>
            <CardTitle>Findings & evidence</CardTitle>
            <CardDescription>Prioritized issues with suggestions and verification.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <Select value={severityFilter} onValueChange={setSeverityFilter}>
                <SelectTrigger className="w-[160px]">
                  <SelectValue placeholder="Severity" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All severities</SelectItem>
                  <SelectItem value="high">High</SelectItem>
                  <SelectItem value="medium">Medium</SelectItem>
                  <SelectItem value="low">Low</SelectItem>
                </SelectContent>
              </Select>
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  className="pl-9"
                  placeholder="Search findings..."
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                />
              </div>
            </div>

            <Tabs defaultValue="findings">
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="findings">Findings</TabsTrigger>
                <TabsTrigger value="evidence">Evidence</TabsTrigger>
              </TabsList>

              <TabsContent value="findings" className="space-y-3">
                {filteredFindings.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-border/70 p-6 text-center text-sm text-muted-foreground">
                    No findings yet. Run a review to populate the pack.
                  </div>
                ) : (
                  filteredFindings.map((finding) => (
                    <Card key={finding.id} className="border border-border/70 transition-shadow hover:shadow-md">
                      <CardHeader className="pb-2">
                        <div className="flex items-center justify-between">
                          <CardTitle className="text-base">{finding.title}</CardTitle>
                          <Badge variant="secondary">{SEVERITY_LABELS[finding.severity]}</Badge>
                        </div>
                        <CardDescription>{finding.category}</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-2 text-sm">
                        <p>{finding.description}</p>
                        {finding.evidence_snippets && finding.evidence_snippets.length > 0 && (
                          <div className="rounded-md bg-muted/40 p-2 text-xs text-muted-foreground">
                            {finding.evidence_snippets[0]}
                          </div>
                        )}
                        {finding.recommended_fix && (
                          <p className="text-xs text-muted-foreground">
                            Recommendation: <span className="text-foreground">{finding.recommended_fix}</span>
                          </p>
                        )}
                        {finding.needs_human_judgment && (
                          <div className="flex items-center gap-2 text-xs text-amber-600">
                            <TriangleAlert className="h-4 w-4" /> SME review recommended
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  ))
                )}
              </TabsContent>

              <TabsContent value="evidence" className="space-y-3">
                {claims.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-border/70 p-6 text-center text-sm text-muted-foreground">
                    Evidence checks will appear here after claim extraction.
                  </div>
                ) : (
                  claims.map((claim) => (
                    <Card key={claim.id} className="border border-border/70 transition-shadow hover:shadow-md">
                      <CardHeader className="pb-2">
                        <div className="flex items-center justify-between">
                          <CardTitle className="text-base">{claim.type}</CardTitle>
                          <Badge variant="secondary">{claim.status.replace("_", " ")}</Badge>
                        </div>
                        <CardDescription>{claim.text}</CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-2 text-sm">
                        {claim.sources.length > 0 ? (
                          claim.sources.map((source, index) => (
                            <div key={`${claim.id}-${index}`} className="rounded-md border border-border/60 p-2">
                              <p className="text-xs font-medium">{source.title || "Source"}</p>
                              <p className="text-xs text-muted-foreground">{source.snippet}</p>
                              {source.url && (
                                <p className="text-xs text-blue-600">{source.url}</p>
                              )}
                            </div>
                          ))
                        ) : (
                          <p className="text-xs text-muted-foreground">
                            No sources captured yet for this claim.
                          </p>
                        )}
                      </CardContent>
                    </Card>
                  ))
                )}
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
