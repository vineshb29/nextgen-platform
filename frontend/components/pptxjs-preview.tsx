"use client"

import { useEffect, useMemo, useRef, useState } from "react"

type Props = {
  pptxUrl: string
}

declare global {
  interface Window {
    $?: any
    jQuery?: any
  }
}

const SCRIPT_URLS = [
  "/vendor/pptxjs/jquery.min.js",
  "/vendor/pptxjs/jszip.min.js",
  "/vendor/pptxjs/filereader.js",
  "/vendor/pptxjs/d3.min.js",
  "/vendor/pptxjs/nv.d3.min.js",
  "/vendor/pptxjs/dingbat.js",
  "/vendor/pptxjs/pptxjs.js",
  "/vendor/pptxjs/divs2slides.js",
]

const CSS_URLS = [
  "/vendor/pptxjs/pptxjs.css",
  "/vendor/pptxjs/nv.d3.min.css",
]

function loadScript(src: string) {
  return new Promise<void>((resolve, reject) => {
    const existing = document.querySelector(`script[src="${src}"]`)
    if (existing) {
      if ((existing as HTMLScriptElement).dataset.loaded === "true") {
        resolve()
        return
      }
      existing.addEventListener("load", () => resolve())
      existing.addEventListener("error", () =>
        reject(new Error(`Failed to load script: ${src}`)),
      )
      return
    }
    const script = document.createElement("script")
    script.src = src
    script.async = false
    script.onload = () => {
      script.dataset.loaded = "true"
      resolve()
    }
    script.onerror = () =>
      reject(new Error(`Failed to load script: ${src}`))
    document.body.appendChild(script)
  })
}

function loadCss(href: string) {
  return new Promise<void>((resolve, reject) => {
    const existing = document.querySelector(`link[href="${href}"]`)
    if (existing) {
      resolve()
      return
    }
    const link = document.createElement("link")
    link.rel = "stylesheet"
    link.href = href
    link.onload = () => resolve()
    link.onerror = () => reject(new Error(`Failed to load CSS: ${href}`))
    document.head.appendChild(link)
  })
}

export function PptxJsPreview({ pptxUrl }: Props) {
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState<string>("Loading preview assets...")
  const viewportRef = useRef<HTMLDivElement | null>(null)
  const containerRef = useRef<HTMLDivElement | null>(null)
  const containerId = useMemo(
    () => `pptx-preview-${Math.random().toString(16).slice(2)}`,
    [],
  )

  useEffect(() => {
    let cancelled = false

    async function init() {
      try {
        await Promise.all(CSS_URLS.map(loadCss))
        for (const src of SCRIPT_URLS) {
          await loadScript(src)
          if (src.includes("jquery.min.js")) {
            if (window.$ && !window.jQuery) {
              window.jQuery = window.$
            } else if (window.jQuery && !window.$) {
              window.$ = window.jQuery
            }
          }
        }
        if (cancelled) return
        setReady(true)
        setStatus("Rendering slides...")
      } catch (err: any) {
        if (cancelled) return
        setError(err?.message || "Failed to load PPTX preview assets.")
      }
    }

    init()
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!ready || !containerRef.current || !pptxUrl) return
    const container = containerRef.current
    container.innerHTML = ""
    const $ = window.$ || (window as any).jQuery
    if (!$ || !$(container).pptxToHtml) {
      setError("PPTXjs is not available. Check vendor assets.")
      return
    }
    try {
      $(container).pptxToHtml({
        pptxFileUrl: pptxUrl,
        slideMode: true,
        slideModeConfig: {
          first: 1,
          nav: false,
          showPlay: false,
        },
      })
      const timeout = setTimeout(() => {
        if (!container.firstElementChild) {
          setError(
            "PPTX preview did not render. Try rebuilding the preview or exporting PPTX.",
          )
        } else {
          setStatus("")
        }
      }, 3500)

      // Scale the rendered slide to fit within the viewport container
      const applyScale = () => {
        const viewport = viewportRef.current
        if (!viewport) return
        const maxW = viewport.clientWidth - 16
        const maxH = viewport.clientHeight - 16
        if (maxW <= 0 || maxH <= 0) return

        // Find the first rendered slide element
        const slideEl = container.querySelector<HTMLElement>(
          ".slide, .pptx-slide, .pptxjs-slide, [class*='slide']"
        ) || container.firstElementChild as HTMLElement | null
        if (!slideEl) return

        const w = slideEl.scrollWidth || slideEl.offsetWidth || 960
        const h = slideEl.scrollHeight || slideEl.offsetHeight || 540
        const scale = Math.min(maxW / w, maxH / h, 1)

        // Apply transform-based scaling on the container itself
        container.style.transformOrigin = "top left"
        container.style.transform = `scale(${scale})`
        container.style.width = `${w}px`
        container.style.height = `${h}px`

        // Size the viewport wrapper to match the scaled dimensions
        viewport.style.width = "100%"
        viewport.style.height = `${h * scale + 16}px`
      }

      // Multiple passes to catch late PPTXjs rendering
      const t1 = setTimeout(applyScale, 600)
      const t2 = setTimeout(applyScale, 1500)
      const t3 = setTimeout(applyScale, 3000)
      const ro = new ResizeObserver(() => applyScale())
      if (viewportRef.current) ro.observe(viewportRef.current)

      return () => {
        clearTimeout(timeout)
        clearTimeout(t1)
        clearTimeout(t2)
        clearTimeout(t3)
        ro.disconnect()
      }
    } catch (err: any) {
      setError(err?.message || "Failed to render PPTX preview.")
    }
  }, [ready, pptxUrl])

  if (error) {
    return (
      <div className="rounded-xl border border-dashed bg-slate-50 p-4 text-xs text-slate-600">
        {error}
      </div>
    )
  }

  return (
    <div
      ref={viewportRef}
      className="relative w-full overflow-hidden rounded-xl border bg-white"
      style={{ minHeight: 200, maxHeight: 420 }}
    >
      {status ? (
        <div className="absolute inset-0 flex items-center justify-center text-xs text-slate-500">
          {status}
        </div>
      ) : null}
      <div
        id={containerId}
        ref={containerRef}
        className="pptxjs-preview"
      />
    </div>
  )
}
