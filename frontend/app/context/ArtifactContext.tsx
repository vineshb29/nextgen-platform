"use client"

import React, { createContext, useContext, useMemo, useState } from "react"

export type SlidePreviewItem = {
  index: number
  url: string
}

export type SlidesArtifactContent = {
  deckSpec: any
  plan?: any
  previewSlides: SlidePreviewItem[]
  previewHtml?: string
  pptxDownloadUrl?: string
  outlineSnapshot?: {
    id: string
    createdAt: string
    slides: any[]
  }
  suggestions?: Array<{
    slide_index: number
    field: "title" | "subtitle" | "paragraphs" | "bullets"
    action: "replace" | "append"
    value: any
    rationale?: string
  }>
}

export type Artifact = {
  kind: "slides" | "none"
  status: "idle" | "streaming" | "ready" | "error"
  content: SlidesArtifactContent | null
}

type ArtifactContextValue = {
  artifact: Artifact
  setArtifact: (artifact: Artifact) => void
  updateArtifactContent: (content: Partial<SlidesArtifactContent>) => void
  closeArtifact: () => void
}

const defaultArtifact: Artifact = {
  kind: "none",
  status: "idle",
  content: null,
}

const ArtifactContext = createContext<ArtifactContextValue | undefined>(
  undefined,
)

export function ArtifactProvider({ children }: { children: React.ReactNode }) {
  const [artifact, setArtifactState] = useState<Artifact>(defaultArtifact)

  const setArtifact = (next: Artifact) => {
    setArtifactState(next)
  }

  const updateArtifactContent = (content: Partial<SlidesArtifactContent>) => {
    setArtifactState((prev) => {
      if (prev.kind !== "slides" || !prev.content) return prev
      return {
        ...prev,
        content: {
          ...prev.content,
          ...content,
        },
      }
    })
  }

  const closeArtifact = () => {
    setArtifactState(defaultArtifact)
  }

  const value = useMemo(
    () => ({ artifact, setArtifact, updateArtifactContent, closeArtifact }),
    [artifact],
  )

  return (
    <ArtifactContext.Provider value={value}>
      {children}
    </ArtifactContext.Provider>
  )
}

export function useArtifact() {
  const ctx = useContext(ArtifactContext)
  if (!ctx) throw new Error("useArtifact must be used within ArtifactProvider")
  return ctx
}
