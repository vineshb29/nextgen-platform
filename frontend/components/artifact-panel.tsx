"use client"

import { useState } from "react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { Button } from "@/components/ui/button"
import { useArtifact } from "@/app/context/ArtifactContext"
import { API_ENDPOINTS } from "@/lib/api-config"
import { PptxJsPreview } from "@/components/pptxjs-preview"


export function ArtifactPanel() {
  const { artifact, updateArtifactContent, closeArtifact } = useArtifact()
  const [activeTab, setActiveTab] = useState("outline")
  const [selectedSlide, setSelectedSlide] = useState<number | null>(null)
  const [previewReady, setPreviewReady] = useState(false)
  const [suggestionsLoading, setSuggestionsLoading] = useState(false)
  const [suggestionsError, setSuggestionsError] = useState<string | null>(null)
  const [isExporting, setIsExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [previewZoom, setPreviewZoom] = useState(1.25)

  const deckSpec = artifact.content?.deckSpec
  const plan = artifact.content?.plan
  const slides = Array.isArray(deckSpec) ? deckSpec : deckSpec?.slides || []

  if (artifact.kind !== "slides") return null

  const previewSlides = artifact.content?.previewSlides || []
  const previewHtml = artifact.content?.previewHtml
  const suggestions = artifact.content?.suggestions || []
  const selectedPreview =
    selectedSlide !== null
      ? previewSlides.find((s) => s.index === selectedSlide)
      : previewSlides[0]
  const showPreviewSidebar = previewSlides.length > 1

  const adjustPreviewZoom = (delta: number) => {
    setPreviewZoom((prev) =>
      Math.max(0.75, Math.min(2.5, Number((prev + delta).toFixed(2)))),
    )
  }

  const updateDeckSlides = (nextSlides: any[]) => {
    const nextDeckSpec = Array.isArray(deckSpec)
      ? nextSlides
      : { ...(deckSpec || {}), slides: nextSlides }
    updateArtifactContent({ deckSpec: nextDeckSpec })
  }

  const updateSlideAt = (idx: number, patch: any) => {
    const nextSlides = slides.map((slide: any, i: number) =>
      i === idx ? { ...slide, ...patch } : slide,
    )
    updateDeckSlides(nextSlides)
  }

  const updateSlideContent = (
    idx: number,
    contentPatch: { paragraphs?: string[]; bullets?: string[] },
  ) => {
    const base = slides[idx] || {}
    const nextContent = { ...(base.content || {}), ...contentPatch }
    const nextPatch: any = { content: nextContent }
    if (contentPatch.bullets) {
      nextPatch.bullets = contentPatch.bullets.map((text) => ({
        text,
        status: "draft",
        evidence: [],
      }))
    }
    updateSlideAt(idx, nextPatch)
  }

  const handleAcceptOutline = () => {
    if (!deckSpec) return
    console.log("[ArtifactPanel] Outline accepted, generating preview")
    const snapshotId =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`
    updateArtifactContent({
      outlineSnapshot: {
        id: snapshotId,
        createdAt: new Date().toISOString(),
        slides,
      },
    })
    setPreviewReady(true)
    setActiveTab("preview")
    void generatePreviewHtml()
  }

  const normalizeStringArray = (value: any): string[] => {
    if (!value) return []
    if (Array.isArray(value)) {
      return value
        .map((item) =>
          typeof item === "string" ? item : item?.text ?? String(item),
        )
        .map((item) => String(item).trim())
        .filter(Boolean)
    }
    return [String(value).trim()].filter(Boolean)
  }

  const applySuggestion = (suggestion: any) => {
    const slideIndex = suggestion?.slide_index
    if (typeof slideIndex !== "number") return
    const targetIdx = slides.findIndex(
      (slide: any, idx: number) =>
        (typeof slide.index === "number" ? slide.index : idx) === slideIndex,
    )
    if (targetIdx === -1) return

    const target = slides[targetIdx] || {}
    const field = suggestion.field
    const action = suggestion.action
    const value = suggestion.value

    if (field === "title") {
      const nextValue =
        action === "append"
          ? `${target.title || ""} ${String(value || "")}`.trim()
          : String(value || "")
      updateSlideAt(targetIdx, { title: nextValue })
    }

    if (field === "subtitle") {
      const nextValue =
        action === "append"
          ? `${target.subtitle || ""} ${String(value || "")}`.trim()
          : String(value || "")
      updateSlideAt(targetIdx, { subtitle: nextValue })
    }

    if (field === "paragraphs") {
      const nextParas = normalizeStringArray(value)
      const current = normalizeStringArray(target.content?.paragraphs || [])
      const merged = action === "append" ? [...current, ...nextParas] : nextParas
      updateSlideContent(targetIdx, { paragraphs: merged })
    }

    if (field === "bullets") {
      const nextBullets = normalizeStringArray(value)
      const current = normalizeStringArray(target.content?.bullets || [])
      const merged = action === "append" ? [...current, ...nextBullets] : nextBullets
      updateSlideContent(targetIdx, { bullets: merged })
      updateSlideAt(targetIdx, {
        bullets: merged.map((text) => ({
          text,
          status: "draft",
          evidence: [],
        })),
      })
    }

    updateArtifactContent({
      suggestions: suggestions.filter((s) => s !== suggestion),
    })
  }

  const rejectSuggestion = (suggestion: any) => {
    updateArtifactContent({
      suggestions: suggestions.filter((s) => s !== suggestion),
    })
  }

  const buildSuggestionsPayload = () => {
    if (!plan) return null
    const slideOutline = slides.map((slide: any, idx: number) => ({
      index: typeof slide.index === "number" ? slide.index : idx,
      type: slide.type || "text",
      title: slide.title || `Slide ${idx + 1}`,
      subtitle: slide.subtitle || "",
      description: slide.description || "",
      content: {
        paragraphs: normalizeStringArray(slide.content?.paragraphs || []),
        bullets: normalizeStringArray(slide.content?.bullets || []),
      },
      data_hints: slide.data_hints || {},
    }))

    return {
      execution: {
        success: true,
        plan,
        slide_outline: slideOutline,
        agent_trace: [],
        memory_updates: {},
      },
      title: deckSpec?.deck?.title || "",
      subtitle: deckSpec?.deck?.audience || "",
      domain: deckSpec?.deck?.domain || "",
      message: "",
      history: [],
    }
  }

  const requestSuggestions = async () => {
    const payload = buildSuggestionsPayload()
    if (!payload) {
      setSuggestionsError("No plan context available for suggestions.")
      return
    }
    setSuggestionsLoading(true)
    setSuggestionsError(null)
    console.log("[ArtifactPanel] Fetching AI suggestions")
    try {
      const res = await fetch(API_ENDPOINTS.PPT_FINALIZE_SUGGESTIONS, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
      if (!res.ok) {
        const errText = await res.text().catch(() => "")
        throw new Error(errText || `Suggestions failed (${res.status})`)
      }
      const data = await res.json()
      updateArtifactContent({ suggestions: data.suggestions || [] })
    } catch (err: any) {
      console.error("[ArtifactPanel] Suggestions failed:", err)
      setSuggestionsError(err?.message || "Failed to fetch suggestions.")
    } finally {
      setSuggestionsLoading(false)
    }
  }

  const buildSlideOutline = () => {
    return slides.map((slide: any, idx: number) => ({
      index: typeof slide.index === "number" ? slide.index : idx,
      type: slide.type || "text",
      title: slide.title || `Slide ${idx + 1}`,
      subtitle: slide.subtitle || "",
      description: slide.description || "",
      content: {
        paragraphs: normalizeStringArray(slide.content?.paragraphs || []),
        bullets: normalizeStringArray(slide.content?.bullets || []),
      },
      data_hints: slide.data_hints || {},
    }))
  }

  async function postGeneratorRequest(body: any) {
    const primaryUrl = "/api/agentic_generator/"
    try {
      const res = await fetch(primaryUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })
      return res
    } catch (err) {
      console.error("[ArtifactPanel] Primary generator fetch failed:", err)
      const fallbackUrl = API_ENDPOINTS.PPT_AGENTIC_GENERATE
      const res = await fetch(fallbackUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })
      return res
    }
  }

  const generatePptx = async () => {
    if (!plan) {
      setExportError("No plan available. Please generate the outline first.")
      return
    }
    if (!slides.length) {
      setExportError("No slides available to export.")
      return
    }
    setIsExporting(true)
    setExportError(null)
    console.log("[ArtifactPanel] Generating PPTX from outline")
    try {
      const titleText = deckSpec?.deck?.title || "COMPANY_Brain_Deck"
      const subtitleText = deckSpec?.deck?.audience || "Company Brain"
      const generatorBody = {
        plan,
        slide_outline: buildSlideOutline(),
        title: titleText,
        subtitle: subtitleText,
        download: true,
        use_html_templates: false,
        use_deckspec_only: true,
        client_name: "Company Client",
      }

      const res = await postGeneratorRequest(generatorBody)

      if (!res.ok) {
        const errText = await res.text().catch(() => "")
        throw new Error(errText || `Export failed (${res.status})`)
      }

      const blob = await res.blob()
      const filename = `${titleText.replace(/\s+/g, "_")}_${new Date()
        .toISOString()
        .split("T")[0]}.pptx`
      const url = URL.createObjectURL(blob)
      updateArtifactContent({ pptxDownloadUrl: url })

      const link = document.createElement("a")
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
    } catch (err: any) {
      console.error("[ArtifactPanel] PPTX export failed:", err)
      setExportError(err?.message || "Failed to export PPTX.")
    } finally {
      setIsExporting(false)
    }
  }

  const generatePreviewHtml = async () => {
    if (!plan || !slides.length) {
      setPreviewError("No plan or slides available for preview.")
      return
    }
    setPreviewLoading(true)
    setPreviewError(null)
    console.log("[ArtifactPanel] Generating HTML preview from generator")
    try {
      const titleText = deckSpec?.deck?.title || "COMPANY_Brain_Deck"
      const subtitleText = deckSpec?.deck?.audience || "Company Brain"
      const generatorBody = {
        plan,
        slide_outline: buildSlideOutline(),
        title: titleText,
        subtitle: subtitleText,
        download: false,
        use_html_templates: false,
        use_deckspec_only: true,
        client_name: "Company Client",
      }

      const res = await postGeneratorRequest(generatorBody)

      if (!res.ok) {
        const errText = await res.text().catch(() => "")
        throw new Error(errText || `Preview failed (${res.status})`)
      }

      const data = await res.json()
      if (!data?.preview_html && !data?.preview_slides) {
        throw new Error("Preview data missing from generator response.")
      }
      updateArtifactContent({
        previewHtml: data.preview_html || "",
        previewSlides: data.preview_slides || [],
      })
      if (data?.pptx_base64) {
        const byteChars = atob(data.pptx_base64)
        const byteNumbers = new Array(byteChars.length)
        for (let i = 0; i < byteChars.length; i++) {
          byteNumbers[i] = byteChars.charCodeAt(i)
        }
        const byteArray = new Uint8Array(byteNumbers)
        const blob = new Blob([byteArray], {
          type: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        })
        const url = URL.createObjectURL(blob)
        updateArtifactContent({ pptxDownloadUrl: url })
      }
    } catch (err: any) {
      console.error("[ArtifactPanel] Preview generation failed:", err)
      setPreviewError(err?.message || "Failed to generate preview.")
    } finally {
      setPreviewLoading(false)
    }
  }


  return (
    <aside className="flex h-full w-full flex-col overflow-hidden rounded-3xl border bg-background/95 shadow-2xl backdrop-blur">
      <div className="border-b px-5 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-foreground">Presentation</h3>
            <p className="text-xs text-muted-foreground">
              Status: {artifact.status}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="rounded-full bg-sky-100 px-3 py-1 text-[11px] font-medium text-sky-700">
              Slides Artifact
            </div>
            <Button
              size="sm"
              variant="ghost"
              className="h-7 px-2 text-xs"
              onClick={closeArtifact}
            >
              Close
            </Button>
          </div>
        </div>
      </div>

      <Tabs
        value={activeTab}
        onValueChange={setActiveTab}
        className="flex h-full flex-col"
      >
        <TabsList className="mx-5 mt-4 grid grid-cols-3">
          <TabsTrigger value="outline">Outline</TabsTrigger>
          <TabsTrigger value="preview">Preview</TabsTrigger>
          <TabsTrigger value="export">Export</TabsTrigger>
        </TabsList>

        <TabsContent value="outline" className="flex-1 overflow-auto p-5">
          <div className="mb-4 flex items-center justify-between gap-2 rounded-xl border bg-white p-3 shadow-sm">
            <div>
              <div className="text-sm font-semibold text-slate-800">
                Outline Actions
              </div>
              <div className="text-xs text-slate-600">
                Use these buttons to accept the outline or request AI suggestions.
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" onClick={handleAcceptOutline} disabled={!deckSpec}>
                Accept Outline
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={generatePreviewHtml}
                disabled={previewLoading || !slides.length}
              >
                {previewLoading ? "Building Preview..." : "Build Preview"}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={requestSuggestions}
                disabled={suggestionsLoading || !slides.length}
              >
                {suggestionsLoading ? "Fetching Suggestions..." : "Get AI Suggestions"}
              </Button>
            </div>
          </div>

          <div className="mb-4 rounded-xl border bg-slate-50 p-3">
            <div className="text-sm font-semibold text-slate-800">
              Slide Outline Editor
            </div>
            <div className="mt-1 text-xs text-slate-600">
              Edit the outline, then click <strong>Accept Outline</strong>. Use{" "}
              <strong>Build Preview</strong> to render the HTML deck preview.
            </div>
          </div>

          {slides.length === 0 ? (
            <div className="rounded-xl border border-dashed p-4 text-xs text-muted-foreground">
              No slides yet. Generate an outline to populate this panel.
            </div>
          ) : (
            <div className="space-y-4">
              {slides.map((slide: any, idx: number) => (
                <div
                  key={slide.id || idx}
                  className="rounded-xl border bg-white p-4 shadow-sm"
                >
                  <div className="mb-2 flex items-center justify-between">
                    <div className="text-xs font-semibold text-muted-foreground">
                      Slide {idx + 1}
                    </div>
                    <div className="rounded-full bg-slate-100 px-2 py-1 text-[10px] text-slate-600">
                      {slide.type || "text"}
                    </div>
                  </div>

                  <input
                    value={slide.title || ""}
                    onChange={(e) => updateSlideAt(idx, { title: e.target.value })}
                    className="mb-2 w-full rounded-md border px-2 py-1 text-sm font-medium"
                    placeholder="Slide title"
                  />

                  <input
                    value={slide.subtitle || ""}
                    onChange={(e) => updateSlideAt(idx, { subtitle: e.target.value })}
                    className="mb-2 w-full rounded-md border px-2 py-1 text-sm"
                    placeholder="Slide subtitle (optional)"
                  />

                  <Textarea
                    value={slide.description || ""}
                    onChange={(e) => updateSlideAt(idx, { description: e.target.value })}
                    className="mb-2 min-h-[64px] text-sm"
                    placeholder="Slide intent / context"
                  />

                  <Textarea
                    value={(slide.content?.paragraphs || []).join("\n")}
                    onChange={(e) =>
                      updateSlideContent(idx, {
                        paragraphs: e.target.value
                          .split(/\r?\n+/)
                          .map((p: string) => p.trim())
                          .filter(Boolean),
                      })
                    }
                    className="mb-2 min-h-[84px] text-sm"
                    placeholder="Paragraphs (one per line)"
                  />

                  <Textarea
                    value={(slide.content?.bullets || []).join("\n")}
                    onChange={(e) =>
                      updateSlideContent(idx, {
                        bullets: e.target.value
                          .split(/\r?\n+/)
                          .map((b: string) => b.trim())
                          .filter(Boolean),
                      })
                    }
                    className="min-h-[84px] text-sm"
                    placeholder="Bullets (one per line)"
                  />

                  {(() => {
                    const slideSuggestions = suggestions.filter(
                      (s) =>
                        s.slide_index ===
                        (typeof slide.index === "number" ? slide.index : idx),
                    )
                    if (slideSuggestions.length === 0) return null
                    return (
                      <div className="mt-3 rounded-lg border border-dashed bg-slate-50 p-3">
                        <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          AI Suggestions
                        </div>
                        <div className="mt-2 space-y-2">
                          {slideSuggestions.map((sugg, suggestionIdx) => (
                            <div
                              key={`${slide.id || idx}-${suggestionIdx}`}
                              className="rounded-md border bg-white p-2 text-[12px]"
                            >
                              <div className="font-medium text-slate-700">
                                {sugg.field} ({sugg.action})
                              </div>
                              <div className="mt-1 text-slate-600">
                                {Array.isArray(sugg.value)
                                  ? sugg.value.join("; ")
                                  : String(sugg.value)}
                              </div>
                              {sugg.rationale && (
                                <div className="mt-1 text-[11px] text-slate-500">
                                  {sugg.rationale}
                                </div>
                              )}
                              <div className="mt-2 flex items-center gap-2">
                                <Button
                                  size="sm"
                                  onClick={() => applySuggestion(sugg)}
                                >
                                  Apply
                                </Button>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => rejectSuggestion(sugg)}
                                >
                                  Dismiss
                                </Button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )
                  })()}
                </div>
              ))}
            </div>
          )}

          {!previewReady && (
            <div className="mt-4 text-xs text-muted-foreground">
              Preview will render after acceptance.
            </div>
          )}
          {suggestionsError && (
            <div className="mt-2 text-xs text-red-600">{suggestionsError}</div>
          )}
          {previewError && (
            <div className="mt-2 text-xs text-red-600">{previewError}</div>
          )}
        </TabsContent>

        <TabsContent value="preview" className="flex-1 overflow-auto p-5">
          {!previewReady ? (
            <div className="rounded-xl border border-dashed p-6 text-xs text-muted-foreground">
              Accept the outline to generate the live HTML preview.
            </div>
          ) : previewSlides.length > 0 ? (
            <div className={`grid h-full gap-4 ${showPreviewSidebar ? "grid-cols-[180px_1fr]" : "grid-cols-1"}`}>
              {showPreviewSidebar && (
                <div className="space-y-2 overflow-auto pr-1">
                  {previewSlides.map((slide) => (
                    <button
                      key={slide.index}
                      onClick={() => setSelectedSlide(slide.index)}
                      className={`w-full rounded-md border p-2 text-left text-[11px] ${selectedSlide === slide.index
                        ? "border-sky-500 bg-sky-50"
                        : "border-border bg-white"
                        }`}
                    >
                      <img
                        src={slide.url}
                        alt={`Slide ${slide.index + 1}`}
                        className="mb-2 h-24 w-full rounded-sm border bg-slate-50 object-contain"
                      />
                      Slide {slide.index + 1}
                    </button>
                  ))}
                </div>
              )}

              <div className="flex min-h-0 flex-col rounded-xl border bg-white">
                <div className="flex items-center justify-between border-b px-3 py-2">
                  <div className="text-xs text-muted-foreground">
                    {selectedPreview ? `Slide ${selectedPreview.index + 1}` : "Preview"}
                  </div>
                  <div className="flex items-center gap-1">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 px-2 text-xs"
                      onClick={() => adjustPreviewZoom(-0.1)}
                    >
                      -
                    </Button>
                    <div className="min-w-[56px] text-center text-xs font-medium">
                      {Math.round(previewZoom * 100)}%
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 px-2 text-xs"
                      onClick={() => adjustPreviewZoom(0.1)}
                    >
                      +
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 px-2 text-xs"
                      onClick={() => setPreviewZoom(1.25)}
                    >
                      Reset
                    </Button>
                  </div>
                </div>
                <div className="relative flex-1 overflow-auto bg-slate-100/60 p-4">
                  {selectedPreview ? (
                    <img
                      src={selectedPreview.url}
                      alt={`Slide ${selectedPreview.index + 1}`}
                      className="mx-auto block h-auto max-w-none rounded-md shadow-sm"
                      style={{ width: `${previewZoom * 100}%` }}
                    />
                  ) : null}
                </div>
              </div>
            </div>
          ) : artifact.content?.pptxDownloadUrl ? (
            <div className="rounded-xl border bg-white p-3">
              <PptxJsPreview pptxUrl={artifact.content.pptxDownloadUrl} />
            </div>
          ) : previewHtml ? (
            <div className="h-full w-full rounded-xl border bg-white">
              <iframe
                title="Presentation Preview"
                className="h-[80vh] w-full rounded-xl"
                srcDoc={previewHtml}
              />
            </div>
          ) : (
            <div className="grid h-full grid-cols-[140px_1fr] gap-4">
              <div className="space-y-2 overflow-auto">
                {slides.map((slide: any, idx: number) => (
                  <button
                    key={slide.id || idx}
                    onClick={() => setSelectedSlide(idx)}
                    className={`w-full rounded-md border p-2 text-left text-[11px] ${selectedSlide === idx
                      ? "border-sky-500 bg-sky-50"
                      : "border-border"
                      }`}
                  >
                    <div className="mb-2 h-20 w-full overflow-hidden rounded-sm border bg-white p-2 text-[10px]">
                      <div className="font-semibold">
                        {slide.title || `Slide ${idx + 1}`}
                      </div>
                      <div className="mt-1 text-muted-foreground">
                        {(slide.bullets || slide.content?.bullets || [])
                          .slice(0, 2)
                          .map((b: any) => (
                            <div key={b.text || b}>- {b.text || b}</div>
                          ))}
                      </div>
                    </div>
                    Slide {idx + 1}
                  </button>
                ))}
              </div>
              <div className="flex items-center justify-center rounded-xl border bg-white p-4">
                {slides.length > 0 ? (
                  <div className="h-full w-full">
                    <div className="aspect-video w-full rounded-md border bg-white p-6">
                      <div className="text-2xl font-semibold text-foreground">
                        {slides[selectedSlide ?? 0]?.title || "Untitled"}
                      </div>
                      {slides[selectedSlide ?? 0]?.subtitle && (
                        <div className="mt-2 text-sm text-muted-foreground">
                          {slides[selectedSlide ?? 0]?.subtitle}
                        </div>
                      )}
                      <div className="mt-4 space-y-2 text-sm text-foreground">
                        {(slides[selectedSlide ?? 0]?.bullets ||
                          slides[selectedSlide ?? 0]?.content?.bullets ||
                          []
                        ).map((b: any, idx: number) => (
                          <div key={`${idx}-${b.text || b}`}>- {b.text || b}</div>
                        ))}
                        {(slides[selectedSlide ?? 0]?.content?.paragraphs || []).map(
                          (p: string, idx: number) => (
                            <div key={`${idx}-p`}>{p}</div>
                          ),
                        )}
                      </div>
                    </div>
                  </div>
                ) : null}
              </div>
            </div>
          )}
        </TabsContent>

        <TabsContent value="export" className="flex-1 p-5">
          <div className="rounded-xl border p-4">
            <div className="text-xs text-muted-foreground">
              Download the generated PPTX.
            </div>
            <div className="mt-3">
              {artifact.content?.pptxDownloadUrl ? (
                <a
                  href={artifact.content.pptxDownloadUrl}
                  download
                  className="text-sm font-medium text-sky-600 hover:underline"
                >
                  Download PPTX
                </a>
              ) : (
                <Button size="sm" variant="secondary" onClick={generatePptx} disabled={isExporting}>
                  {isExporting ? "Preparing..." : "Generate PPTX"}
                </Button>
              )}
              {exportError && (
                <div className="mt-2 text-xs text-red-600">{exportError}</div>
              )}
            </div>
          </div>
        </TabsContent>
      </Tabs>

      {artifact.kind === "slides" && (
        <div className="sticky bottom-0 border-t bg-background/95 px-5 py-3">
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={handleAcceptOutline} disabled={!deckSpec}>
              Accept Outline
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={generatePreviewHtml}
              disabled={previewLoading || !slides.length}
            >
              {previewLoading ? "Building Preview..." : "Build Preview"}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={requestSuggestions}
              disabled={suggestionsLoading || !slides.length}
            >
              {suggestionsLoading ? "Fetching Suggestions..." : "Get AI Suggestions"}
            </Button>
            {!previewReady && (
              <span className="text-xs text-muted-foreground">
                Preview will render after acceptance.
              </span>
            )}
          </div>
        </div>
      )}
    </aside>
  )
}
