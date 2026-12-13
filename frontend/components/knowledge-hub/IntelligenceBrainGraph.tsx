import { FileText, Brain, HelpCircle, RefreshCw } from "lucide-react"
import { useState } from "react"

import { DomainNode } from "./DomainNode"
import type { KnowledgeHubDocument } from "./types"

type IntelligenceBrainGraphProps = {
  activeDocument?: KnowledgeHubDocument
  onSelectDomain?: (domain: string) => void
  activeDomain?: string
}

const filamentPaths = [
  "M155 222 C210 120 335 105 420 178 C512 98 648 125 703 238",
  "M142 280 C248 242 300 340 390 285 C486 220 560 330 713 285",
  "M174 360 C250 438 334 377 410 424 C496 478 620 438 682 356",
  "M235 185 C262 266 215 330 288 390",
  "M566 175 C536 262 604 325 525 394",
  "M312 138 C360 218 360 312 310 398",
  "M486 142 C440 223 454 318 502 402",
]

const microNodes = [
  { id: "concept-exemption", label: "Participation Exemption", x: 186, y: 238 },
  { id: "concept-holdings", label: "Qualifying Holdings", x: 234, y: 188 },
  { id: "concept-subsidiaries", label: "Qualifying Subsidiaries", x: 282, y: 256 },
  { id: "concept-dividends", label: "Dividends & Payouts", x: 333, y: 158 },
  { id: "concept-capgains", label: "Capital Gains", x: 380, y: 214 },
  { id: "concept-rules", label: "Dutch CIT rules", x: 430, y: 182 },
  { id: "concept-residence", label: "Tax Residence", x: 487, y: 244 },
  { id: "concept-eu-parent", label: "EU Parent-Subsidiary", x: 546, y: 170 },
  { id: "concept-withholding", label: "Dividend Withholding", x: 604, y: 230 },
  { id: "concept-compliance", label: "Compliance Filings", x: 662, y: 286 },
  { id: "concept-substance", label: "Substance Requirements", x: 590, y: 358 },
  { id: "concept-anti-abuse", label: "Anti-Abuse Measures", x: 508, y: 402 },
  { id: "concept-cross-border", label: "Cross-border Tax", x: 442, y: 346 },
  { id: "concept-ruling", label: "APA/ATR Rulings", x: 366, y: 426 },
  { id: "concept-customs", label: "Customs Valuation", x: 306, y: 366 },
  { id: "concept-origin", label: "Rules of Origin", x: 228, y: 332 },
  { id: "concept-esg-reporting", label: "CSRD Disclosure", x: 174, y: 300 },
  { id: "concept-audit", label: "Audit Readiness", x: 402, y: 284 },
]

const domains = [
  { label: "Legal", x: 178, y: 132 },
  { label: "Finance", x: 632, y: 132 },
  { label: "Consulting", x: 142, y: 456 },
  { label: "Compliance", x: 646, y: 456 },
  { label: "Corp. Gov.", x: 408, y: 506 },
]

export function IntelligenceBrainGraph({
  activeDocument,
  onSelectDomain,
  activeDomain = "TAX",
}: IntelligenceBrainGraphProps) {
  const documentTitle = activeDocument?.filename || "No document selected"
  const [hoveredNode, setHoveredNode] = useState<string | null>(null)

  const handleDomainClick = (label: string) => {
    if (onSelectDomain) {
      onSelectDomain(label)
    }
  }

  return (
    <section
      aria-labelledby="knowledge-graph-title"
      className="relative flex flex-col overflow-hidden rounded-3xl border border-slate-200 bg-[#0f172a] p-6 shadow-lg text-white"
    >
      {/* Background Tech Grid Grid */}
      <div className="absolute inset-0 bg-[linear-gradient(rgba(244,244,255,0.02)_1px,transparent_1px),linear-gradient(90deg,rgba(244,244,255,0.02)_1px,transparent_1px)] bg-[size:32px_32px] opacity-60" aria-hidden="true" />
      
      <div className="relative flex items-start justify-between gap-4 px-2">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.25em] text-cyan-400">Institutional Brain Graph</p>
          <h2 id="knowledge-graph-title" className="mt-1 text-xl font-semibold text-white tracking-tight">
            Inter-Concept Neural Map
          </h2>
          <p className="text-xs text-slate-400 mt-1">Hover nodes to reveal underlying compliance rules & concept metrics.</p>
        </div>
        
        <div className="flex flex-col items-end gap-1.5">
          <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-[10px] font-bold uppercase tracking-[0.16em] text-sky-300">
            {activeDomain} Focus Active
          </span>
          {hoveredNode && (
            <span className="text-[10px] text-amber-300 font-medium tracking-wide">
              Selected: {hoveredNode}
            </span>
          )}
        </div>
      </div>

      <div className="relative mt-4 flex-1 flex flex-col justify-center items-center">
        <svg
          viewBox="0 0 820 560"
          className="relative h-[380px] w-full md:h-[440px]"
          role="img"
          aria-label="Knowledge graph displaying dynamic domain nodes and extracted text concepts connected to the selected document."
        >
          <defs>
            <filter id="kh-glow">
              <feGaussianBlur stdDeviation="3.5" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
            <linearGradient id="kh-cyan-line" x1="0" x2="1">
              <stop offset="0%" stopColor="#24d9ff" stopOpacity="0.05" />
              <stop offset="48%" stopColor="#24d9ff" stopOpacity="0.52" />
              <stop offset="100%" stopColor="#d9a441" stopOpacity="0.26" />
            </linearGradient>
          </defs>

          {/* Outer Ring boundary */}
          <path
            d="M118 282 C105 160 214 72 334 100 C408 42 532 64 598 130 C712 147 769 245 718 346 C727 446 626 502 515 462 C436 525 307 506 260 432 C162 426 92 366 118 282 Z"
            fill="rgba(3,18,31,0.25)"
            stroke="rgba(36,217,255,0.15)"
            strokeWidth="1.5"
          />
          <path
            d="M178 272 C180 186 255 132 337 149 C383 116 462 121 501 164 C580 162 646 230 632 309 C647 382 571 425 497 397 C440 444 350 436 321 379 C240 387 173 342 178 272 Z"
            fill="none"
            stroke="rgba(36,217,255,0.1)"
            strokeWidth="1"
          />

          {/* Filament Connections */}
          {filamentPaths.map((path, idx) => (
            <path
              key={idx}
              d={path}
              fill="none"
              stroke="url(#kh-cyan-line)"
              strokeWidth="1.15"
              strokeLinecap="round"
              className="motion-safe:[stroke-dasharray:12_18] motion-safe:[animation:kh-dash_12s_linear_infinite]"
            />
          ))}

          {/* Core active lines to main nodes */}
          <line x1="410" y1="292" x2="410" y2="130" stroke="#f59e0b" strokeOpacity="0.55" strokeWidth="1.5" />
          {domains.map((domain) => (
            <line
              key={domain.label}
              x1="410"
              y1="292"
              x2={domain.x}
              y2={domain.y}
              stroke="#06b6d4"
              strokeOpacity="0.25"
              strokeWidth="1"
            />
          ))}
          <line x1="410" y1="292" x2="410" y2="452" stroke="#f59e0b" strokeOpacity="0.7" strokeWidth="1.8" />

          {/* Interactive Concept/Micro Nodes */}
          {microNodes.map((node) => (
            <g
              key={node.id}
              className="cursor-pointer"
              onMouseEnter={() => setHoveredNode(node.label)}
              onMouseLeave={() => setHoveredNode(null)}
            >
              <circle
                cx={node.x}
                cy={node.y}
                r={hoveredNode === node.label ? "7" : "4"}
                fill={hoveredNode === node.label ? "#fbbf24" : "#24d9ff"}
                opacity={hoveredNode === node.label ? "1" : "0.7"}
                className="transition-all duration-200"
              />
              {hoveredNode === node.label && (
                <g>
                  <rect
                    x={node.x - 70}
                    y={node.y - 32}
                    width="140"
                    height="20"
                    rx="4"
                    fill="#1e293b"
                    stroke="#fbbf24"
                    strokeWidth="1"
                  />
                  <text
                    x={node.x}
                    y={node.y - 18}
                    fill="#ffffff"
                    fontSize="9"
                    fontWeight="600"
                    textAnchor="middle"
                  >
                    {node.label}
                  </text>
                </g>
              )}
            </g>
          ))}

          {/* Central Domain Nodes */}
          <g className="cursor-pointer" onClick={() => handleDomainClick("TAX")}>
            <DomainNode label="TAX" x={410} y={292} active={activeDomain === "TAX"} />
          </g>
          
          {domains.map((domain) => (
            <g key={domain.label} className="cursor-pointer" onClick={() => handleDomainClick(domain.label)}>
              <DomainNode label={domain.label} x={domain.x} y={domain.y} active={activeDomain === domain.label} />
            </g>
          ))}

          {/* Selected Document node floating at the bottom */}
          <g
            transform="translate(410 452)"
            className="motion-safe:[animation:kh-float_7s_ease-in-out_infinite] cursor-pointer"
            onClick={() => setHoveredNode(documentTitle)}
          >
            <rect
              x="-80"
              y="-30"
              width="160"
              height="60"
              rx="12"
              fill="rgba(30,41,59,0.9)"
              stroke="#fbbf24"
              strokeOpacity="0.8"
              strokeWidth="1.5"
            />
            <FileText x="-62" y="-12" width="22" height="22" className="text-amber-400" />
            <text x="-24" y="-2" fill="#fbbf24" fontSize="11" fontWeight="700">
              Active Document
            </text>
            <text x="-24" y="14" fill="#e2e8f0" fontSize="9" fontWeight="500">
              {documentTitle.length > 24 ? `${documentTitle.slice(0, 21)}...` : documentTitle}
            </text>
          </g>
        </svg>

        {/* Legend Surface */}
        <div className="absolute bottom-2 left-2 right-2 flex flex-wrap justify-between items-center gap-3 rounded-2xl border border-slate-700 bg-slate-800/80 p-3 backdrop-blur text-xs">
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            <span className="flex items-center gap-2">
              <span className="h-3 w-3 rounded bg-[#fbbf24] border border-[#f59e0b]" />
              <span className="text-slate-300">Document Node</span>
            </span>
            <span className="flex items-center gap-2">
              <span className="relative flex h-3 w-3 items-center justify-center rounded-full bg-cyan-500">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-cyan-400 opacity-75" />
              </span>
              <span className="text-slate-300">Domain Node</span>
            </span>
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[#24d9ff]" />
              <span className="text-slate-300">Concept Node</span>
            </span>
            <span className="flex items-center gap-2">
              <span className="h-[2px] w-5 bg-gradient-to-r from-cyan-400 to-amber-400" />
              <span className="text-slate-300">Neural Connectors</span>
            </span>
          </div>
          
          <div className="text-[10px] text-slate-400 font-mono">
            Grounding Confidence: 94%
          </div>
        </div>
      </div>
    </section>
  )
}

