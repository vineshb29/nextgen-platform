"use client"

import { useState } from "react"
import { Button } from "@/components/ui/button"
import { ChevronLeft, ChevronRight, Presentation } from "lucide-react"

export interface SlideData {
    type: "cover" | "content" | "agenda" | "timeline" | "cards" | "two_column" | "closing"
    title: string
    subtitle?: string
    content?: string
    bullets?: string[]
}

interface SlidePreviewWidgetProps {
    slides: SlideData[]
    currentSlideIndex: number
    onSlideChange: (index: number) => void
    isLoading?: boolean
}

/**
 * SlidePreviewWidget - Renders slide data as HTML with Company styling
 * This shows a live preview of what the PPTX will look like
 */
export function SlidePreviewWidget({
    slides,
    currentSlideIndex,
    onSlideChange,
    isLoading = false,
}: SlidePreviewWidgetProps) {
    console.log("[SlidePreviewWidget] Rendering", { slideCount: slides.length, currentSlideIndex })

    const currentSlide = slides[currentSlideIndex]

    const goToPrevious = () => {
        if (currentSlideIndex > 0) {
            console.log("[SlidePreviewWidget] Going to previous slide:", currentSlideIndex - 1)
            onSlideChange(currentSlideIndex - 1)
        }
    }

    const goToNext = () => {
        if (currentSlideIndex < slides.length - 1) {
            console.log("[SlidePreviewWidget] Going to next slide:", currentSlideIndex + 1)
            onSlideChange(currentSlideIndex + 1)
        }
    }

    if (slides.length === 0) {
        return (
            <div className="aspect-video bg-gray-100 dark:bg-gray-800 rounded-lg flex items-center justify-center border-2 border-dashed border-gray-300 dark:border-gray-600">
                <div className="text-center text-gray-500 dark:text-gray-400">
                    <Presentation className="h-12 w-12 mx-auto mb-2 opacity-50" />
                    <p>{isLoading ? "Generating slides..." : "No slides yet"}</p>
                </div>
            </div>
        )
    }

    return (
        <div className="space-y-4">
            {/* Slide Preview - 16:9 aspect ratio */}
            <div className="relative">
                <div
                    className="ppt-preview-light aspect-video bg-white rounded-lg shadow-lg overflow-hidden border border-gray-200"
                    style={{ fontFamily: "Arial, sans-serif" }}
                >
                    {currentSlide?.type === "cover" || currentSlide?.type === "closing" ? (
                        // Cover/Closing slide - dark blue background
                        <div className="h-full w-full bg-[#1b2a4a] p-6 flex flex-col justify-between relative">
                            {/* Company Logo placeholder */}
                            <div className="absolute top-4 right-4 flex items-center gap-2">
                                <div className="flex gap-1">
                                    <div className="w-3 h-3 bg-gray-500"></div>
                                    <div className="w-3 h-3 bg-green-500"></div>
                                    <div className="w-3 h-3 bg-cyan-500"></div>
                                </div>
                                <span className="text-white font-bold text-lg">Company</span>
                            </div>

                            {/* Title in green box */}
                            <div className={`flex-1 flex items-center justify-end pr-8 ${currentSlide?.type === "closing" ? "items-end pb-8" : ""}`}>
                                <div className="bg-[#3f8f5a] text-white px-6 py-4 max-w-md">
                                    <h1 className="text-2xl font-light italic">{currentSlide.title}</h1>
                                    {currentSlide.subtitle && (
                                        <p className="text-sm mt-2 opacity-90">{currentSlide.subtitle}</p>
                                    )}
                                </div>
                            </div>

                            {/* Tagline */}
                            <div className="text-white">
                                <p className="text-sm font-bold">YOUR TRUSTED ADVISOR</p>
                                <p className="text-xs text-cyan-400">RESEARCH | REVIEW | DRAFTING</p>
                            </div>
                        </div>
                    ) : (
                        // Content slide - white background
                        <div className="h-full w-full bg-white p-6 flex flex-col relative">
                            {/* Company Logo */}
                            <div className="absolute top-4 right-4 flex items-center gap-2">
                                <div className="flex gap-1">
                                    <div className="w-2 h-2 bg-gray-400"></div>
                                    <div className="w-2 h-2 bg-green-500"></div>
                                    <div className="w-2 h-2 bg-cyan-500"></div>
                                </div>
                                <span className="text-gray-800 font-bold text-sm">Company</span>
                            </div>

                            {/* Title */}
                            <h2 className="text-xl font-bold text-gray-800 mb-4 pr-20">
                                {currentSlide?.title || "Slide Title"}
                            </h2>

                            {/* Content */}
                            {currentSlide?.content && (
                                <p className="text-sm text-gray-600 mb-4">{currentSlide.content}</p>
                            )}

                            {/* Bullets */}
                            {currentSlide?.bullets && currentSlide.bullets.length > 0 && (
                                <ul className="space-y-2 flex-1">
                                    {currentSlide.bullets.map((bullet, i) => (
                                        <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
                                            <span className="text-cyan-500 mt-1">•</span>
                                            <span>{bullet}</span>
                                        </li>
                                    ))}
                                </ul>
                            )}

                            {/* Footer */}
                            <div className="mt-auto pt-4 text-xs text-gray-400">
                                Company | {currentSlideIndex + 1}
                            </div>

                            {/* Pixelated design placeholder */}
                            <div className="absolute bottom-4 right-4 opacity-20">
                                <div className="grid grid-cols-4 gap-0.5">
                                    {[...Array(12)].map((_, i) => (
                                        <div key={i} className="w-2 h-2 bg-gray-300"></div>
                                    ))}
                                </div>
                            </div>
                        </div>
                    )}
                </div>

                {/* Navigation arrows */}
                <Button
                    variant="ghost"
                    size="icon"
                    className="absolute left-2 top-1/2 -translate-y-1/2 bg-white/80 hover:bg-white shadow"
                    onClick={goToPrevious}
                    disabled={currentSlideIndex === 0}
                >
                    <ChevronLeft className="h-6 w-6" />
                </Button>
                <Button
                    variant="ghost"
                    size="icon"
                    className="absolute right-2 top-1/2 -translate-y-1/2 bg-white/80 hover:bg-white shadow"
                    onClick={goToNext}
                    disabled={currentSlideIndex === slides.length - 1}
                >
                    <ChevronRight className="h-6 w-6" />
                </Button>
            </div>

            {/* Slide indicators */}
            <div className="flex justify-center gap-2">
                {slides.map((_, index) => (
                    <button
                        key={index}
                        className={`w-2 h-2 rounded-full transition-colors ${index === currentSlideIndex
                            ? "bg-cyan-500"
                            : "bg-gray-300 hover:bg-gray-400"
                            }`}
                        onClick={() => {
                            console.log("[SlidePreviewWidget] Clicking slide indicator:", index)
                            onSlideChange(index)
                        }}
                    />
                ))}
            </div>

            {/* Slide counter */}
            <p className="text-center text-sm text-gray-500">
                Slide {currentSlideIndex + 1} of {slides.length}
            </p>
        </div>
    )
}
