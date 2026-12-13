import { FileSearch, Radar, ScanLine, Upload, Verified } from "lucide-react"
import type { ChangeEvent } from "react"

import { Button } from "@/components/ui/button"
import type { OperationStatus } from "./types"

type GestureCommandPanelProps = {
  uploading: boolean
  operationStatus: OperationStatus
  statusMessage: string
  onFileUpload: (event: ChangeEvent<HTMLInputElement>) => void
}

const commands = [
  { label: "Upload", icon: Upload },
  { label: "Scan", icon: ScanLine },
  { label: "Index", icon: Radar },
  { label: "Query", icon: FileSearch },
  { label: "Verify", icon: Verified },
]

export function GestureCommandPanel({
  uploading,
  operationStatus,
  statusMessage,
  onFileUpload,
}: GestureCommandPanelProps) {
  return (
    <section
      aria-label="Knowledge Hub commands"
      className="rounded-2xl border border-slate-200 bg-white/86 p-4 shadow-sm backdrop-blur-md"
    >
      <div className="mb-3 flex items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-800">
            Command Surface
          </h2>
          <p className="mt-1 text-xs text-slate-500">Upload, validate, and activate knowledge.</p>
        </div>
        <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-1 text-[10px] uppercase tracking-[0.14em] text-emerald-700">
          Ready
        </span>
      </div>

      <div className="grid grid-cols-5 gap-2">
        {commands.map((command) => {
          const Icon = command.icon
          return (
            <div
              key={command.label}
              className="flex min-h-16 flex-col items-center justify-center gap-1 rounded-xl border border-slate-200 bg-slate-50 text-slate-600"
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span className="text-[10px] font-medium uppercase tracking-[0.12em]">{command.label}</span>
            </div>
          )
        })}
      </div>

      <label htmlFor="knowledge-hub-file-upload" className="mt-4 block">
        <input
          id="knowledge-hub-file-upload"
          type="file"
          accept=".pdf,.docx,.doc,.pptx,.ppt,.txt"
          onChange={onFileUpload}
          className="sr-only"
          disabled={uploading}
        />
        <Button
          disabled={uploading}
          asChild
          className="w-full border border-sky-300 bg-sky-600 text-white shadow-sm hover:bg-sky-700 focus-visible:ring-sky-200"
        >
          <span>
            <Upload className="mr-2 h-4 w-4" aria-hidden="true" />
            {uploading ? "Uploading document..." : "Upload Document"}
          </span>
        </Button>
      </label>

      {operationStatus !== "idle" ? (
        <div className="mt-3 rounded-xl border border-sky-100 bg-sky-50 px-3 py-2 text-xs text-slate-600">
          <span className="font-semibold uppercase text-sky-700">{operationStatus}</span>
          {statusMessage ? <span className="ml-2">{statusMessage}</span> : null}
        </div>
      ) : null}
    </section>
  )
}
