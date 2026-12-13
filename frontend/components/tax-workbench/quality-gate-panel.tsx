"use client"

import { AlertTriangle, CheckCircle2, CircleDashed, XCircle } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import {
  type QualityGateResult,
  type QualityStatus,
  readinessLabel,
} from "@/lib/tax-workbench"

const statusIcon = (status: QualityStatus) => {
  if (status === "pass") return <CheckCircle2 className="h-4 w-4 text-emerald-600" />
  if (status === "warning") return <AlertTriangle className="h-4 w-4 text-amber-600" />
  if (status === "fail") return <XCircle className="h-4 w-4 text-red-600" />
  return <CircleDashed className="h-4 w-4 text-slate-500" />
}

const readinessClass = (readiness: QualityGateResult["readiness"]) => {
  if (readiness === "not_suitable_for_use") return "border-red-200 bg-red-50 text-red-700"
  if (readiness === "ready_for_senior_review") return "border-amber-200 bg-amber-50 text-amber-700"
  if (readiness === "internal_working_draft") return "border-sky-200 bg-sky-50 text-sky-700"
  if (readiness === "brainstorming_only") return "border-slate-200 bg-slate-50 text-slate-700"
  return "border-emerald-200 bg-emerald-50 text-emerald-700"
}

export function QualityGatePanel({ result, compact = false }: { result: QualityGateResult; compact?: boolean }) {
  const checked = result.items.filter((item) => item.status !== "not_checked").length
  const passed = result.items.filter((item) => item.status === "pass").length
  const progress = result.items.length ? Math.round((passed / result.items.length) * 100) : 0
  const attentionItems = result.items.filter((item) => item.status === "fail" || item.status === "warning")
  const visibleItems = compact ? attentionItems.slice(0, 4) : result.items

  return (
    <aside className="space-y-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Quality gate</p>
          <h2 className="mt-1 text-lg font-semibold text-slate-950">Self-check loop</h2>
          <p className="mt-1 text-sm text-slate-600">{result.summary}</p>
        </div>
        <Badge variant="outline" className={readinessClass(result.readiness)}>
          {readinessLabel(result.readiness)}
        </Badge>
      </div>

      <div>
        <div className="mb-1 flex items-center justify-between text-xs text-slate-500">
          <span>{checked} checks evaluated</span>
          <span>{progress}% pass</span>
        </div>
        <Progress value={progress} />
      </div>

      <div className="space-y-2">
        {visibleItems.length ? visibleItems.map((item) => (
          <div key={item.id} className="flex gap-2 rounded-md border border-slate-100 bg-slate-50/70 p-2">
            <div className="mt-0.5">{statusIcon(item.status)}</div>
            <div>
              <p className="text-sm font-medium text-slate-900">{item.label}</p>
              <p className="text-xs leading-relaxed text-slate-600">{item.detail}</p>
            </div>
          </div>
        )) : (
          <div className="rounded-md border border-emerald-100 bg-emerald-50 p-2 text-sm text-emerald-800">
            Required checks are clear.
          </div>
        )}
      </div>

      <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Senior review triggers</p>
        {result.seniorReviewTriggers.length ? (
          <ul className="mt-2 space-y-1 text-xs text-slate-700">
            {result.seniorReviewTriggers.map((trigger) => (
              <li key={trigger}>{trigger}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-xs text-slate-600">No automatic trigger detected from the intake.</p>
        )}
      </div>
    </aside>
  )
}
