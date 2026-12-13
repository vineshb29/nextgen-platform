import { API_ROOT } from "@/lib/api-config"

export interface DocumentMetadata {
  document_id: string
  filename: string
  file_size: number
  file_type: string
  upload_date: string
  status: "pending" | "confirmed" | "rejected"
  domains: string[]
  evaluation?: {
    summary: string
    key_insights: string[]
    detected_domains: string[]
    confidence_score: number
    chunk_count: number
  }
}

export interface DocumentUploadResponse {
  document_id: string
  filename: string
  file_size: number
  status: "pending" | "confirmed" | "rejected"
  message: string
}

const DOCUMENTS_ENDPOINT = `${API_ROOT}/knowledge-hub/documents`
const UPLOAD_ENDPOINT = `${API_ROOT}/knowledge-hub/upload`

const readSafeError = async (response: Response, fallback: string) => {
  const error = await response.json().catch(() => ({}))
  const detail = typeof error?.detail === "string" ? error.detail : fallback
  return detail.length > 240 ? fallback : detail
}

export const fetchDocuments = async () => {
  const response = await fetch(DOCUMENTS_ENDPOINT)
  if (!response.ok) {
    throw new Error(await readSafeError(response, "Failed to load documents"))
  }
  const data = await response.json()
  return (data.documents || []) as DocumentMetadata[]
}

export const uploadDocument = async (file: File) => {
  const formData = new FormData()
  formData.append("file", file)

  const response = await fetch(UPLOAD_ENDPOINT, {
    method: "POST",
    body: formData,
  })

  if (!response.ok) {
    throw new Error(await readSafeError(response, "Upload failed"))
  }

  return (await response.json()) as DocumentUploadResponse
}

export const confirmDocument = async (documentId: string, selectedDomains: string[]) => {
  const response = await fetch(`${DOCUMENTS_ENDPOINT}/${documentId}/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      document_id: documentId,
      selected_domains: selectedDomains,
    }),
  })

  if (!response.ok) {
    throw new Error(await readSafeError(response, "Failed to confirm document"))
  }
}

export const deleteDocument = async (documentId: string) => {
  const response = await fetch(`${DOCUMENTS_ENDPOINT}/${documentId}`, {
    method: "DELETE",
  })

  if (!response.ok) {
    throw new Error(await readSafeError(response, "Failed to delete document"))
  }
}
