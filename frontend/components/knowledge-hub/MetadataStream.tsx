const streamLines = [
  "[INGESTION] Document indexed",
  "[EMBEDDING] Vector generation complete",
  "[LINKING] Linked to domain: TAX",
  "[VALIDATION] Metadata verified",
  "[INDEXING] Full-text index updated",
]

export function MetadataStream() {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white/86 p-4 shadow-sm backdrop-blur-md">
      <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-700">Metadata Stream</h2>
      <div className="mt-3 space-y-2 font-mono text-xs text-slate-600">
        {streamLines.map((line) => (
          <div key={line} className="flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
            <span>{line}</span>
          </div>
        ))}
        <div className="pt-1 text-sky-600 motion-safe:animate-pulse">_</div>
      </div>
    </section>
  )
}
