import type { DocumentMetadata } from "@/app/dashboard/modules/knowledge-hub/api"

export type OperationStatus = "idle" | "uploading" | "processing" | "indexing" | "indexed" | "failed"

export type KnowledgeHubDocument = DocumentMetadata & {
  isDemo?: boolean
}

export type DashboardMetrics = {
  knowledgeNodes: number
  documentsIndexed: number
  queriesToday: number
  accuracyRate: number
}
