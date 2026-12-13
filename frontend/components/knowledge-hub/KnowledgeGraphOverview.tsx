const nodes = ["TAX", "Legal", "Finance", "Consulting", "Compliance", "Corp. Gov."]

export function KnowledgeGraphOverview() {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white/86 p-4 shadow-sm backdrop-blur-md">
      <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-700">Knowledge Graph</h2>
      <div className="mt-4 grid grid-cols-2 gap-2">
        {nodes.map((node) => (
          <div
            key={node}
            className={`rounded-xl border px-3 py-2 text-xs font-semibold ${
              node === "TAX"
                ? "border-amber-200 bg-amber-50 text-amber-800"
                : "border-slate-200 bg-slate-50 text-slate-600"
            }`}
          >
            {node}
          </div>
        ))}
      </div>
      <p className="mt-3 text-xs leading-5 text-slate-500">
        TAX is the active domain for the selected uploaded memo. Secondary domains remain available for cross-domain retrieval.
      </p>
    </section>
  )
}
