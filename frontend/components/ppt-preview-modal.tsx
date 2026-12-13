"use client"

import React, { useState, useMemo } from "react"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog"
import { ChevronLeft, ChevronRight, Download, X, Edit2, Check, Eye } from "lucide-react"
import { Textarea } from "@/components/ui/textarea"
import { Input } from "@/components/ui/input"

interface Slide {
  index: number
  type: string
  title: string
  narrative_md?: string
  render_payload?: any
  html_template?: string
}

interface PPTPreviewModalProps {
  isOpen: boolean
  onClose: () => void
  slides: Slide[]
  title: string
  subtitle: string
  onDownload: () => void
  onUpdateSlide?: (index: number, updates: Partial<Slide>) => void
  isDownloading?: boolean
}

export function PPTPreviewModal({
  isOpen,
  onClose,
  slides,
  title,
  subtitle,
  onDownload,
  onUpdateSlide,
  isDownloading = false,
}: PPTPreviewModalProps) {
  const [currentSlideIndex, setCurrentSlideIndex] = useState(0)
  const [editMode, setEditMode] = useState(false)
  const [editedTitle, setEditedTitle] = useState("")
  const [editedContent, setEditedContent] = useState("")

  const slideNavItems = useMemo(() => {
    const items = [
      {
        index: 0,
        label: title || "Cover",
        subtitle: subtitle || "Title slide",
      },
    ]
    slides.forEach((slide, idx) => {
      items.push({
        index: idx + 1,
        label: slide.title || `Slide ${idx + 1}`,
        subtitle: slide.type ? slide.type.replace("-", " ") : "Content slide",
      })
    })
    return items
  }, [slides, subtitle, title])

  // Include title slide (index -1) + content slides
  const totalSlides = slides.length + 1
  const isOnTitleSlide = currentSlideIndex === 0
  const currentContentSlide = isOnTitleSlide ? null : slides[currentSlideIndex - 1]

  const handlePrevious = () => {
    if (currentSlideIndex > 0) {
      setCurrentSlideIndex(currentSlideIndex - 1)
      setEditMode(false)
    }
  }

  const handleNext = () => {
    if (currentSlideIndex < totalSlides - 1) {
      setCurrentSlideIndex(currentSlideIndex + 1)
      setEditMode(false)
    }
  }

  const handleEditToggle = () => {
    if (!editMode && currentContentSlide) {
      setEditedTitle(currentContentSlide.title)
      setEditedContent(currentContentSlide.narrative_md || "")
    }
    setEditMode(!editMode)
  }

  const handleSaveEdit = () => {
    if (currentContentSlide && onUpdateSlide) {
      onUpdateSlide(currentContentSlide.index, {
        title: editedTitle,
        narrative_md: editedContent,
      })
    }
    setEditMode(false)
  }

  const handleSelectSlide = (index: number) => {
    setCurrentSlideIndex(index)
    setEditMode(false)
  }

  const renderSlideContent = () => {
    if (isOnTitleSlide) {
      return (
        <div className="flex h-full flex-col items-center justify-center text-white" style={{ background: "linear-gradient(135deg, #061a2a 0%, #0b2b42 100%)" }}>
          <h1 className="mb-4 text-center text-5xl font-bold">{title}</h1>
          <p className="text-center text-2xl opacity-90">{subtitle}</p>
        </div>
      )
    }

    if (!currentContentSlide) return null

    if (editMode) {
      return (
        <div className="flex h-full flex-col gap-4 overflow-auto p-8">
          <div>
            <label className="mb-2 block text-sm font-medium">Slide Title</label>
            <Input
              value={editedTitle}
              onChange={(e) => setEditedTitle(e.target.value)}
              className="text-lg font-semibold"
            />
          </div>
          <div className="flex-1">
            <label className="mb-2 block text-sm font-medium">Slide Content (Markdown)</label>
            <Textarea
              value={editedContent}
              onChange={(e) => setEditedContent(e.target.value)}
              className="h-full min-h-[300px] font-mono text-sm"
              placeholder="Enter markdown content..."
            />
          </div>
          <div className="flex gap-2">
            <Button onClick={handleSaveEdit} className="flex-1">
              <Check className="mr-2 h-4 w-4" />
              Save Changes
            </Button>
            <Button onClick={handleEditToggle} variant="outline">
              Cancel
            </Button>
          </div>
        </div>
      )
    }

    return (
      <div className="flex h-full flex-col overflow-auto bg-white p-8">
        {/* Slide Type Badge */}
        <div className="mb-4 inline-flex w-fit items-center gap-2 rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-800">
          <span className="capitalize">{currentContentSlide.type.replace("-", " ")}</span>
        </div>

        {/* Slide Title */}
        <h2 className="mb-6 text-4xl font-bold text-gray-900">{currentContentSlide.title}</h2>

        {/* Slide Content */}
        <div className="flex-1 space-y-4">
          {currentContentSlide.narrative_md && (
            <div
              className="prose prose-lg max-w-none"
              dangerouslySetInnerHTML={{
                __html: renderMarkdownToHTML(currentContentSlide.narrative_md),
              }}
            />
          )}

          {/* Render payload based on slide type */}
          {currentContentSlide.type === "chart" && currentContentSlide.render_payload && (
            <div className="mt-6 rounded-lg border border-gray-200 bg-gray-50 p-6">
              <div className="mb-4 text-sm font-medium text-gray-600">
                Chart: {currentContentSlide.render_payload.chart_type || "column"}
              </div>
              <div className="space-y-2">
                <div className="text-sm text-gray-600">
                  Categories: {JSON.stringify(currentContentSlide.render_payload.categories || [])}
                </div>
                {currentContentSlide.render_payload.series?.map((s: any, i: number) => (
                  <div key={i} className="text-sm text-gray-600">
                    {s.name}: {JSON.stringify(s.values || [])}
                  </div>
                ))}
              </div>
            </div>
          )}

          {currentContentSlide.type === "table" && currentContentSlide.render_payload && (
            <div className="mt-6 overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200 rounded-lg border border-gray-200">
                <thead className="bg-blue-600">
                  <tr>
                    {currentContentSlide.render_payload.headers?.map((header: string, i: number) => (
                      <th
                        key={i}
                        className="px-6 py-3 text-left text-sm font-semibold text-white"
                      >
                        {header}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 bg-white">
                  {currentContentSlide.render_payload.rows?.map((row: string[], i: number) => (
                    <tr key={i}>
                      {row.map((cell: string, j: number) => (
                        <td key={j} className="px-6 py-4 text-sm text-gray-900">
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {currentContentSlide.type === "image" && currentContentSlide.render_payload && (
            <div className="mt-6 rounded-lg border-2 border-dashed border-gray-300 bg-gray-50 p-12 text-center">
              <div className="text-sm font-medium text-gray-500">Image Placeholder</div>
              <div className="mt-2 text-xs text-gray-400">
                {currentContentSlide.render_payload.image_description}
              </div>
            </div>
          )}
        </div>
      </div>
    )
  }

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="flex h-[92vh] max-w-[92vw] flex-col p-0">
        <DialogHeader className="border-b px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <DialogTitle className="text-xl font-bold">PowerPoint Preview</DialogTitle>
              <DialogDescription className="mt-1">
                Slide {currentSlideIndex + 1} of {totalSlides}
              </DialogDescription>
            </div>
            <div className="flex items-center gap-2">
              {!isOnTitleSlide && onUpdateSlide && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleEditToggle}
                  disabled={editMode}
                >
                  <Edit2 className="mr-2 h-4 w-4" />
                  {editMode ? "Editing..." : "Edit"}
                </Button>
              )}
              <Button
                onClick={onDownload}
                disabled={isDownloading}
                size="sm"
              >
                <Download className="mr-2 h-4 w-4" />
                {isDownloading ? "Downloading..." : "Download PPTX"}
              </Button>
              <Button variant="ghost" size="icon" onClick={onClose}>
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </DialogHeader>

        {/* Slide Content Area */}
        <div className="flex flex-1 overflow-hidden bg-slate-950">
          <aside className="w-64 shrink-0 border-r border-slate-800 bg-slate-900/80 p-4">
            <div className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Slides
            </div>
            <div className="space-y-2 overflow-y-auto pr-1">
              {slideNavItems.map((item) => (
                <button
                  key={item.index}
                  type="button"
                  onClick={() => handleSelectSlide(item.index)}
                  className={`flex w-full flex-col gap-1 rounded-lg border px-3 py-2 text-left text-xs transition ${
                    item.index === currentSlideIndex
                      ? "border-sky-400 bg-slate-800 text-slate-100"
                      : "border-slate-800 bg-slate-900 text-slate-400 hover:border-slate-700 hover:text-slate-200"
                  }`}
                >
                  <span className="font-semibold text-[11px] text-slate-200">
                    {item.index + 1}. {item.label}
                  </span>
                  <span className="text-[10px] uppercase tracking-wide text-slate-500">
                    {item.subtitle}
                  </span>
                </button>
              ))}
            </div>
          </aside>
          <div className="flex-1 overflow-hidden bg-slate-950">
            <div className="relative mx-auto h-full max-w-5xl">
              {/* Aspect ratio container for 16:9 slide */}
              <div className="ppt-preview-light absolute inset-4 rounded-2xl bg-white shadow-[0_20px_60px_rgba(0,0,0,0.45)]">
                {renderSlideContent()}
              </div>
            </div>
          </div>
        </div>

        {/* Navigation Footer */}
        <div className="flex items-center justify-between border-t px-6 py-4">
          <Button
            variant="outline"
            onClick={handlePrevious}
            disabled={currentSlideIndex === 0}
          >
            <ChevronLeft className="mr-2 h-4 w-4" />
            Previous
          </Button>

          <div className="text-xs text-slate-500">
            {slideNavItems[currentSlideIndex]?.label || `Slide ${currentSlideIndex + 1}`}
          </div>

          <Button
            variant="outline"
            onClick={handleNext}
            disabled={currentSlideIndex === totalSlides - 1}
          >
            Next
            <ChevronRight className="ml-2 h-4 w-4" />
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

// Helper function to convert markdown to HTML (basic implementation)
function renderMarkdownToHTML(markdown: string): string {
  let html = markdown

  // Bold: **text** or __text__
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
  html = html.replace(/__(.+?)__/g, "<strong>$1</strong>")

  // Italic: *text* or _text_
  html = html.replace(/\*(.+?)\*/g, "<em>$1</em>")
  html = html.replace(/_(.+?)_/g, "<em>$1</em>")

  // Bullet lists
  html = html.replace(/^[-*+] (.+)$/gm, "<li>$1</li>")
  // Wrap consecutive <li> tags in <ul>
  const lines = html.split("\n")
  const processedLines: string[] = []
  let inList = false
  for (const line of lines) {
    if (line.includes("<li>")) {
      if (!inList) {
        processedLines.push("<ul>")
        inList = true
      }
      processedLines.push(line)
    } else {
      if (inList) {
        processedLines.push("</ul>")
        inList = false
      }
      processedLines.push(line)
    }
  }
  if (inList) processedLines.push("</ul>")
  html = processedLines.join("\n")

  // Paragraphs
  html = html.split("\n\n").map(p => {
    if (p.startsWith("<ul>") || p.startsWith("<li>")) return p
    return `<p>${p}</p>`
  }).join("\n")

  return html
}
