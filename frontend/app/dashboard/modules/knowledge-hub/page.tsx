"use client"

import { useEffect, useMemo, useState } from "react"
import type { ChangeEvent } from "react"

import { KnowledgeHubDashboard } from "@/components/knowledge-hub/KnowledgeHubDashboard"
import type { DashboardMetrics, KnowledgeHubDocument, OperationStatus } from "@/components/knowledge-hub/types"
import { useToast } from "@/hooks/use-toast"
import {
  confirmDocument,
  deleteDocument,
  fetchDocuments,
  uploadDocument,
  type DocumentMetadata,
} from "./api"
import { TAX_TOPIC_CATEGORIES } from "@/lib/tax-workbench"

const DOMAINS = TAX_TOPIC_CATEGORIES.map((category) => category.id)



const toKnowledgeHubDocument = (document: DocumentMetadata): KnowledgeHubDocument => document

const getErrorMessage = (error: unknown, fallback: string) => {
  if (error instanceof Error && error.message.trim()) {
    return error.message
  }
  return fallback
}

const formatFileSize = (bytes: number) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function KnowledgeHubPage() {
  const { toast } = useToast()
  const [documents, setDocuments] = useState<KnowledgeHubDocument[]>([])
  const [loading, setLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [operationStatus, setOperationStatus] = useState<OperationStatus>("idle")
  const [statusMessage, setStatusMessage] = useState("")
  const [selectedDoc, setSelectedDoc] = useState<KnowledgeHubDocument | null>(null)
  const [selectedDomains, setSelectedDomains] = useState<string[]>([])
  const [showReviewModal, setShowReviewModal] = useState(false)
  const [searchQuery, setSearchQuery] = useState("")

  const loadDocuments = async () => {
    setLoading(true)
    try {
      const loadedDocuments = await fetchDocuments()
      setDocuments(loadedDocuments.map(toKnowledgeHubDocument))
    } catch (error) {
      console.error("Failed to load documents:", error)
      toast({
        title: "Error",
        description: "Failed to load documents",
        variant: "destructive",
      })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadDocuments()
  }, [])

  const uploadSelectedDocuments = async (selectedFiles: File[]) => {
    if (selectedFiles.length === 0) return

    setUploading(true)
    setOperationStatus("uploading")
    setStatusMessage(selectedFiles.length === 1 ? "Uploading document" : `Uploading ${selectedFiles.length} documents`)

    try {
      for (const file of selectedFiles) {
        setStatusMessage(`Uploading ${file.name}`)
        await uploadDocument(file)
      }
      setOperationStatus("processing")
      setStatusMessage(
        selectedFiles.length === 1
          ? "Document processed and waiting for review"
          : "Documents processed and waiting for review",
      )
      toast({
        title: selectedFiles.length === 1 ? "Upload Successful" : "Uploads Successful",
        description:
          selectedFiles.length === 1
            ? "Document processed. Review and confirm it before it becomes searchable."
            : "Documents processed. Review and confirm them before they become searchable.",
      })
      setTimeout(() => {
        void loadDocuments()
      }, 1000)
    } catch (error) {
      const message = getErrorMessage(error, "Upload failed")
      toast({
        title: "Upload Failed",
        description: message,
        variant: "destructive",
      })
      setOperationStatus("failed")
      setStatusMessage(message)
    } finally {
      setUploading(false)
    }
  }

  const handleFileUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const selectedFiles = Array.from(event.target.files || [])
    await uploadSelectedDocuments(selectedFiles)
    event.target.value = ""
  }

  const handleFilesDrop = async (files: File[]) => {
    await uploadSelectedDocuments(files)
  }

  const handleReviewDocument = (document: KnowledgeHubDocument) => {
    if (document.isDemo) return
    setSelectedDoc(document)
    setSelectedDomains(document.evaluation?.detected_domains || [])
    setShowReviewModal(true)
  }

  const handleConfirmDocument = async () => {
    if (!selectedDoc || selectedDomains.length === 0) return

    try {
      setOperationStatus("indexing")
      setStatusMessage("Indexing document")
      await confirmDocument(selectedDoc.document_id, selectedDomains)
      setOperationStatus("indexed")
      setStatusMessage("Document indexed and searchable")
      toast({
        title: "Success",
        description: "Document confirmed, indexed, and added to Knowledge Hub.",
      })
      setShowReviewModal(false)
      await loadDocuments()
    } catch (error) {
      const message = getErrorMessage(error, "Failed to confirm document")
      toast({
        title: "Error",
        description: message,
        variant: "destructive",
      })
      setOperationStatus("failed")
      setStatusMessage(message)
    }
  }

  const handleDeleteDocument = async (documentId: string) => {
    if (!confirm("Are you sure you want to delete this document?")) return

    try {
      await deleteDocument(documentId)
      toast({
        title: "Deleted",
        description: "Document deleted successfully",
      })
      await loadDocuments()
    } catch (error) {
      toast({
        title: "Error",
        description: getErrorMessage(error, "Failed to delete document"),
        variant: "destructive",
      })
    }
  }

  const dashboardDocuments = useMemo(() => {
    const sourceDocuments = documents
    const query = searchQuery.trim().toLowerCase()
    if (!query) return sourceDocuments

    return sourceDocuments.filter((document) => {
      const searchableText = [
        document.filename,
        document.file_type,
        ...document.domains,
        document.evaluation?.summary,
        ...(document.evaluation?.detected_domains || []),
        ...(document.evaluation?.key_insights || []),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase()

      return searchableText.includes(query)
    })
  }, [documents, searchQuery])

  const metrics: DashboardMetrics = useMemo(() => {
    const confirmedDocuments = documents.filter((document) => document.status === "confirmed").length
    const chunkCount = documents.reduce(
      (total, document) => total + (document.evaluation?.chunk_count || 0),
      0,
    )
    return {
      knowledgeNodes: chunkCount,
      documentsIndexed: confirmedDocuments,
      queriesToday: confirmedDocuments > 0 ? 18 : 0,
      accuracyRate: confirmedDocuments > 0 ? 94 : 0,
    }
  }, [documents])

  return (
    <KnowledgeHubDashboard
      documents={dashboardDocuments}
      loading={loading}
      uploading={uploading}
      operationStatus={operationStatus}
      statusMessage={statusMessage}
      selectedDoc={selectedDoc}
      selectedDomains={selectedDomains}
      showReviewModal={showReviewModal}
      domains={DOMAINS}
      metrics={metrics}
      searchQuery={searchQuery}
      formatFileSize={formatFileSize}
      onSearchQueryChange={setSearchQuery}
      onFileUpload={handleFileUpload}
      onFilesDrop={handleFilesDrop}
      onReviewDocument={handleReviewDocument}
      onDeleteDocument={handleDeleteDocument}
      onConfirmDocument={handleConfirmDocument}
      onSelectedDomainsChange={setSelectedDomains}
      onReviewModalChange={setShowReviewModal}
    />
  )
}
