import { CheckCircle, Clock, Eye, FileText, Trash2, XCircle } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

import type { DocumentMetadata } from "./api"

type DocumentCardProps = {
  doc: DocumentMetadata
  onReview: (doc: DocumentMetadata) => void
  onDelete: (documentId: string) => void
}

const getStatusBadge = (status: DocumentMetadata["status"]) => {
  switch (status) {
    case "pending":
      return (
        <Badge
          variant="outline"
          className="bg-yellow-50 text-yellow-700 border-yellow-200 dark:bg-yellow-950/40 dark:text-yellow-200 dark:border-yellow-900/50"
        >
          <Clock className="w-3 h-3 mr-1" /> Pending Review
        </Badge>
      )
    case "confirmed":
      return (
        <Badge
          variant="outline"
          className="bg-green-50 text-green-700 border-green-200 dark:bg-green-950/40 dark:text-green-200 dark:border-green-900/50"
        >
          <CheckCircle className="w-3 h-3 mr-1" /> Confirmed
        </Badge>
      )
    case "rejected":
      return (
        <Badge
          variant="outline"
          className="bg-red-50 text-red-700 border-red-200 dark:bg-red-950/40 dark:text-red-200 dark:border-red-900/50"
        >
          <XCircle className="w-3 h-3 mr-1" /> Rejected
        </Badge>
      )
    default:
      return null
  }
}

const formatFileSize = (bytes: number) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function DocumentCard({ doc, onReview, onDelete }: DocumentCardProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex justify-between items-start">
          <div className="flex-1">
            <CardTitle className="text-lg flex items-center gap-2">
              <FileText className="w-5 h-5" />
              {doc.filename}
            </CardTitle>
            <CardDescription>
              Uploaded {new Date(doc.upload_date).toLocaleString()} • {formatFileSize(doc.file_size)}
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            {getStatusBadge(doc.status)}
            {doc.status === "pending" && (
              <Button size="sm" onClick={() => onReview(doc)}>
                <Eye className="w-4 h-4 mr-1" />
                Review
              </Button>
            )}
            <Button size="sm" variant="ghost" onClick={() => onDelete(doc.document_id)}>
              <Trash2 className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </CardHeader>
      {doc.evaluation && (
        <CardContent>
          <div className="space-y-2">
            <div>
              <p className="text-sm font-medium">Summary:</p>
              <p className="text-sm text-gray-600">{doc.evaluation.summary}</p>
            </div>
            <div>
              <p className="text-sm font-medium">Domains:</p>
              <div className="flex gap-2 mt-1">
                {(doc.domains.length > 0 ? doc.domains : doc.evaluation.detected_domains).map((domain) => (
                  <Badge key={domain} variant="secondary">
                    {domain.toUpperCase()}
                  </Badge>
                ))}
              </div>
            </div>
            {doc.evaluation.key_insights.length > 0 && (
              <div>
                <p className="text-sm font-medium">Key Insights:</p>
                <ul className="list-disc list-inside text-sm text-gray-600">
                  {doc.evaluation.key_insights.slice(0, 3).map((insight, idx) => (
                    <li key={idx}>{insight}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </CardContent>
      )}
    </Card>
  )
}
