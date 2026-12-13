import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Trash2 } from "lucide-react"

type PendingFile = {
  id: string
  file: File
}

type FileListProps = {
  title: string
  files: PendingFile[]
  onAdd: (event: React.ChangeEvent<HTMLInputElement>) => void
  onRemove: (id: string) => void
  badgeVariant?: "default" | "secondary" | "destructive" | "outline"
  header?: React.ReactNode
  footer?: React.ReactNode
  accept?: string
}

const formatFileSize = (size: number) => {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / (1024 * 1024)).toFixed(1)} MB`
}

export function FileList({
  title,
  files,
  onAdd,
  onRemove,
  badgeVariant,
  header,
  footer,
  accept,
}: FileListProps) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <Label>{title}</Label>
        {files.length > 0 && <Badge variant={badgeVariant}>{files.length} files</Badge>}
      </div>
      {header}
      <Input type="file" accept={accept} multiple onChange={onAdd} />
      {files.length > 0 && (
        <ul className="space-y-2 text-sm">
          {files.map((item) => (
            <li key={item.id} className="flex items-center justify-between rounded-md border border-border/60 px-3 py-2">
              <div className="flex flex-col">
                <span className="font-medium text-foreground">{item.file.name}</span>
                <span className="text-muted-foreground">{formatFileSize(item.file.size)}</span>
              </div>
              <Button variant="ghost" size="icon" onClick={() => onRemove(item.id)}>
                <Trash2 className="h-4 w-4" />
                <span className="sr-only">Remove file</span>
              </Button>
            </li>
          ))}
        </ul>
      )}
      {footer}
    </div>
  )
}
