"use client"

import type { ReactNode } from "react"
import type { FixedPrompt } from "@/lib/fixed-prompts-data"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"

interface FixedPromptPopoverProps {
  prompt: FixedPrompt
  onExecute: (prompt: FixedPrompt) => void
  children: ReactNode
}

export function FixedPromptPopover({ prompt, onExecute, children }: FixedPromptPopoverProps) {
  const handleCopy = () => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      void navigator.clipboard.writeText(prompt.prompt)
    }
  }

  return (
    <Dialog>
      <DialogTrigger asChild>{children}</DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>{prompt.title}</DialogTitle>
          <DialogDescription>{prompt.description}</DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Badge variant="secondary" className="capitalize">
              {prompt.category}
            </Badge>
            {prompt.tags.map((tag) => (
              <Badge key={tag} variant="outline">
                {tag}
              </Badge>
            ))}
          </div>
          <div>
            <h4 className="text-sm font-semibold mb-2">Prompt Template</h4>
            <div className="rounded-md border border-border/60 bg-card p-4">
              <pre className="text-sm whitespace-pre-wrap">{prompt.prompt}</pre>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={handleCopy}>
              Copy Prompt
            </Button>
            <DialogClose asChild>
              <Button onClick={() => onExecute(prompt)}>Execute in Company Brain</Button>
            </DialogClose>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}
