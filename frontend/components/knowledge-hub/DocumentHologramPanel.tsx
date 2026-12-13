import { BrainCircuit, CheckCircle2, Eye, FileText, Trash2, Database, Calendar } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import type { KnowledgeHubDocument } from "./types"

type DocumentHologramPanelProps = {
  document: KnowledgeHubDocument
  formatFileSize: (bytes: number) => string
  onReviewDocument: (document: KnowledgeHubDocument) => void
  onDeleteDocument: (documentId: string) => void
  onAskBrain?: (document: KnowledgeHubDocument) => void
  onClose?: () => void
}

const statusLabels = {
  pending: "Pending Review",
  confirmed: "Indexed & Active",
  rejected: "Rejected",
} as const

const domainColors: Record<string, string> = {
  tax: "border-indigo-200 bg-indigo-50/80 text-indigo-700",
  trade: "border-violet-200 bg-violet-50/80 text-violet-700",
  esg: "border-emerald-200 bg-emerald-50/80 text-emerald-700",
  pmo: "border-amber-200 bg-amber-50/80 text-amber-700",
  general: "border-slate-200 bg-slate-50/80 text-slate-700",
}

export function DocumentHologramPanel({
  document,
  formatFileSize,
  onReviewDocument,
  onDeleteDocument,
  onAskBrain,
  onClose,
}: DocumentHologramPanelProps) {
  const evaluation = document.evaluation
  const domains = document.domains.length > 0 ? document.domains : evaluation?.detected_domains || []
  const uploadedAt = new Date(document.upload_date).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  })

  const isConfirmed = document.status === "confirmed"

  return (
    <article className="relative overflow-hidden rounded-3xl border border-slate-200 bg-white p-6 shadow-md transition-all duration-300 hover:shadow-lg">
      {/* Top absolute glow decoration (subtle) */}
      <div className="absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r from-sky-400 via-indigo-500 to-amber-400" />
      
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 gap-3">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-sky-100 bg-sky-50 text-sky-600">
            <FileText className="h-6 w-6" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-bold uppercase tracking-[0.2em] text-sky-600/80">Document Workspace</p>
            <h2 className="mt-1 break-words text-lg font-semibold text-slate-900 leading-snug" title={document.filename}>
              {document.filename}
            </h2>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
              <span className="flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5 text-slate-400" />
                {uploadedAt}
              </span>
              <span>•</span>
              <span>{formatFileSize(document.file_size)}</span>
              {evaluation?.chunk_count ? (
                <>
                  <span>•</span>
                  <span className="flex items-center gap-1 text-sky-600 font-medium">
                    <Database className="h-3.5 w-3.5" />
                    {evaluation.chunk_count} {evaluation.chunk_count === 1 ? "chunk" : "chunks"}
                  </span>
                </>
              ) : null}
            </div>
          </div>
        </div>

        {onClose && (
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close panel"
          >
            &times;
          </button>
        )}
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Badge
          className={`border px-2.5 py-1 text-xs font-semibold shadow-none ${
            isConfirmed
              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
              : document.status === "pending"
              ? "border-amber-200 bg-amber-50 text-amber-700"
              : "border-red-200 bg-red-50 text-red-700"
          }`}
        >
          <CheckCircle2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
          {statusLabels[document.status] || document.status.toUpperCase()}
        </Badge>

        <Badge
          className={`border px-2.5 py-1 text-xs font-semibold shadow-none ${
            isConfirmed
              ? "border-emerald-200 bg-emerald-100/30 text-emerald-700"
              : "border-slate-200 bg-slate-50 text-slate-500"
          }`}
        >
          Searchable by Brain: {isConfirmed ? "YES" : "NO"}
        </Badge>
      </div>

      <div className="mt-6 border-t border-slate-100 pt-5 space-y-5">
        {evaluation ? (
          <>
            <section>
              <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-slate-500">Summary</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-700">{evaluation.summary}</p>
            </section>

            <section>
              <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-slate-500">Assigned Domains</h3>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {domains.map((domain) => {
                  const colorClass = domainColors[domain.toLowerCase()] || "border-slate-200 bg-slate-50/80 text-slate-700"
                  return (
                    <span
                      key={domain}
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-[0.12em] ${colorClass}`}
                    >
                      {domain}
                    </span>
                  )
                })}
              </div>
            </section>

            {evaluation.key_insights.length > 0 ? (
              <section>
                <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-slate-500">Key Insights</h3>
                <ul className="mt-2.5 space-y-2.5 text-sm text-slate-700">
                  {evaluation.key_insights.slice(0, 3).map((insight) => (
                    <li key={insight} className="flex gap-2">
                      <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-500" />
                      <span className="leading-relaxed">{insight}</span>
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
          </>
        ) : (
          <p className="text-sm text-slate-500">Document metadata is loading...</p>
        )}
      </div>

      {/* Action Buttons Surface */}
      <div className="mt-6 border-t border-slate-100 pt-5 flex flex-col gap-2">
        <div className="flex gap-2">
          {document.status === "pending" ? (
            <Button
              onClick={() => onReviewDocument(document)}
              variant="outline"
              className="flex-1 border-amber-300 bg-amber-50/50 text-amber-800 hover:bg-amber-100 hover:text-amber-900"
            >
              <Eye className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Confirm & Index
            </Button>
          ) : null}

          {!document.isDemo && (
            <Button
              onClick={() => onDeleteDocument(document.document_id)}
              variant="outline"
              className="flex-1 border-red-200 text-red-600 hover:bg-red-50 hover:text-red-700"
              aria-label={`Delete ${document.filename}`}
            >
              <Trash2 className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Delete Document
            </Button>
          )}
        </div>
        {onAskBrain ? (
          <Button onClick={() => onAskBrain(document)} className="w-full bg-slate-900 text-white hover:bg-slate-800">
            <BrainCircuit className="mr-1.5 h-4 w-4" aria-hidden="true" />
            Ask Brain
          </Button>
        ) : null}
      </div>
    </article>
  )
}

