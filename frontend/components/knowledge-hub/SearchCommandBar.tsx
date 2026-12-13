import { Search } from "lucide-react"

type SearchCommandBarProps = {
  value: string
  resultCount: number
  onChange: (value: string) => void
}

export function SearchCommandBar({ value, resultCount, onChange }: SearchCommandBarProps) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white/85 p-2 shadow-sm backdrop-blur">
      <label className="relative block" htmlFor="knowledge-hub-command-search">
        <span className="sr-only">Filter Knowledge Hub documents</span>
        <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
        <input
          id="knowledge-hub-command-search"
          type="search"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder="Filter documents, domains, summaries, or insights..."
          className="h-12 w-full rounded-xl border border-slate-200 bg-slate-50 pl-11 pr-28 text-sm text-slate-900 outline-none placeholder:text-slate-400 focus:border-sky-400 focus:bg-white focus:ring-2 focus:ring-sky-100"
        />
        <span className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-xs text-slate-500">
          {resultCount} shown
        </span>
      </label>
    </div>
  )
}
