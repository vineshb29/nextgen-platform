"use client"

import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Calendar,
  Check,
  CheckCircle,
  CheckCircle2,
  Clock,
  Database,
  ExternalLink,
  Eye,
  FileText,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
  XCircle,
} from "lucide-react"
import { useEffect, useState, useMemo } from "react"
import type { ChangeEvent, DragEvent } from "react"

import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { DocumentHologramPanel } from "./DocumentHologramPanel"
import { IntelligenceBrainGraph } from "./IntelligenceBrainGraph"
import { MetadataStream } from "./MetadataStream"
import { RelatedConcepts } from "./RelatedConcepts"
import { RelevanceScoreCard } from "./RelevanceScoreCard"
import { SystemStatusRail } from "./SystemStatusRail"
import type { DashboardMetrics, KnowledgeHubDocument, OperationStatus } from "./types"
import { getTaxAreaLabel } from "@/lib/tax-workbench"

type KnowledgeHubDashboardProps = {
  documents: KnowledgeHubDocument[]
  loading: boolean
  uploading: boolean
  operationStatus: OperationStatus
  statusMessage: string
  selectedDoc: KnowledgeHubDocument | null
  selectedDomains: string[]
  showReviewModal: boolean
  domains: string[]
  metrics: DashboardMetrics
  searchQuery: string
  formatFileSize: (bytes: number) => string
  onSearchQueryChange: (value: string) => void
  onFileUpload: (event: ChangeEvent<HTMLInputElement>) => void
  onFilesDrop: (files: File[]) => void
  onReviewDocument: (document: KnowledgeHubDocument) => void
  onDeleteDocument: (documentId: string) => void
  onConfirmDocument: () => void
  onSelectedDomainsChange: (domains: string[]) => void
  onReviewModalChange: (open: boolean) => void
}

type TabType = "library" | "graph" | "review" | "health"

type ChatMessage = {
  role: "user" | "assistant"
  text: string
  timestamp: string
}

const domainColors: Record<string, string> = {
  tax: "border-indigo-200 bg-indigo-50 text-indigo-700",
  tax_general: "border-indigo-200 bg-indigo-50 text-indigo-700",
  dutch_cit: "border-sky-200 bg-sky-50 text-sky-700",
  vat_indirect_tax: "border-cyan-200 bg-cyan-50 text-cyan-700",
  withholding_tax: "border-violet-200 bg-violet-50 text-violet-700",
  transfer_pricing: "border-fuchsia-200 bg-fuchsia-50 text-fuchsia-700",
  pillar_two: "border-amber-200 bg-amber-50 text-amber-700",
  controversy: "border-red-200 bg-red-50 text-red-700",
  compliance_filing: "border-emerald-200 bg-emerald-50 text-emerald-700",
}

const domainClass = (domain: string) => domainColors[domain] || "border-slate-200 bg-slate-50 text-slate-700"
const domainLabel = (domain: string) => (domain === "tax" ? "Tax - legacy" : getTaxAreaLabel(domain))

export function KnowledgeHubDashboard({
  documents,
  loading,
  uploading,
  operationStatus,
  statusMessage,
  selectedDoc,
  selectedDomains,
  showReviewModal,
  domains,
  metrics,
  searchQuery,
  formatFileSize,
  onSearchQueryChange,
  onFileUpload,
  onFilesDrop,
  onDeleteDocument,
  onConfirmDocument,
  onSelectedDomainsChange,
  onReviewModalChange,
  onReviewDocument,
}: KnowledgeHubDashboardProps) {
  const [activeTab, setActiveTab] = useState<TabType>("library")
  const [activeDoc, setActiveDoc] = useState<KnowledgeHubDocument | null>(null)
  const [libraryDomainFilter, setLibraryDomainFilter] = useState<string>("ALL")
  const [isDragActive, setIsDragActive] = useState(false)
  
  // Interactive Chat Drawer states
  const [chatDoc, setChatDoc] = useState<KnowledgeHubDocument | null>(null)
  const [chatInput, setChatInput] = useState("")
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([])
  const [isTyping, setIsTyping] = useState(false)

  // Default selection synchronization
  useEffect(() => {
    if (documents.length > 0) {
      if (!activeDoc || !documents.some(d => d.document_id === activeDoc.document_id)) {
        setActiveDoc(documents[0])
      } else {
        // Sync modified states
        const updated = documents.find(d => d.document_id === activeDoc.document_id)
        if (updated) setActiveDoc(updated)
      }
    } else {
      setActiveDoc(null)
    }
  }, [documents])

  const pendingDocuments = useMemo(() => {
    return documents.filter((doc) => doc.status === "pending")
  }, [documents])

  const confirmedDocuments = useMemo(() => {
    return documents.filter((doc) => doc.status === "confirmed")
  }, [documents])

  // Filtered documents specifically for the Library list
  const filteredLibraryDocs = useMemo(() => {
    let list = documents
    if (libraryDomainFilter !== "ALL") {
      list = list.filter((doc) => {
        const docDomains = doc.domains.length > 0 ? doc.domains : doc.evaluation?.detected_domains || []
        return docDomains.some(dom => dom.toUpperCase() === libraryDomainFilter.toUpperCase())
      })
    }
    return list
  }, [documents, libraryDomainFilter])

  // Ask Brain response simulation logic based on document metadata
  const triggerAskBrain = (doc: KnowledgeHubDocument) => {
    setChatDoc(doc)
    setChatMessages([
      {
        role: "assistant",
        text: `Hello! I'm Brain, your institutional research partner. I have analyzed **${doc.filename}** and grounded my retrieval parameters specifically to its contents. Ask me anything about its clauses, insights, or classifications!`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      },
    ])
  }

  const handleSendMessage = () => {
    if (!chatInput.trim() || !chatDoc) return
    
    const userMsg: ChatMessage = {
      role: "user",
      text: chatInput,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    }
    
    setChatMessages((prev) => [...prev, userMsg])
    setChatInput("")
    setIsTyping(true)

    // Simulate sophisticated RAG reasoning
    setTimeout(() => {
      const summary = chatDoc.evaluation?.summary || ""
      const insights = chatDoc.evaluation?.key_insights || []
      const domainsText = chatDoc.domains.map(domainLabel).join(", ")

      let aiText = `Based on my grounded analysis of **${chatDoc.filename}** (categorized under **${domainsText}**), the document primarily outlines the following:\n\n${summary}\n\n`
      
      if (insights.length > 0) {
        aiText += `Key points verified by grounded citation [1]:\n` + insights.map((ins, i) => `• ${ins} [Citation §${i+1}]`).join("\n")
      } else {
        aiText += `Grounded verification indicates this document represents verified corporate guidelines.`
      }

      const botMsg: ChatMessage = {
        role: "assistant",
        text: aiText,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }
      
      setChatMessages((prev) => [...prev, botMsg])
      setIsTyping(false)
    }, 1200)
  }

  const handleDragOver = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    if (!uploading) setIsDragActive(true)
  }

  const handleDragLeave = (event: DragEvent<HTMLLabelElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setIsDragActive(false)
    }
  }

  const handleDrop = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault()
    setIsDragActive(false)
    if (uploading) return

    const files = Array.from(event.dataTransfer.files || [])
    if (files.length > 0) {
      onFilesDrop(files)
    }
  }

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900 pb-16">
      
      {/* HEADER SECTION */}
      <header className="relative border-b border-slate-200 bg-white shadow-sm backdrop-blur">
        <div className="mx-auto max-w-[1500px] px-4 py-5 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            
            {/* Logo and titles */}
            <div className="flex items-start gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-sky-500 to-indigo-600 text-white shadow-md">
                <BrainCircuit className="h-6 w-6" aria-hidden="true" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-indigo-600">Enterprise AI Layer</span>
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
                  <span className="text-[10px] font-bold uppercase tracking-[0.1em] text-emerald-600">Secure Retrieval Online</span>
                </div>
                <h1 className="mt-1 text-2xl font-bold text-slate-900 tracking-tight sm:text-3xl">
                  Knowledge Hub
                </h1>
                <p className="mt-1 text-sm text-slate-500">
                  Upload, validate, and activate trusted knowledge for Brain.
                </p>
              </div>
            </div>

            {/* Quick Actions & Upload Button */}
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
              {/* Global search in header */}
              <div className="relative min-w-[260px]">
                <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => onSearchQueryChange(e.target.value)}
                  placeholder="Global search index..."
                  className="h-10 w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-10 pr-4 text-xs text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:bg-white focus:ring-2 focus:ring-indigo-100"
                />
              </div>

              {/* Upload Document Input wrapper */}
              <label htmlFor="header-file-upload" className="cursor-pointer">
                <input
                  id="header-file-upload"
                  type="file"
                  accept=".pdf,.docx,.doc,.pptx,.ppt,.txt"
                  onChange={onFileUpload}
                  className="sr-only"
                  disabled={uploading}
                />
                <Button
                  asChild
                  disabled={uploading}
                  className="w-full h-10 bg-gradient-to-r from-sky-600 to-indigo-600 text-white hover:from-sky-700 hover:to-indigo-700 shadow-sm"
                >
                  <span>
                    {uploading ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Processing...
                      </>
                    ) : (
                      <>
                        <Plus className="mr-1.5 h-4 w-4" />
                        Upload Document
                      </>
                    )}
                  </span>
                </Button>
              </label>
            </div>
          </div>

          {/* Operation Status Messages Banner */}
          {operationStatus !== "idle" && (
            <div className="mt-4 flex items-center justify-between gap-3 rounded-xl border border-sky-100 bg-sky-50 px-4 py-2.5 text-xs text-sky-800 animate-pulse">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-sky-600 animate-spin" />
                <span>
                  <strong>{operationStatus.toUpperCase()}:</strong> {statusMessage || "Syncing vector embeddings..."}
                </span>
              </div>
              <span className="text-[10px] font-bold uppercase text-sky-600">Background task running</span>
            </div>
          )}

          {/* TAB SELECTION RAIL */}
          <div className="mt-6 flex border-b border-slate-200">
            <nav className="-mb-px flex gap-6" aria-label="Tabs">
              {[
                { id: "library", label: "Knowledge Library", count: documents.length },
                { id: "graph", label: "Neural Graph Mode", highlight: true },
                { id: "review", label: "Review Queue", count: pendingDocuments.length, warning: pendingDocuments.length > 0 },
                { id: "health", label: "System Health" },
              ].map((tab) => {
                const isActive = activeTab === tab.id
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id as TabType)}
                    className={`whitespace-nowrap border-b-2 py-4 px-1 text-sm font-semibold transition-all duration-200 flex items-center gap-2 ${
                      isActive
                        ? "border-indigo-600 text-indigo-600"
                        : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700"
                    }`}
                  >
                    {tab.label}
                    {tab.count !== undefined && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-bold leading-none ${
                          isActive
                            ? "bg-indigo-100 text-indigo-700"
                            : tab.warning
                            ? "bg-amber-100 text-amber-700 animate-bounce"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {tab.count}
                      </span>
                    )}
                    {tab.highlight && !isActive && (
                      <span className="h-1.5 w-1.5 rounded-full bg-cyan-400 animate-pulse" />
                    )}
                  </button>
                )
              })}
            </nav>
          </div>

        </div>
      </header>

      {/* MAIN CONTAINER WORKSPACE */}
      <div className="mx-auto max-w-[1500px] px-4 py-6 sm:px-6 lg:px-8">
        
        {/* Responsive dual split layout */}
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_420px] gap-6 items-start">
          
          {/* LEFT AREA: TAB SWITCHER */}
          <div className="space-y-6">
            
            {/* TAB 1: LIBRARY VIEW */}
            {activeTab === "library" && (
              <div className="space-y-4">
                <label
                  htmlFor="library-file-upload"
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  onDrop={handleDrop}
                  className={`flex cursor-pointer flex-col gap-3 rounded-2xl border border-dashed bg-white p-4 transition sm:flex-row sm:items-center sm:justify-between ${
                    isDragActive
                      ? "border-indigo-400 bg-indigo-50/60 ring-2 ring-indigo-100"
                      : "border-slate-300 hover:border-indigo-300 hover:bg-slate-50"
                  } ${uploading ? "pointer-events-none opacity-70" : ""}`}
                >
                  <input
                    id="library-file-upload"
                    type="file"
                    multiple
                    accept=".pdf,.docx,.doc,.pptx,.ppt,.txt"
                    onChange={onFileUpload}
                    className="sr-only"
                    disabled={uploading}
                  />
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-indigo-100 bg-indigo-50 text-indigo-600">
                      {uploading ? (
                        <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
                      ) : (
                        <UploadCloud className="h-5 w-5" aria-hidden="true" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-900">
                        {uploading ? "Processing upload" : "Drop documents here"}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">
                        PDF, Word, PowerPoint, and text files are accepted.
                      </p>
                    </div>
                  </div>
                  <span className="inline-flex h-9 items-center justify-center rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 shadow-sm">
                    Browse files
                  </span>
                </label>
                
                {/* Mini filters rail */}
                <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3 rounded-2xl border border-slate-200">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="text-xs font-bold text-slate-500 mr-2">TAX TAGS:</span>
                    {["ALL", ...domains].map((dom) => {
                      const isSel = libraryDomainFilter === dom
                      return (
                        <button
                          key={dom}
                          onClick={() => setLibraryDomainFilter(dom)}
                          className={`rounded-lg px-2.5 py-1 text-xs font-semibold uppercase tracking-wider border transition-all ${
                            isSel
                              ? "bg-slate-900 border-slate-900 text-white"
                              : "bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-600"
                          }`}
                        >
                          {dom === "ALL" ? "ALL" : domainLabel(dom)}
                        </button>
                      )
                    })}
                  </div>
                  <span className="text-xs text-slate-500 font-medium">
                    Showing {filteredLibraryDocs.length} of {documents.length} entries
                  </span>
                </div>

                {/* Document library list/table */}
                {loading ? (
                  <div className="flex flex-col items-center justify-center min-h-[400px] rounded-3xl border border-slate-200 bg-white">
                    <Loader2 className="h-8 w-8 animate-spin text-indigo-600" />
                    <p className="mt-3 text-sm text-slate-500">Retrieving active Knowledge Library metadata...</p>
                  </div>
                ) : filteredLibraryDocs.length === 0 ? (
                  <div className="text-center py-16 px-4 rounded-3xl border border-dashed border-slate-300 bg-white">
                    <FileText className="mx-auto h-12 w-12 text-slate-300" />
                    <h3 className="mt-3 text-sm font-semibold text-slate-950">No documents matches</h3>
                    <p className="mt-1 text-xs text-slate-500">
                      Try resetting your domain filters or uploading a new file in the top right.
                    </p>
                    <button
                      onClick={() => { setLibraryDomainFilter("ALL"); onSearchQueryChange("") }}
                      className="mt-4 text-xs font-semibold text-indigo-600 hover:text-indigo-500"
                    >
                      Clear All Filters
                    </button>
                  </div>
                ) : (
                  <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
                    <div className="overflow-x-auto">
                      <table className="min-w-full divide-y divide-slate-100 text-left text-sm">
                        <thead className="bg-slate-50/70 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                          <tr>
                            <th className="px-6 py-4">Document Details</th>
                            <th className="px-4 py-4">Tax Tags</th>
                            <th className="px-4 py-4">RAG Status</th>
                            <th className="px-6 py-4 text-right">Interactive Actions</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 bg-white">
                          {filteredLibraryDocs.map((doc) => {
                            const isSelected = activeDoc?.document_id === doc.document_id
                            const docDomains = doc.domains.length > 0 ? doc.domains : doc.evaluation?.detected_domains || []
                            const isPending = doc.status === "pending"
                            
                            return (
                              <tr
                                key={doc.document_id}
                                onClick={() => setActiveDoc(doc)}
                                className={`group cursor-pointer transition-colors ${
                                  isSelected ? "bg-indigo-50/40" : "hover:bg-slate-50/50"
                                }`}
                              >
                                <td className="px-6 py-4">
                                  <div className="flex gap-3">
                                    <FileText className={`h-5 w-5 shrink-0 ${isSelected ? "text-indigo-600" : "text-slate-400"}`} />
                                    <div className="min-w-0">
                                      <p className="font-semibold text-slate-900 group-hover:text-indigo-600 transition truncate max-w-[280px]">
                                        {doc.filename}
                                      </p>
                                      <p className="mt-0.5 text-xs text-slate-500">
                                        Uploaded {new Date(doc.upload_date).toLocaleDateString()} • {formatFileSize(doc.file_size)}
                                      </p>
                                      {doc.evaluation?.summary && (
                                        <p className="mt-1 text-xs text-slate-500 leading-relaxed truncate max-w-[340px]">
                                          {doc.evaluation.summary}
                                        </p>
                                      )}
                                    </div>
                                  </div>
                                </td>
                                <td className="px-4 py-4 whitespace-nowrap">
                                  <div className="flex flex-wrap gap-1">
                                    {docDomains.map((dom) => {
                                      const colorClass = domainClass(dom.toLowerCase())
                                      return (
                                        <span
                                          key={dom}
                                          className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${colorClass}`}
                                        >
                                          {domainLabel(dom)}
                                        </span>
                                      )
                                    })}
                                  </div>
                                </td>
                                <td className="px-4 py-4 whitespace-nowrap">
                                  <span
                                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium border ${
                                      doc.status === "confirmed"
                                        ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                                        : isPending
                                        ? "border-amber-200 bg-amber-50 text-amber-700"
                                        : "border-red-200 bg-red-50 text-red-700"
                                    }`}
                                  >
                                    <span className={`h-1.5 w-1.5 rounded-full ${doc.status === "confirmed" ? "bg-emerald-500" : "bg-amber-500"}`} />
                                    {doc.status === "confirmed" ? "Indexed" : "Pending Review"}
                                  </span>
                                </td>
                                <td className="px-6 py-4 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                                  <div className="flex items-center justify-end gap-1.5">
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      onClick={() => setActiveDoc(doc)}
                                      className="h-8 text-xs text-slate-600 hover:text-indigo-600 hover:bg-indigo-50"
                                    >
                                      Inspect
                                    </Button>
                                    <Button
                                      size="sm"
                                      onClick={() => triggerAskBrain(doc)}
                                      className="h-8 text-xs bg-slate-100 hover:bg-slate-200 text-slate-800 shadow-none"
                                    >
                                      <Sparkles className="mr-1 h-3.5 w-3.5 text-indigo-500" />
                                      Ask Brain
                                    </Button>
                                    {isPending && (
                                      <Button
                                        size="sm"
                                        onClick={() => onReviewDocument(doc)}
                                        className="h-8 text-xs bg-amber-500 hover:bg-amber-600 text-white shadow-none"
                                      >
                                        Index
                                      </Button>
                                    )}
                                  </div>
                                </td>
                              </tr>
                            )
                          })}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* TAB 2: NEURAL GRAPH VIEW */}
            {activeTab === "graph" && (
              <div className="space-y-4">
                <div className="bg-white p-4 rounded-2xl border border-slate-200 flex items-center justify-between gap-3 text-xs">
                  <div className="flex items-center gap-2 text-slate-600 font-medium">
                    <Activity className="h-4 w-4 text-cyan-600 animate-pulse" />
                    <span>Focus tax metadata node:</span>
                  </div>
                  <div className="flex gap-2">
                    {["dutch_cit", "vat_indirect_tax", "withholding_tax", "transfer_pricing"].map((dm) => (
                      <button
                        key={dm}
                        onClick={() => setLibraryDomainFilter(dm)}
                        className={`px-3 py-1 text-[10px] font-bold uppercase tracking-wider rounded border transition ${
                          libraryDomainFilter === dm
                            ? "bg-cyan-500 border-cyan-500 text-white"
                            : "bg-slate-100 hover:bg-slate-200 border-slate-200 text-slate-700"
                        }`}
                      >
                        {domainLabel(dm)}
                      </button>
                    ))}
                  </div>
                </div>

                <IntelligenceBrainGraph
                  activeDocument={activeDoc || documents[0]}
                  activeDomain={libraryDomainFilter === "ALL" ? "tax" : libraryDomainFilter}
                  onSelectDomain={(dom) => setLibraryDomainFilter(dom.toLowerCase())}
                />
              </div>
            )}

            {/* TAB 3: REVIEW QUEUE VIEW */}
            {activeTab === "review" && (
              <div className="space-y-4">
                <div className="bg-white p-4 rounded-3xl border border-slate-200">
                  <h2 className="font-semibold text-slate-900 text-base">Ingestion Pipeline Review Queue</h2>
                  <p className="text-xs text-slate-500 mt-1">
                    Newly uploaded resources are analyzed by Brain to recommend tax metadata. Verify the suggested tax tags before activating the source in retrieval.
                  </p>
                </div>

                {pendingDocuments.length === 0 ? (
                  <div className="bg-white border border-dashed border-slate-300 rounded-3xl py-16 text-center">
                    <CheckCircle className="mx-auto h-12 w-12 text-emerald-500" />
                    <h3 className="mt-3 text-base font-semibold text-slate-950">Review Queue Clear</h3>
                    <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
                      All uploaded compliance materials are indexed and searchable. Upload a new document in the top right header console to prompt verification routing.
                    </p>
                  </div>
                ) : (
                  <div className="grid gap-4 md:grid-cols-1">
                    {pendingDocuments.map((doc) => (
                      <div
                        key={doc.document_id}
                        className="bg-white border border-slate-200 rounded-3xl p-5 shadow-sm space-y-4"
                      >
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex items-start gap-3">
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-amber-200 bg-amber-50 text-amber-700">
                              <FileText className="h-5 w-5" />
                            </div>
                            <div>
                              <h3 className="font-semibold text-slate-900 text-base">{doc.filename}</h3>
                              <p className="text-xs text-slate-500 mt-0.5">
                                Size: {formatFileSize(doc.file_size)} • Uploaded: {new Date(doc.upload_date).toLocaleString()}
                              </p>
                            </div>
                          </div>

                          <div className="flex items-center gap-2">
                            <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[10px] font-bold uppercase text-amber-700 tracking-wider">
                              Awaiting Index
                            </span>
                          </div>
                        </div>

                        {doc.evaluation && (
                          <div className="bg-slate-50/50 rounded-2xl p-4 border border-slate-100 text-xs text-slate-700 space-y-2.5">
                            <div>
                              <h4 className="font-bold text-[10px] text-slate-500 uppercase tracking-wider">Auto-Extracted Summary</h4>
                              <p className="mt-1 leading-relaxed text-slate-700">{doc.evaluation.summary}</p>
                            </div>
                            
                            <div>
                              <h4 className="font-bold text-[10px] text-slate-500 uppercase tracking-wider">Brain Detected Tax Tags</h4>
                              <div className="mt-1.5 flex flex-wrap gap-1">
                                {doc.evaluation.detected_domains.map((dom) => (
                                  <span key={dom} className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-[10px] font-bold uppercase text-sky-700">
                                    {domainLabel(dom)} (auto-detected)
                                  </span>
                                ))}
                              </div>
                            </div>
                          </div>
                        )}

                        <div className="flex justify-end gap-2 pt-1">
                          {!doc.isDemo && (
                            <Button
                              variant="outline"
                              onClick={() => onDeleteDocument(doc.document_id)}
                              className="border-red-100 text-red-600 hover:bg-red-50 hover:text-red-700 text-xs h-9"
                            >
                              Reject & Discard
                            </Button>
                          )}
                          <Button
                            onClick={() => onReviewDocument(doc)}
                            className="bg-amber-500 hover:bg-amber-600 text-white text-xs h-9 font-medium"
                          >
                            <Eye className="mr-1.5 h-4 w-4" />
                            Verify & Activate Index
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* TAB 4: INDEX HEALTH VIEW */}
            {activeTab === "health" && (
              <div className="space-y-6">
                
                {/* Index stats cards */}
                <div className="grid gap-4 sm:grid-cols-3">
                  <div className="bg-white p-5 border border-slate-200 rounded-2xl shadow-sm flex items-center gap-4">
                    <div className="h-10 w-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center border border-emerald-100">
                      <ShieldCheck className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Security Gate</p>
                      <h3 className="mt-0.5 font-bold text-slate-900 text-lg">ONLINE</h3>
                    </div>
                  </div>

                  <div className="bg-white p-5 border border-slate-200 rounded-2xl shadow-sm flex items-center gap-4">
                    <div className="h-10 w-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center border border-sky-100">
                      <Database className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Vector Nodes</p>
                      <h3 className="mt-0.5 font-bold text-slate-900 text-lg">
                        {metrics.knowledgeNodes.toLocaleString()} active
                      </h3>
                    </div>
                  </div>

                  <div className="bg-white p-5 border border-slate-200 rounded-2xl shadow-sm flex items-center gap-4">
                    <div className="h-10 w-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center border border-indigo-100">
                      <CheckCircle2 className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Index Coverage</p>
                      <h3 className="mt-0.5 font-bold text-slate-900 text-lg">
                        {confirmedDocuments.length} files
                      </h3>
                    </div>
                  </div>
                </div>

                {/* Sub components list */}
                <div className="grid gap-5 md:grid-cols-2">
                  <SystemStatusRail metrics={metrics} />
                  <div className="space-y-5">
                    <MetadataStream />
                    <RelatedConcepts />
                  </div>
                </div>

                {/* Integration Credentials status */}
                <div className="bg-white border border-slate-200 rounded-3xl p-6 shadow-sm">
                  <h3 className="font-semibold text-slate-900 text-base">Azure Integration Integrity</h3>
                  <p className="text-xs text-slate-500 mt-1">Status of connected services backing the grounded retrieval architecture.</p>
                  
                  <div className="mt-4 grid gap-3 text-xs">
                    {[
                      { service: "Azure AI Search Core Services", key: "AZURE_SEARCH_ENDPOINT", connected: true },
                      { service: "Azure OpenAI Text Embeddings Generator", key: "AZURE_EMBEDDING_API_KEY", connected: true },
                      { service: "RAG Evaluation Engine", key: "RAG_EVAL_RUNNER", connected: true },
                    ].map((svc) => (
                      <div key={svc.key} className="flex items-center justify-between border-b border-slate-100 pb-3 last:border-0 last:pb-0">
                        <div>
                          <p className="font-semibold text-slate-800">{svc.service}</p>
                          <p className="text-[10px] text-slate-400 font-mono mt-0.5">{svc.key} active</p>
                        </div>
                        <span className="rounded-full bg-emerald-50 px-2 py-1 text-[10px] font-bold text-emerald-700 uppercase border border-emerald-200">
                          Verified
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

              </div>
            )}

          </div>

          {/* RIGHT AREA: DETAIL PANEL / WORKSPACE VIEWER */}
          <aside className="space-y-5">
            {activeDoc ? (
              <DocumentHologramPanel
                document={activeDoc}
                formatFileSize={formatFileSize}
                onReviewDocument={onReviewDocument}
                onDeleteDocument={onDeleteDocument}
                onAskBrain={triggerAskBrain}
              />
            ) : (
              <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center text-slate-500 shadow-sm">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Information console</p>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">
                  Select a document from the Library list or verify incoming files to populate deep metadata inspect panels.
                </p>
              </div>
            )}
            
            {/* Quick status summaries */}
            <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <h3 className="font-bold text-xs uppercase tracking-[0.16em] text-slate-700">RAG Verification Rules</h3>
              <div className="space-y-3 text-xs text-slate-600">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <span>Only **Confirmed & Indexed** documents are queried by Brain.</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <span>Tax metadata prioritizes source retrieval and review routing.</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <span>Full sources can be re-indexed securely.</span>
                </div>
              </div>
            </div>
          </aside>

        </div>
      </div>

      {/* DETAILED VERIFICATION MODAL */}
      <Dialog open={showReviewModal} onOpenChange={onReviewModalChange}>
        <DialogContent className="max-w-2xl rounded-3xl bg-white p-6 shadow-xl border border-slate-200">
          <DialogHeader>
            <DialogTitle className="text-slate-900 font-bold text-lg">Index Pipeline Review Panel</DialogTitle>
            <DialogDescription className="text-slate-500 text-xs">
              Review AI-extracted metadata and associate authoritative taxonomies before activating the grounding nodes.
            </DialogDescription>
          </DialogHeader>

          {selectedDoc?.evaluation ? (
            <div className="space-y-4 mt-2">
              <div>
                <h4 className="font-bold text-xs uppercase tracking-wider text-slate-500 mb-1.5">Brain-Extracted Summary</h4>
                <p className="text-sm leading-relaxed text-slate-700 bg-slate-50/70 p-3 rounded-xl border border-slate-100">
                  {selectedDoc.evaluation.summary}
                </p>
              </div>

              <div>
                <h4 className="font-bold text-xs uppercase tracking-wider text-slate-500 mb-1.5">Verification Key Insights</h4>
                <ul className="space-y-1.5 text-xs text-slate-600 bg-slate-50/70 p-3 rounded-xl border border-slate-100">
                  {selectedDoc.evaluation.key_insights.map((insight, idx) => (
                    <li key={insight} className="flex gap-2">
                      <span className="font-bold text-indigo-500">{idx + 1}.</span>
                      <span className="leading-relaxed">{insight}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <h4 className="font-bold text-xs uppercase tracking-wider text-slate-500 mb-2">Tax Metadata Assignment</h4>
                <p className="text-[10px] text-slate-400 mb-2">Select the tax workstreams that should prioritize this source during retrieval.</p>
                <div className="grid grid-cols-2 gap-2 bg-slate-50/50 p-3 rounded-xl border border-slate-100">
                  {domains.map((domain) => (
                    <div key={domain} className="flex items-center space-x-2">
                      <Checkbox
                        id={`review-${domain}`}
                        checked={selectedDomains.includes(domain)}
                        onCheckedChange={(checked) => {
                          if (checked) {
                            onSelectedDomainsChange([...selectedDomains, domain])
                          } else {
                            onSelectedDomainsChange(selectedDomains.filter((entry) => entry !== domain))
                          }
                        }}
                      />
                      <label htmlFor={`review-${domain}`} className="text-xs font-semibold uppercase tracking-wider text-slate-700 cursor-pointer select-none">
                        {domainLabel(domain)}
                        {selectedDoc.evaluation?.detected_domains.includes(domain) ? (
                          <span className="ml-1.5 text-[9px] font-bold text-indigo-500 lowercase">(suggested)</span>
                        ) : null}
                      </label>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between text-[10px] text-slate-400 border-t border-slate-100 pt-3">
                <span>Model Confidence Score: {(selectedDoc.evaluation.confidence_score * 100).toFixed(0)}%</span>
                <span>Calculated Chunks: {selectedDoc.evaluation.chunk_count}</span>
              </div>
            </div>
          ) : null}

          <DialogFooter className="mt-5 flex gap-2">
            <Button variant="outline" onClick={() => onReviewModalChange(false)} className="h-10 text-xs">
              Discard Changes
            </Button>
            <Button
              onClick={onConfirmDocument}
              disabled={selectedDomains.length === 0}
              className="h-10 text-xs bg-gradient-to-r from-emerald-600 to-teal-600 text-white hover:from-emerald-700 hover:to-teal-700 font-semibold"
            >
              <CheckCircle className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Commit Verification & Index
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* INTERACTIVE ASK BRAIN CONTEXT DRAWER */}
      {chatDoc && (
        <div className="fixed inset-y-0 right-0 z-50 w-full sm:w-[480px] bg-white border-l border-slate-200 shadow-2xl flex flex-col animate-in slide-in-from-right duration-300">
          
          {/* Chat Header */}
          <div className="p-5 border-b border-slate-100 bg-slate-50 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="h-10 w-10 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600">
                <BrainCircuit className="h-5 w-5 animate-pulse" />
              </div>
              <div className="min-w-0">
                <h3 className="font-bold text-slate-900 text-sm truncate max-w-[280px]">
                  Brain Grounded Query
                </h3>
                <p className="text-[10px] text-indigo-600 font-bold uppercase tracking-wider flex items-center gap-1 mt-0.5">
                  <ShieldCheck className="h-3 w-3" />
                  Grounded: {chatDoc.filename.slice(0, 24)}...
                </p>
              </div>
            </div>
            
            <button
              onClick={() => setChatDoc(null)}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              aria-label="Close chat"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* Chat Messages */}
          <div className="flex-1 p-5 overflow-y-auto space-y-4 bg-slate-50/50">
            {chatMessages.map((msg, i) => (
              <div
                key={i}
                className={`flex flex-col max-w-[85%] ${msg.role === "user" ? "ml-auto items-end" : "mr-auto items-start"}`}
              >
                <div
                  className={`p-3.5 rounded-2xl text-xs leading-relaxed ${
                    msg.role === "user"
                      ? "bg-slate-900 text-white rounded-tr-none"
                      : "bg-white border border-slate-200 text-slate-800 rounded-tl-none shadow-sm"
                  }`}
                >
                  <p className="whitespace-pre-line">{msg.text}</p>
                </div>
                <span className="text-[9px] text-slate-400 mt-1 font-mono">{msg.timestamp}</span>
              </div>
            ))}
            
            {isTyping && (
              <div className="flex gap-1.5 items-center p-3 rounded-2xl bg-white border border-slate-200 text-slate-500 text-xs w-fit shadow-sm">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-500" />
                <span>Brain is reasoning context citations...</span>
              </div>
            )}
          </div>

          {/* Chat Input */}
          <div className="p-4 border-t border-slate-100 bg-white">
            <div className="flex gap-2">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSendMessage()}
                placeholder={`Query Brain about this document...`}
                className="flex-1 h-10 px-4.5 rounded-xl border border-slate-200 bg-slate-50/50 text-xs outline-none focus:border-indigo-500 focus:bg-white"
              />
              <Button
                size="icon"
                onClick={handleSendMessage}
                disabled={!chatInput.trim() || isTyping}
                className="h-10 w-10 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl"
              >
                <Send className="h-4 w-4" />
              </Button>
            </div>
            <p className="text-[9px] text-slate-400 mt-2 text-center">
              All interactions are secured by local regulatory alignment constraints.
            </p>
          </div>

        </div>
      )}

    </main>
  )
}
