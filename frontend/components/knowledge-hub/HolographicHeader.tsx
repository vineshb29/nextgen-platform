import { DatabaseZap, ShieldCheck } from "lucide-react"

export function HolographicHeader() {
  return (
    <header className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white/88 px-5 py-5 shadow-sm backdrop-blur-md">
      <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-sky-300/80 to-transparent" />
      <div className="absolute -right-16 -top-20 h-44 w-44 rounded-full bg-sky-200/30 blur-3xl" aria-hidden="true" />

      <div className="relative flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="flex items-start gap-4">
          <div className="rounded-2xl border border-sky-200 bg-sky-50 p-3 text-sky-700 shadow-sm">
            <DatabaseZap className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.28em] text-sky-700/70">
              Institutional Intelligence Layer
            </p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950 md:text-4xl">
              Knowledge Hub
            </h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Browse and query indexed institutional knowledge with grounded responses.
            </p>
          </div>
        </div>

        <div className="flex w-fit items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-700">
          <ShieldCheck className="h-4 w-4" aria-hidden="true" />
          Secure retrieval online
        </div>
      </div>
    </header>
  )
}
