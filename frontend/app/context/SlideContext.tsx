"use client"
import React, { createContext, useContext, useState } from "react"

export type SlidePlanItem = {
  index: number
  type: string
  title: string
  subtitle?: string
  description?: string
  content?: {
    paragraphs?: string[]
    bullets?: string[]
  }
  data_hints?: Record<string, any>
}

interface SlideContextType {
  slides: SlidePlanItem[]
  setSlides: (slides: SlidePlanItem[]) => void
  updateSlide: (index: number, updated: Partial<SlidePlanItem>) => void
}

const SlideContext = createContext<SlideContextType | undefined>(undefined)

export function SlideProvider({ children }: { children: React.ReactNode }) {
  const [slides, setSlides] = useState<SlidePlanItem[]>([])

  const updateSlide = (index: number, updated: Partial<SlidePlanItem>) => {
    setSlides((prev) =>
      prev.map((s) => (s.index === index ? { ...s, ...updated } : s)),
    )
  }

  return (
    <SlideContext.Provider value={{ slides, setSlides, updateSlide }}>
      {children}
    </SlideContext.Provider>
  )
}

export function useSlides() {
  const ctx = useContext(SlideContext)
  if (!ctx) throw new Error("useSlides must be used within a SlideProvider")
  return ctx
}
