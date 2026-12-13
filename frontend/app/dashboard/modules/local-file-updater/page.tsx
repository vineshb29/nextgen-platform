"use client"
export const dynamic = "force-static";

import Link from "next/link"
import { useMemo, useState } from "react"
import * as XLSX from "xlsx"
import { ArrowLeft, Download, Loader2, RefreshCcw, UploadCloud } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { API_ROOT } from "@/lib/api-config"

type FileKey = "guidelines" | "transcript" | "pdf" | "excel" | "template"
type UploadState = Record<FileKey, File | null>
type SheetRow = Record<string, string | number | null>

const initialState: UploadState = {
  guidelines: null,
  transcript: null,
  pdf: null,
  excel: null,
  template: null,
}

const endpoints = {
  preview: `${API_ROOT}/local-file-updater/preview`,
  sections: `${API_ROOT}/local-file-updater/sections`,
  generate: `${API_ROOT}/local-file-updater/generate`,
}

const friendlyName: Record<FileKey, string> = {
  guidelines: "OECD Guidelines (.txt, optional)",
  transcript: "Transcript (.docx, optional)",
  pdf: "Financials (.pdf, optional)",
  excel: "Variables (.xlsx, required)",
  template: "Template (.docx/.pptx, required for generate)",
}

async function fetchDownload(url: string, form: FormData, fallbackName: string) {
  const resp = await fetch(url, { method: "POST", body: form })
  if (!resp.ok) {
    const msg =
      (await resp
        .json()
        .then((j) => j?.detail || j?.error)
        .catch(() => null)) || resp.statusText
    throw new Error(msg)
  }
  const blob = await resp.blob()
  const disposition = resp.headers.get("content-disposition") || ""
  const match = disposition.match(/filename=\"?([^\";]+)\"?/)
  const filename = match?.[1] || fallbackName
  const urlObj = URL.createObjectURL(blob)
  const a = document.createElement("a")
  a.href = urlObj
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(urlObj)
}

async function postAndGetBlob(url: string, form: FormData) {
  const resp = await fetch(url, { method: "POST", body: form })
  if (!resp.ok) {
    const msg =
      (await resp
        .json()
        .then((j) => j?.detail || j?.error)
        .catch(() => null)) || resp.statusText
    throw new Error(msg)
  }
  const blob = await resp.blob()
  const disposition = resp.headers.get("content-disposition") || ""
  const match = disposition.match(/filename=\"?([^\";]+)\"?/)
  const filename = match?.[1] || "file"
  return { blob, filename }
}

async function blobToRows(blob: Blob): Promise<SheetRow[]> {
  const buffer = await blob.arrayBuffer()
  const wb = XLSX.read(buffer, { type: "array" })
  const ws = wb.Sheets[wb.SheetNames[0]]
  const json = XLSX.utils.sheet_to_json(ws, { defval: "" }) as SheetRow[]
  return json
}

function rowsToFile(rows: SheetRow[], filename = "variables_current.xlsx"): File {
  const ws = XLSX.utils.json_to_sheet(rows)
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, "Sheet1")
  const buffer = XLSX.write(wb, { bookType: "xlsx", type: "array" })
  return new File([buffer], filename, { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" })
}

export default function LocalFileUpdaterPage() {
  const [uploads, setUploads] = useState<UploadState>(initialState)
  const [busy, setBusy] = useState<keyof typeof endpoints | null>(null)
  const [status, setStatus] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [sheetRows, setSheetRows] = useState<SheetRow[] | null>(null)

  const readyPreview = useMemo(() => Boolean(uploads.excel || sheetRows), [uploads, sheetRows])
  const readyGenerate = useMemo(() => Boolean((uploads.excel || sheetRows) && uploads.template), [uploads, sheetRows])

  const handleFileChange = (key: FileKey) => (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null
    setUploads((prev) => ({ ...prev, [key]: file }))
  }

  const resetAll = () => {
    setUploads(initialState)
    setBusy(null)
    setStatus(null)
    setError(null)
    setSheetRows(null)
  }

  const run = async (kind: keyof typeof endpoints) => {
    const requiresTemplate = kind === "generate"
    const hasExcel = Boolean(uploads.excel || sheetRows)
    if (!hasExcel || (requiresTemplate && !uploads.template)) {
      setError("Please provide required files (Excel; Template for generate).")
      return
    }
    setBusy(kind)
    setStatus(null)
    setError(null)
    try {
      const form = new FormData()
      ;(Object.keys(uploads) as FileKey[]).forEach((k) => {
        const f = uploads[k]
        if (f) form.append(k, f)
      })

      if (sheetRows) {
        const file = rowsToFile(sheetRows)
        form.set("excel", file)
      }

      if (kind === "generate") {
        const name = "local-file-updater.zip"
        await fetchDownload(endpoints[kind], form, name)
        setStatus(`Downloaded ${name}`)
      } else {
        const { blob } = await postAndGetBlob(endpoints[kind], form)
        const rows = await blobToRows(blob)
        setSheetRows(rows)
        setStatus("Variables ready. Edit below and re-run if needed.")
      }
    } catch (err: any) {
      setError(err?.message || "Request failed.")
    } finally {
      setBusy(null)
    }
  }

  const handleCellChange = (rowIndex: number, key: string, value: string) => {
    setSheetRows((prev) => {
      if (!prev) return prev
      const next = [...prev]
      next[rowIndex] = { ...next[rowIndex], [key]: value }
      return next
    })
  }

  const downloadCurrentSheet = () => {
    if (!sheetRows) return
    const file = rowsToFile(sheetRows)
    const url = URL.createObjectURL(file)
    const a = document.createElement("a")
    a.href = url
    a.download = file.name
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-8">
      <header className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="space-y-2">
          <Button variant="ghost" size="sm" className="w-fit" asChild>
            <Link href="/dashboard/modules">
              <ArrowLeft className="mr-2 h-4 w-4" /> Back to Applications
            </Link>
          </Button>
          <div>
            <h1 className="text-3xl font-bold">Local File Updater for Re-Invoicing Profiles</h1>
            <p className="text-muted-foreground">Update local files for re-invoicing profiles using refreshed inputs.</p>
          </div>
        </div>
      </header>

      <Card className="border border-border/70">
        <CardHeader>
          <CardTitle>Upload inputs</CardTitle>
          <CardDescription>Excel required for all steps; template required to generate DOCX/PPTX.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 lg:grid-cols-[1.4fr,0.8fr]">
            <div className="space-y-6">
              <div className="grid gap-4 md:grid-cols-2">
                {(Object.keys(uploads) as FileKey[]).map((key) => (
                  <div key={key} className="space-y-2">
                    <Label htmlFor={key} className="flex items-center gap-2">
                      <UploadCloud className="h-4 w-4 text-muted-foreground" />
                      <span>{friendlyName[key]}</span>
                    </Label>
                    <Input
                      id={key}
                      type="file"
                      accept={
                        key === "excel"
                          ? ".xlsx"
                          : key === "template"
                          ? ".docx,.pptx"
                          : key === "transcript"
                          ? ".docx"
                          : key === "pdf"
                          ? ".pdf"
                          : key === "guidelines"
                          ? ".txt"
                          : undefined
                      }
                      onChange={handleFileChange(key)}
                      disabled={Boolean(busy)}
                    />
                    {uploads[key] && (
                      <p className="text-xs text-muted-foreground">
                        Selected: <span className="font-medium text-foreground">{uploads[key]?.name}</span>
                      </p>
                    )}
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap gap-3">
                <Button onClick={() => run("preview")} disabled={!readyPreview || busy !== null} className="gap-2">
                  {busy === "preview" ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCcw className="h-4 w-4" />}
                  Step 1: Fill & preview variables (xlsx)
                </Button>
                <Button onClick={() => run("sections")} disabled={!readyPreview || busy !== null} variant="secondary" className="gap-2">
                  {busy === "sections" ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCcw className="h-4 w-4" />}
                  Step 2: Fill section values (xlsx)
                </Button>
                <Button onClick={() => run("generate")} disabled={!readyGenerate || busy !== null} className="gap-2">
                  {busy === "generate" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                  Step 3: Generate DOCX/PPTX (+ xlsx)
                </Button>
                <Button type="button" variant="ghost" onClick={resetAll} disabled={Boolean(busy)}>
                  Reset
                </Button>
              </div>
            </div>

            <div className="space-y-4">
              <div className="rounded-lg border border-border/70 bg-muted/20 p-4">
                <p className="text-sm font-semibold text-foreground">How it works</p>
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-muted-foreground">
                  <li>Upload the Excel variables file.</li>
                  <li>Run step 1 or 2 to preview and edit values.</li>
                  <li>Upload a template and generate the output bundle.</li>
                </ol>
              </div>
              <div className="rounded-lg border border-border/70 bg-white p-4 text-sm text-muted-foreground">
                <p className="font-semibold text-foreground">Outputs</p>
                <p className="mt-2">Steps 1-2 return an updated XLSX. Step 3 downloads a ZIP with DOCX/PPTX and XLSX.</p>
              </div>
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex flex-col gap-3">
          {status && <p className="text-sm text-green-600">{status}</p>}
          {error && <p className="text-sm text-red-600">{error}</p>}
        </CardFooter>
      </Card>

      {sheetRows && (
        <Card className="border border-border/70">
          <CardHeader>
            <CardTitle>Edit variables</CardTitle>
            <CardDescription>Changes are kept locally and sent on next steps. Download to keep a copy.</CardDescription>
          </CardHeader>
          <CardContent className="overflow-auto">
            <div className="mb-3">
              <Button variant="outline" size="sm" onClick={downloadCurrentSheet}>
                Download current variables.xlsx
              </Button>
            </div>
            <div className="min-w-full overflow-auto">
              <table className="w-full border border-border/70 text-sm">
                <thead className="bg-muted/50">
                  <tr>
                    {Object.keys(sheetRows[0] || {}).map((col) => (
                      <th key={col} className="border border-border/60 px-2 py-1 text-left font-medium">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {sheetRows.map((row, rIdx) => (
                    <tr key={rIdx} className="odd:bg-muted/20">
                      {Object.entries(row).map(([col, val]) => (
                        <td key={col} className="border border-border/60 px-1 py-1">
                          <input
                            className="w-full border border-border/60 bg-background px-1 py-1 text-sm"
                            value={val ?? ""}
                            onChange={(e) => handleCellChange(rIdx, col, e.target.value)}
                          />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
