const concepts = [
  { label: "Participation Exemption", value: 96 },
  { label: "Qualifying Shareholdings", value: 88 },
  { label: "Qualifying Subsidiaries", value: 82 },
  { label: "Dividends", value: 74 },
  { label: "Capital Gains", value: 71 },
]

export function RelatedConcepts() {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white/86 p-4 shadow-sm backdrop-blur-md">
      <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-700">Related Concepts</h2>
      <div className="mt-4 space-y-3">
        {concepts.map((concept) => (
          <div key={concept.label}>
            <div className="mb-1 flex items-center justify-between gap-3 text-xs">
              <span className="text-slate-700">{concept.label}</span>
              <span className="font-mono text-slate-500">{concept.value}%</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-gradient-to-r from-cyan-300 to-amber-300"
                style={{ width: `${concept.value}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </section>
  )
}
