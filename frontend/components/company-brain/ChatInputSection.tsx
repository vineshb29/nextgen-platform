import { memo } from "react";
import type React from "react";
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  Eye,
  FileDown,
  Paperclip,
  Search,
  Send,
  Trash2,
  BookOpen,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

type ChatInputSectionProps = {
  input: string;
  onInputChange: (value: string) => void;
  onKeyDown: (event: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  onSend: () => void;
  onFileAttach: () => void;
  onFileChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
  fileInputRef: React.RefObject<HTMLInputElement | null>;
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
  isLoading: boolean;
  isStreaming: boolean;
  isProcessingFiles: boolean;
  pendingUploadNames: string[];
  isDragOverInput: boolean;
  onDragOver: (event: React.DragEvent<HTMLDivElement>) => void;
  onDragEnter: (event: React.DragEvent<HTMLDivElement>) => void;
  onDragLeave: (event: React.DragEvent<HTMLDivElement>) => void;
  onDrop: (event: React.DragEvent<HTMLDivElement>) => void;
  showSuggestions: boolean;
  onToggleSuggestions: () => void;
  activeCategory: string;
  onActiveCategoryChange: (value: string) => void;
  suggestions: Record<string, string[]>;
  onSuggestionClick: (value: string) => void;
  isCopied: boolean;
  onCopyConversation: () => void;
  clientContextEnabled: boolean;
  onToggleClientContext: () => void;
  onClearConversation: () => void;
  webSearchEnabled: boolean;
  deepResearchEnabled: boolean;
  onToggleWebSearch: () => void;
  onExportToPdf: () => void;
  isExportingPdf: boolean;
  messageCount: number;
  planPresentationMode: boolean;
  onPreviewPowerPoint: () => void;
  onDownloadPowerPoint: () => void;
  slidesCount: number;
  hasCurrentPlan: boolean;
  isDownloadingPpt: boolean;
};

const ChatInputSectionComponent = ({
  input,
  onInputChange,
  onKeyDown,
  onSend,
  onFileAttach,
  onFileChange,
  fileInputRef,
  textareaRef,
  isLoading,
  isStreaming,
  isProcessingFiles,
  pendingUploadNames,
  isDragOverInput,
  onDragOver,
  onDragEnter,
  onDragLeave,
  onDrop,
  showSuggestions,
  onToggleSuggestions,
  activeCategory,
  onActiveCategoryChange,
  suggestions,
  onSuggestionClick,
  isCopied,
  onCopyConversation,
  clientContextEnabled,
  onToggleClientContext,
  onClearConversation,
  webSearchEnabled,
  deepResearchEnabled,
  onToggleWebSearch,
  onExportToPdf,
  isExportingPdf,
  messageCount,
  planPresentationMode,
  onPreviewPowerPoint,
  onDownloadPowerPoint,
  slidesCount,
  hasCurrentPlan,
  isDownloadingPpt,
}: ChatInputSectionProps) => (
  <div className="relative flex flex-col items-center w-full px-6 pt-3 pb-6 border-t border-border bg-background">
    {/* Input Row */}

    <div
      className={`flex w-full items-end gap-3 max-w-[100%] rounded-2xl border border-transparent p-1 transition-colors ${
        isDragOverInput ? "border-sky-400 bg-sky-50/70" : ""
      }`}
      onDragOver={onDragOver}
      onDragEnter={onDragEnter}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
    >
      {/* Hidden file input */}

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.doc,.docx,.txt,.ppt,.pptx,.xls,.xlsx,.csv,.json,.md,.rtf"
        multiple
        onChange={onFileChange}
        className="hidden"
      />

      <textarea
        ref={textareaRef}
        value={input}
        onChange={(event) => onInputChange(event.target.value)}
        onKeyDown={onKeyDown}
        placeholder="Ask a tax question. Include jurisdiction, period, facts, assumptions, and source context where possible..."
        className="w-full min-h-[48px] max-h-[200px] overflow-hidden resize-none rounded-2xl bg-white px-4 py-3 text-sm shadow-inner focus-visible:ring-primary"
        rows={1}
      />

      <div className="flex flex-col gap-2">
        <Button
          variant="ghost"
          size="icon"
          onClick={onFileAttach}
          disabled={isLoading || isStreaming || isProcessingFiles}
          className="rounded-full bg-muted/50 text-muted-foreground hover:bg-muted"
        >
          <Paperclip className="h-4 w-4" />
        </Button>

        <Button
          size="icon"
          onClick={onSend}
          disabled={isLoading || isStreaming || !input.trim()}
          className="rounded-full bg-sky-400 text-white hover:bg-sky-500"
        >
          <Send className="h-4 w-4" />
        </Button>
      </div>
    </div>

    {isDragOverInput ? (
      <p className="mt-2 text-xs text-sky-700">
        Drop files here to attach them to this conversation context.
      </p>
    ) : null}
    {isProcessingFiles ? (
      <div className="mt-2 w-full rounded-xl border border-sky-200 bg-sky-50/70 px-3 py-2">
        <p className="text-xs font-medium text-sky-800 animate-pulse">
          Attaching and reading document content...
        </p>
        {pendingUploadNames.length > 0 ? (
          <div className="mt-2 flex flex-wrap gap-2">
            {pendingUploadNames.map((name) => (
              <span
                key={name}
                className="rounded-full border border-sky-300 bg-white/70 px-2 py-0.5 text-[11px] text-sky-800 animate-pulse"
              >
                {name}
              </span>
            ))}
          </div>
        ) : null}
      </div>
    ) : null}

    {/* Suggestions */}

    <div className="relative w-full mt-4">
      <div className="flex justify-center">
        <Button
          variant="ghost"
          size="sm"
          onClick={onToggleSuggestions}
          className="flex items-center gap-1 rounded-full px-4 py-2 bg-white/70 text-muted-foreground hover:text-foreground shadow-sm backdrop-blur transition"
        >
          {showSuggestions ? (
            <>
              <ChevronDown className="w-4 h-4" /> Hide suggestions
            </>
          ) : (
            <>
              <ChevronUp className="w-4 h-4" /> Show suggestions
            </>
          )}
        </Button>
      </div>

      <div
        className={`transition-all duration-300 overflow-hidden ${
          showSuggestions ? "max-h-[500px] opacity-100 mt-4" : "max-h-0 opacity-0"
        }`}
      >
        <div className="rounded-2xl bg-muted/40 p-4 shadow-inner backdrop-blur border border-border mt-2">
          <Tabs defaultValue={activeCategory} onValueChange={onActiveCategoryChange}>
            <TabsList className="mb-3 w-full justify-start overflow-x-auto rounded-full bg-background/60 p-1 shadow-sm">
              <TabsTrigger value="all" className="text-xs">
                All
              </TabsTrigger>

              <TabsTrigger value="tax" className="text-xs">
                Tax
              </TabsTrigger>

              <TabsTrigger value="sector" className="text-xs">
                Workflows
              </TabsTrigger>
            </TabsList>

            {Object.entries(suggestions).map(([key, list]) => (
              <TabsContent key={key} value={key} className="mt-0 flex flex-wrap gap-2">
                {list.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="secondary"
                    size="sm"
                    className="text-xs shadow-sm"
                    onClick={() => onSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
            ))}
          </Tabs>
        </div>
      </div>
    </div>

    {/* Chat Utility Buttons */}

    <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
      <Button
        variant="ghost"
        size="sm"
        onClick={onCopyConversation}
        className="rounded-full bg-white/80 px-4 py-2 text-sm text-muted-foreground shadow-sm backdrop-blur transition hover:bg-white hover:text-foreground"
      >
        {isCopied ? <Check className="mr-2 h-4 w-4" /> : <Copy className="mr-2 h-4 w-4" />}

        {isCopied ? "Copied" : "Copy conversation"}
      </Button>

      <Button
        variant="ghost"
        size="sm"
        onClick={onToggleClientContext}
        className={`rounded-full px-4 py-2 text-sm shadow-sm backdrop-blur transition ${
          clientContextEnabled
            ? "bg-sky-500 text-white hover:bg-sky-600"
            : "bg-white/80 text-muted-foreground hover:bg-white hover:text-foreground"
        }`}
        title="Force local client KB context"
      >
        <BookOpen className="mr-2 h-4 w-4" />
        {clientContextEnabled ? "Client Context On" : "Client Context"}
      </Button>

      <Button
        variant="ghost"
        size="sm"
        onClick={onClearConversation}
        className="rounded-full bg-white/80 px-4 py-2 text-sm text-muted-foreground shadow-sm backdrop-blur transition hover:bg-white hover:text-foreground"
      >
        <Trash2 className="mr-2 h-4 w-4" />
        Clear conversation
      </Button>

      <Button
        variant="ghost"
        size="sm"
        onClick={onToggleWebSearch}
        disabled={deepResearchEnabled}
        className={`rounded-full px-4 py-2 text-sm shadow-sm backdrop-blur transition ${
          webSearchEnabled
            ? "bg-sky-500 text-white hover:bg-sky-600"
            : "bg-white/80 text-muted-foreground hover:bg-white hover:text-foreground"
        }`}
        title="Enable web search capabilities"
      >
        <Search className="mr-2 h-4 w-4" />

        {webSearchEnabled ? "Web Search Enabled" : "Search the Web"}
      </Button>

      <Button
        variant="ghost"
        size="sm"
        onClick={onExportToPdf}
        disabled={isExportingPdf || messageCount <= 1}
        className="rounded-full bg-white/80 px-4 py-2 text-sm text-muted-foreground shadow-sm backdrop-blur transition hover:bg-white hover:text-foreground disabled:opacity-60"
      >
        <FileDown className="mr-2 h-4 w-4" />

        {isExportingPdf ? "Exporting..." : "Export to PDF"}
      </Button>

      {planPresentationMode ? (
        <>
          <Button
            variant="ghost"
            size="sm"
            onClick={onPreviewPowerPoint}
            disabled={!hasCurrentPlan || slidesCount === 0}
            className="rounded-full bg-white/80 px-4 py-2 text-sm text-muted-foreground shadow-sm backdrop-blur transition hover:bg-white hover:text-foreground disabled:opacity-60"
          >
            <Eye className="mr-2 h-4 w-4" />
            Preview Slides
          </Button>

          <Button
            variant="ghost"
            size="sm"
            onClick={onDownloadPowerPoint}
            disabled={!hasCurrentPlan || slidesCount === 0 || isDownloadingPpt}
            className="rounded-full bg-white/80 px-4 py-2 text-sm text-muted-foreground shadow-sm backdrop-blur transition hover:bg-white hover:text-foreground disabled:opacity-60"
          >
            <Download className="mr-2 h-4 w-4" />

            {isDownloadingPpt ? "Preparing..." : "Download PPTX"}
          </Button>
        </>
      ) : null}
    </div>
  </div>
);

export const ChatInputSection = memo(ChatInputSectionComponent);
