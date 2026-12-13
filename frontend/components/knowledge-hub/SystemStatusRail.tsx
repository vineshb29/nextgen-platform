import { Activity, BrainCircuit, CheckCircle2, Database, Search } from "lucide-react"

import type { DashboardMetrics } from "./types"

type SystemStatusRailProps = {
  metrics: DashboardMetrics
}

export function SystemStatusRail({ metrics }: SystemStatusRailProps) {
  const items = [
    { label: "Online status", value: "Online", icon: Activity, tone: "text-emerald-600" },
    { label: "Knowledge nodes", value: metrics.knowledgeNodes.toLocaleString(), icon: BrainCircuit, tone: "text-sky-700" },
    { label: "Documents indexed", value: metrics.documentsIndexed.toLocaleString(), icon: Database, tone: "text-sky-700" },
    { label: "Queries today", value: metrics.queriesToday.toLocaleString(), icon: Search, tone: "text-sky-700" },
    { label: "Accuracy rate", value: `${metrics.accuracyRate}%`, icon: CheckCircle2, tone: "text-amber-700" },
  ]

  return (
    <aside className="rounded-2xl border border-slate-200 bg-white/86 p-4 shadow-sm backdrop-blur-md">
      <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-700">System Status</h2>
      <div className="mt-4 space-y-3">
        {items.map((item) => {
          const Icon = item.icon
          return (
            <div key={item.label} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-slate-500">
                <Icon className={`h-3.5 w-3.5 ${item.tone}`} aria-hidden="true" />
                {item.label}
              </div>
              <div className={`mt-1 text-lg font-semibold ${item.tone}`}>{item.value}</div>
            </div>
          )
        })}
      </div>
      <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
        Recent activity: document indexed and linked to TAX.
      </div>
    </aside>
  )
}
