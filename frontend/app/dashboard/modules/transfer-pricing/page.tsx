"use client"

export const dynamic = "force-static"

import Link from "next/link"
import { useMemo, useState } from "react"
import { ArrowLeft, Download, Info, Loader2, UploadCloud } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { API_ROOT } from "@/lib/api-config"

const TP_API_URL = `${API_ROOT}/transfer-pricing/fill`

type FileKey = "guidelines" | "transcript" | "pdf" | "excel" | "template"

type UploadState = Record<FileKey, File | null>

const initialState: UploadState = {
  guidelines: null,
  transcript: null,
  pdf: null,
  excel: null,
  template: null,
}

const friendlyName: Record<FileKey, string> = {
  guidelines: "Guidelines (.txt preferred)",
  transcript: "Transcript (.docx)",
  pdf: "Financials (.pdf)",
  excel: "Variables Excel (.xlsx, cols C literal, D placeholder, E prompt)",
  template: "Template (.docx or .pptx)",
}

const acceptByKey: Partial<Record<FileKey, string>> = {
  guidelines: ".txt",
  transcript: ".docx",
  pdf: ".pdf",
  excel: ".xlsx",
  template: ".docx,.pptx",
}

export default function TransferPricingToolPage() {
  const [uploads, setUploads] = useState<UploadState>(initialState)
  const [submitting, setSubmitting] = useState(false)
  const [status, setStatus] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const isReady = useMemo(() => {
    return Boolean(uploads.excel && uploads.template)
  }, [uploads])

  const handleFileChange = (key: FileKey) => (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null
    setUploads((prev) => ({ ...prev, [key]: file }))
  }

  const resetAll = () => {
    setUploads(initialState)
    setStatus(null)
    setError(null)
  }

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!isReady) {
      setError("Please provide both Excel variables and a DOCX/PPTX template.")
      return
    }
    setSubmitting(true)
    setStatus("Processing...")
    setError(null)

    try {
      const form = new window.FormData();
      (Object.keys(uploads) as FileKey[]).forEach((key) => {
        const file = uploads[key]
        if (file) {
          form.append(key, file)
        }
      })

      const response = await fetch(TP_API_URL, {
        method: "POST",
        body: form,
      })

      if (!response.ok) {
        const message = await response
          .json()
          .then((j) => j?.detail || j?.error || response.statusText)
          .catch(() => response.statusText)
        throw new Error(message || "Upload failed")
      }

      const blob = await response.blob()
      const disposition = response.headers.get("content-disposition") || ""
      const match = disposition.match(/filename="?([^\";]+)"?/)
      const filename = match?.[1] || "transfer-pricing-output"
      const url = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      setStatus(`Downloaded ${filename}`)
    } catch (err: any) {
      setError(err?.message || "Something went wrong.")
      setStatus(null)
    } finally {
      setSubmitting(false)
    }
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
            <h1 className="text-3xl font-bold">Transfer Pricing Tool</h1>
            <p className="text-muted-foreground">
              Update a local file using prior local files and user-provided inputs.
            </p>
          </div>
        </div>
      </header>

      <Card className="border border-border/70">
        <CardHeader>
          <CardTitle>Upload inputs</CardTitle>
          <CardDescription>
            Required: Excel variables + Template. Optional: Guidelines (txt), Transcript (docx), Financials (pdf).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 lg:grid-cols-[1.4fr,0.8fr]">
            <form className="space-y-6" onSubmit={handleSubmit}>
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
                      accept={acceptByKey[key]}
                      onChange={handleFileChange(key)}
                      disabled={submitting}
                    />
                    {uploads[key] && (
                      <p className="text-xs text-muted-foreground">
                        Selected: <span className="font-medium text-foreground">{uploads[key]?.name}</span>
                      </p>
                    )}
                  </div>
                ))}
              </div>

              <div className="rounded-md border border-dashed border-border/70 bg-muted/30 p-3 text-sm text-muted-foreground">
                <div className="flex items-center gap-2 font-medium text-foreground">
                  <Info className="h-4 w-4 text-primary" />
                  Excel contract
                </div>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  <li>Column C: literal value</li>
                  <li>Column D: placeholder token to replace in DOCX/PPTX</li>
                  <li>Column E: prompt (optional) - resolved via Azure using your context</li>
                </ul>
              </div>

              <div className="flex flex-wrap gap-3">
                <Button type="submit" disabled={!isReady || submitting} className="gap-2">
                  {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                  {submitting ? "Filling template..." : "Generate & Download"}
                </Button>
                <Button type="button" variant="ghost" onClick={resetAll} disabled={submitting}>
                  Reset
                </Button>
                <p className="text-sm text-muted-foreground">Uploads stay local; output downloads on success.</p>
              </div>
            </form>

            <div className="space-y-4">
              <div className="rounded-lg border border-border/70 bg-muted/20 p-4">
                <p className="text-sm font-semibold text-foreground">Required</p>
                <ul className="mt-2 space-y-1 text-sm text-muted-foreground">
                  <li>Variables Excel (.xlsx)</li>
                  <li>Template (.docx or .pptx)</li>
                </ul>
              </div>
              <div className="rounded-lg border border-border/70 bg-white p-4">
                <p className="text-sm font-semibold text-foreground">Optional context</p>
                <ul className="mt-2 space-y-1 text-sm text-muted-foreground">
                  <li>Guidelines (.txt)</li>
                  <li>Transcript (.docx)</li>
                  <li>Financials (.pdf)</li>
                </ul>
              </div>
              <div className="rounded-lg border border-border/70 bg-muted/20 p-4 text-sm text-muted-foreground">
                <p className="font-semibold text-foreground">Output</p>
                <p className="mt-2">The filled DOCX/PPTX downloads automatically after the request completes.</p>
              </div>
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex flex-col gap-2">
          {status && <p className="text-sm text-green-600">{status}</p>}
          {error && <p className="text-sm text-red-600">{error}</p>}
        </CardFooter>
      </Card>
    </div>
  )
}
