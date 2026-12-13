"use client"

import { useMemo, useRef, useState, type ChangeEvent, type DragEvent } from "react"
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"
import { ArrowLeft, Download, FileText, Loader2, Paperclip, RotateCcw, ShieldCheck, X } from "lucide-react"
import Link from "next/link"

import { QualityGatePanel } from "@/components/tax-workbench/quality-gate-panel"
import { StructuredTaxIntakeForm } from "@/components/tax-workbench/structured-tax-intake-form"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { useToast } from "@/hooks/use-toast"
import { API_ROOT } from "@/lib/api-config"
import { generateTaxMemo } from "@/lib/tax-memo-service"
import {
  DEFAULT_TAX_INTAKE,
  DOCUMENT_SKILL_REQUIREMENTS,
  buildOutputPrompt,
  formatQualityReportMarkdown,
  getTaxAreaLabel,
  runTaxQualityGate,
  type TaxWorkbenchIntake,
} from "@/lib/tax-workbench"

type MemoAttachment = {
  name: string
  size: number
  content: string
}

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024

function formatBytes(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

export default function TaxMemoPage() {
  const { toast } = useToast()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const [intake, setIntake] = useState<TaxWorkbenchIntake>({
    ...DEFAULT_TAX_INTAKE,
    workProductType: "Technical memo",
  })
  const [clientName, setClientName] = useState("Company Client")
  const [preparerName, setPreparerName] = useState("COMPANY ADVISORY Tax")
  const [subjectLine, setSubjectLine] = useState("")
  const [draftBrief, setDraftBrief] = useState("")
  const [memoPreview, setMemoPreview] = useState("")
  const [qualityReport, setQualityReport] = useState("")
  const [attachments, setAttachments] = useState<MemoAttachment[]>([])
  const [isDragActive, setIsDragActive] = useState(false)
  const [isParsingFiles, setIsParsingFiles] = useState(false)
  const [isGeneratingPreview, setIsGeneratingPreview] = useState(false)
  const [isExportingDocx, setIsExportingDocx] = useState(false)

  const qualityGate = useMemo(() => runTaxQualityGate(intake), [intake])
  const canExport = qualityGate.readiness !== "not_suitable_for_use"
  const canGenerate = qualityGate.readiness !== "not_suitable_for_use"
  const attachmentsText = attachments.map((file) => `### ${file.name}\n${file.content}`).join("\n\n")

  const buildRequest = (format: "markdown" | "docx") => {
    const prompt = buildOutputPrompt(intake, draftBrief)
    return {
      conversation_history: [],
      memo_prompt: [
        prompt,
        "",
        "DOCX skill requirements:",
        ...DOCUMENT_SKILL_REQUIREMENTS.map((item) => `- ${item}`),
        "- Create a Word-style memo body, not a chat answer.",
        "- Do not include renderer commands or implementation notes inside the memo body.",
      ].join("\n"),
      client_name: clientName.trim() || "Company Client",
      subject_line:
        subjectLine.trim() ||
        `${getTaxAreaLabel(intake.taxArea)} - ${intake.workProductType}`,
      focus_jurisdictions: intake.jurisdiction ? [intake.jurisdiction] : [],
      focus_tax_types: intake.taxArea ? [getTaxAreaLabel(intake.taxArea)] : [],
      context_json: JSON.stringify({
        tax_workbench_intake: intake,
        quality_gate: qualityGate,
        docx_skill_requirements: DOCUMENT_SKILL_REQUIREMENTS,
      }),
      attachments_text: attachmentsText,
      include_chat_context: false,
      include_attachments: attachmentsText.trim().length > 0,
      force_regulatory_index: true,
      preparer_name: preparerName,
      format,
    }
  }

  async function processFiles(files: File[]) {
    if (!files.length) return
    const oversized = files.find((file) => file.size > MAX_FILE_SIZE_BYTES)
    if (oversized) {
      toast({ title: "File too large", description: `${oversized.name} is larger than 20MB.`, variant: "destructive" })
      return
    }

    const formData = new FormData()
    files.forEach((file) => formData.append("files", file))
    setIsParsingFiles(true)
    try {
      const response = await fetch(`${API_ROOT}/chat/parse-attachments`, { method: "POST", body: formData })
      const payload = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(payload?.detail || "Could not parse attachments.")
      const parsed = Array.isArray(payload?.attachments) ? payload.attachments : []
      const next = parsed
        .map((item: { name?: string; content?: string; size?: number }, index: number) => ({
          name: item.name || files[index]?.name || `Attachment ${index + 1}`,
          size: typeof item.size === "number" ? item.size : files[index]?.size || 0,
          content: item.content || "",
        }))
        .filter((item: MemoAttachment) => item.content.trim().length > 0)
      if (!next.length) throw new Error("No readable text was found in the selected files.")
      setAttachments((previous) => [...previous, ...next])
      toast({ title: "Context attached", description: `${next.length} file${next.length === 1 ? "" : "s"} added to the memo context.` })
    } catch (error) {
      toast({ title: "Upload failed", description: error instanceof Error ? error.message : "Could not attach files.", variant: "destructive" })
    } finally {
      setIsParsingFiles(false)
      if (fileInputRef.current) fileInputRef.current.value = ""
    }
  }

  function handleFileInputChange(event: ChangeEvent<HTMLInputElement>) {
    void processFiles(Array.from(event.target.files || []))
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragActive(false)
    void processFiles(Array.from(event.dataTransfer.files || []))
  }

  const handleRunSelfCheck = () => {
    setQualityReport(formatQualityReportMarkdown(qualityGate))
    toast({
      title: "Quality gate updated",
      description: qualityGate.summary,
    })
  }

  const handleGeneratePreview = async () => {
    if (!canGenerate) {
      setQualityReport(formatQualityReportMarkdown(qualityGate))
      toast({
        title: "Required tax context missing",
        description: "Fix failed intake checks before generating a memo draft.",
        variant: "destructive",
      })
      return
    }
    setIsGeneratingPreview(true)
    setQualityReport(formatQualityReportMarkdown(qualityGate))
    try {
      const response = await generateTaxMemo(buildRequest("markdown"))
      if (!response.success || !response.memo_content) {
        throw new Error(response.error || "Memo preview generation failed.")
      }
      setMemoPreview(response.memo_content)
      toast({
        title: "Memo draft generated",
        description: "Review the draft and quality report before exporting.",
      })
    } catch (error) {
      toast({
        title: "Preview failed",
        description: error instanceof Error ? error.message : "Could not generate memo preview.",
        variant: "destructive",
      })
    } finally {
      setIsGeneratingPreview(false)
    }
  }

  const handleExportDocx = async () => {
    if (!canExport) {
      toast({
        title: "Self-check failed",
        description: "Fix failed intake fields before exporting a DOCX.",
        variant: "destructive",
      })
      return
    }
    setIsExportingDocx(true)
    setQualityReport(formatQualityReportMarkdown(qualityGate))
    try {
      const response = await generateTaxMemo(buildRequest("docx"))
      if (!response.success) {
        throw new Error(response.error || "DOCX export failed.")
      }
      toast({
        title: "DOCX export started",
        description: "The generated memo has been sent to your browser downloads.",
      })
    } catch (error) {
      toast({
        title: "DOCX export failed",
        description: error instanceof Error ? error.message : "Could not export memo.",
        variant: "destructive",
      })
    } finally {
      setIsExportingDocx(false)
    }
  }

  return (
    <main className="mx-auto max-w-[1500px] space-y-6">
      <header className="flex flex-col gap-4 border-b border-slate-200 pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" asChild>
            <Link href="/dashboard/modules">
              <ArrowLeft className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <p className="text-sm text-slate-500">Applications</p>
            <h1 className="text-2xl font-semibold tracking-tight text-slate-950">Tax Memo Builder</h1>
            <p className="mt-1 text-sm text-slate-600">Generate Company-style tax memos from facts, sources, and review checks.</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={handleRunSelfCheck}>
            <ShieldCheck className="mr-2 h-4 w-4" />
            Run Self-Check
          </Button>
          <Button variant="outline" onClick={handleGeneratePreview} disabled={isGeneratingPreview || !canGenerate}>
            {isGeneratingPreview ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <FileText className="mr-2 h-4 w-4" />}
            Generate Draft
          </Button>
          <Button onClick={handleExportDocx} disabled={isExportingDocx || !canExport}>
            {isExportingDocx ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />}
            Export DOCX
          </Button>
        </div>
      </header>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_390px]">
        <div className="space-y-5">
          <section className="grid gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-3">
            <div className="space-y-1.5">
              <Label>Client name</Label>
              <Input value={clientName} onChange={(event) => setClientName(event.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label>Prepared by</Label>
              <Input value={preparerName} onChange={(event) => setPreparerName(event.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label>Subject line</Label>
              <Input
                placeholder="Auto-filled from tax area if blank"
                value={subjectLine}
                onChange={(event) => setSubjectLine(event.target.value)}
              />
            </div>
          </section>

          <StructuredTaxIntakeForm intake={intake} onChange={setIntake} mode="memo" compact />

          <section
            onDragEnter={(event) => { event.preventDefault(); setIsDragActive(true) }}
            onDragOver={(event) => { event.preventDefault(); setIsDragActive(true) }}
            onDragLeave={(event) => { event.preventDefault(); setIsDragActive(false) }}
            onDrop={handleDrop}
            className={`rounded-lg border p-4 shadow-sm transition ${isDragActive ? "border-sky-400 bg-sky-50" : "border-slate-200 bg-white"}`}
          >
            <input ref={fileInputRef} type="file" multiple accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.csv,.md" className="sr-only" onChange={handleFileInputChange} />
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-md bg-sky-50 text-sky-700">
                {isParsingFiles ? <Loader2 className="h-5 w-5 animate-spin" /> : <Paperclip className="h-5 w-5" />}
              </div>
              <div className="min-w-0 flex-1">
                <h2 className="font-semibold text-slate-950">Context documents</h2>
                <p className="text-sm text-slate-600">
                  Drop files here or{" "}
                  <button type="button" className="font-medium text-sky-700 hover:text-sky-800" onClick={() => fileInputRef.current?.click()} disabled={isParsingFiles}>
                    browse
                  </button>
                </p>
              </div>
            </div>
            {attachments.length ? (
              <div className="mt-3 grid gap-2">
                {attachments.map((file, index) => (
                  <div key={`${file.name}-${index}`} className="flex items-center justify-between gap-3 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-slate-900">{file.name}</p>
                      <p className="text-xs text-slate-500">{formatBytes(file.size)}</p>
                    </div>
                    <button type="button" aria-label={`Remove ${file.name}`} className="rounded-full p-1 text-slate-500 hover:bg-white hover:text-slate-800" onClick={() => setAttachments((previous) => previous.filter((_, fileIndex) => fileIndex !== index))}>
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            ) : null}
          </section>

          <section className="space-y-2 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <Label>Drafting brief</Label>
            <Textarea
              className="min-h-[140px]"
              placeholder="Add the tax question, preferred emphasis, known source references, or Company style instructions."
              value={draftBrief}
              onChange={(event) => setDraftBrief(event.target.value)}
            />
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-slate-950">Draft preview</h2>
                <p className="text-sm text-slate-600">Generated markdown preview before DOCX export.</p>
              </div>
              <Button variant="outline" size="sm" onClick={() => setMemoPreview("")} disabled={!memoPreview}>
                <RotateCcw className="mr-2 h-4 w-4" />
                Clear
              </Button>
            </div>
            {memoPreview ? (
              <div className="prose prose-sm max-w-none rounded-md border border-slate-100 bg-slate-50 p-4">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{memoPreview}</ReactMarkdown>
              </div>
            ) : (
              <div className="rounded-md border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
                Generate a draft to preview the memo and review points here.
              </div>
            )}
          </section>
        </div>

        <div className="space-y-5">
          <QualityGatePanel result={qualityGate} compact />
          <details className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <summary className="cursor-pointer text-sm font-medium text-slate-900">Quality report details</summary>
            <pre className="mt-3 max-h-[320px] overflow-auto whitespace-pre-wrap rounded-md bg-slate-950 p-3 text-xs text-slate-100">
              {qualityReport || formatQualityReportMarkdown(qualityGate)}
            </pre>
          </details>
        </div>
      </div>

      {isGeneratingPreview || isExportingDocx ? (
        <div className="fixed inset-0 z-50 grid place-items-center bg-white/70 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-sky-100 bg-white p-6 text-center shadow-xl">
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-sky-50">
              <Loader2 className="h-7 w-7 animate-spin text-sky-700" />
            </div>
            <p className="font-semibold text-slate-950">{isExportingDocx ? "Exporting DOCX" : "Drafting memo"}</p>
            <p className="mt-1 text-sm text-slate-600">Applying tax checks and Company memo structure.</p>
          </div>
        </div>
      ) : null}
    </main>
  )
}
