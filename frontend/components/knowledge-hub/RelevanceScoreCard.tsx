type RelevanceScoreCardProps = {
  score: number
}

export function RelevanceScoreCard({ score }: RelevanceScoreCardProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(score)))
  const background = `conic-gradient(#d9a441 ${clamped * 3.6}deg, rgba(14,165,233,0.14) 0deg)`

  return (
    <section className="rounded-2xl border border-slate-200 bg-white/86 p-4 shadow-sm backdrop-blur-md">
      <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-700">Relevance</h2>
      <div className="mt-4 flex items-center gap-4">
        <div className="grid h-24 w-24 place-items-center rounded-full p-2" style={{ background }}>
          <div className="grid h-full w-full place-items-center rounded-full bg-white">
            <span className="text-2xl font-bold text-amber-700">{clamped}%</span>
          </div>
        </div>
        <div>
          <p className="font-semibold text-slate-900">High relevance</p>
          <p className="mt-1 text-sm leading-5 text-slate-500">Selected evidence strongly aligns with the TAX domain.</p>
        </div>
      </div>
    </section>
  )
}
