"use client";

import Link from "next/link";
import { useRef, useState, type ChangeEvent, type DragEvent, type FormEvent } from "react";
import {
  ArrowLeft,
  Check,
  ChevronDown,
  Download,
  FilePlus2,
  Loader2,
  Paperclip,
  Presentation,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { API_ROOT } from "@/lib/api-config";
import { generateAndDownloadPowerPoint } from "@/lib/ppt-service";

function filenamePrefix(title: string) {
  return (title || "COMPANY_Presentation").replace(/[^a-z0-9]+/gi, "_").replace(/^_+|_+$/g, "") || "COMPANY_Presentation";
}

const outputItems = [
  "Editable .pptx file",
  "Professional slide layouts and styling",
  "Consistent branding and formatting",
  "Charts and visuals where relevant",
  "Executive-ready content structure",
];

const tips = [
  "Be specific about your audience and objective.",
  "Outline the key sections or flow you want.",
  "Include data points, dates, and sources.",
  "Attach relevant documents or previous outputs.",
];

type AttachedDeckFile = {
  name: string;
  size: number;
  content: string;
};

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;

function formatBytes(size: number) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export default function SlideGeneratorPage() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [title, setTitle] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [slideCount, setSlideCount] = useState("8");
  const [message, setMessage] = useState("");
  const [context, setContext] = useState("");
  const [attachedFiles, setAttachedFiles] = useState<AttachedDeckFile[]>([]);
  const [isDragActive, setIsDragActive] = useState(false);
  const [isParsingFiles, setIsParsingFiles] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [status, setStatus] = useState<"idle" | "success" | "error">("idle");
  const [statusMessage, setStatusMessage] = useState("");

  async function processFiles(files: File[]) {
    if (!files.length) return;

    const oversized = files.find((file) => file.size > MAX_FILE_SIZE_BYTES);
    if (oversized) {
      setStatus("error");
      setStatusMessage(`${oversized.name} is larger than 20MB.`);
      return;
    }

    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));
    setIsParsingFiles(true);
    setStatus("idle");
    setStatusMessage("");

    try {
      const response = await fetch(`${API_ROOT}/chat/parse-attachments`, {
        method: "POST",
        body: formData,
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload?.detail || "Could not parse attachments.");
      }

      const parsed = Array.isArray(payload?.attachments) ? payload.attachments : [];
      const nextFiles = parsed
        .map((item: { name?: string; content?: string; size?: number }, index: number) => ({
          name: item.name || files[index]?.name || `Attachment ${index + 1}`,
          size: typeof item.size === "number" ? item.size : files[index]?.size || 0,
          content: item.content || "",
        }))
        .filter((item: AttachedDeckFile) => item.content.trim().length > 0);

      if (!nextFiles.length) {
        throw new Error("No readable text was found in the selected files.");
      }

      setAttachedFiles((previous) => [...previous, ...nextFiles]);
      if (payload?.errors?.length) {
        setStatus("error");
        setStatusMessage(payload.errors.join(" "));
      }
    } catch (error) {
      setStatus("error");
      setStatusMessage(error instanceof Error ? error.message : "Could not attach files.");
    } finally {
      setIsParsingFiles(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  function handleFileInputChange(event: ChangeEvent<HTMLInputElement>) {
    void processFiles(Array.from(event.target.files || []));
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragActive(false);
    void processFiles(Array.from(event.dataTransfer.files || []));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsGenerating(true);
    setStatus("idle");
    setStatusMessage("");

    try {
      await generateAndDownloadPowerPoint(
        {
          title: title || "Company Presentation",
          subtitle: subtitle || undefined,
          domain: "Tax",
          desired_slide_count: Number(slideCount),
          message: [
            message,
            context ? `Additional context:\n${context}` : "",
            attachedFiles.length
              ? `Attached context:\n${attachedFiles.map((file) => `### ${file.name}\n${file.content}`).join("\n\n")}`
              : "",
          ].filter(Boolean).join("\n\n"),
          history: context ? [{ role: "user", content: context }] : [],
          attachments: attachedFiles.map((file) => file.content),
        },
        filenamePrefix(title),
      );
      setStatus("success");
      setStatusMessage("PowerPoint generated and downloaded.");
    } catch (error) {
      setStatus("error");
      setStatusMessage(error instanceof Error ? error.message : "The PowerPoint could not be generated.");
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-[1500px] flex-col gap-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" asChild>
          <Link href="/dashboard/modules" aria-label="Back to Applications">
            <ArrowLeft className="h-4 w-4" />
          </Link>
        </Button>
        <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
          <Presentation className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm text-slate-500">Applications</p>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-950">Presentation Builder</h1>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="grid gap-7 xl:grid-cols-[minmax(0,1fr)_500px]">
        <Card className="overflow-hidden border-slate-200 shadow-sm">
          <CardHeader className="p-8">
            <div className="flex gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                <Presentation className="h-6 w-6" />
              </div>
              <div>
                <CardTitle className="text-2xl">Deck brief</CardTitle>
                <CardDescription>Provide the details and context to generate your slides.</CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-7 px-8 pb-8">
            <section className="space-y-4">
              <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">Basic details</h2>
              <div className="grid gap-5 md:grid-cols-2">
                <div className="grid gap-2">
                  <Label htmlFor="deck-title">Deck title <span className="text-red-500">*</span></Label>
                  <Input id="deck-title" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Pillar Two impact assessment" />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="deck-subtitle">Subtitle</Label>
                  <Input id="deck-subtitle" value={subtitle} onChange={(event) => setSubtitle(event.target.value)} placeholder="Prepared for leadership review" />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="slide-count">Slide count <span className="text-red-500">*</span></Label>
                  <Select value={slideCount} onValueChange={setSlideCount}>
                    <SelectTrigger id="slide-count" className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="5">5 slides</SelectItem>
                      <SelectItem value="8">8 slides</SelectItem>
                      <SelectItem value="10">10 slides</SelectItem>
                      <SelectItem value="12">12 slides</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </section>

            <section className="space-y-3">
              <div>
                <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">Presentation request</h2>
                <p className="text-sm text-slate-600">Describe the audience, core message, structure, and key points for the deck.</p>
              </div>
              <Textarea
                id="deck-message"
                required
                maxLength={6000}
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Senior leadership and CFO audience. Focus on Pillar Two rules, our exposure analysis, key risks, and recommended next steps."
                className="min-h-32 resize-y"
              />
              <p className="text-right text-xs text-slate-500">{message.length} / 6000</p>
            </section>

            <section className="space-y-3">
              <div>
                <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">Supporting context (optional)</h2>
                <p className="text-sm text-slate-600">Add any relevant context, research notes, client facts, or prior outputs.</p>
              </div>
              <Textarea
                id="deck-context"
                maxLength={10000}
                value={context}
                onChange={(event) => setContext(event.target.value)}
                placeholder="Includes QDMTT election in DE and NL, consolidated revenue EUR850m, effective tax rate ~15%."
                className="min-h-32 resize-y"
              />
              <p className="text-right text-xs text-slate-500">{context.length} / 10000</p>
            </section>

            <div
              onDragEnter={(event) => {
                event.preventDefault();
                setIsDragActive(true);
              }}
              onDragOver={(event) => {
                event.preventDefault();
                setIsDragActive(true);
              }}
              onDragLeave={(event) => {
                event.preventDefault();
                setIsDragActive(false);
              }}
              onDrop={handleDrop}
              className={`rounded-lg border px-4 py-4 transition ${
                isDragActive
                  ? "border-blue-400 bg-blue-50"
                  : "border-slate-200 bg-slate-50"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".pdf,.doc,.docx,.xls,.xlsx,.txt,.csv,.md"
                className="sr-only"
                onChange={handleFileInputChange}
              />
              <div className="flex items-center gap-4">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-100 text-blue-600">
                  {isParsingFiles ? <Loader2 className="h-5 w-5 animate-spin" /> : <Paperclip className="h-5 w-5" />}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-slate-900">Attach files <span className="font-normal text-slate-500">(optional)</span></p>
                  <p className="text-sm text-slate-600">
                    Drag and drop or{" "}
                    <button
                      type="button"
                      className="font-medium text-blue-600 hover:text-blue-700"
                      onClick={() => fileInputRef.current?.click()}
                      disabled={isParsingFiles}
                    >
                      browse
                    </button>
                  </p>
                </div>
                <p className="hidden text-right text-xs text-slate-500 md:block">Supports PDF, DOCX, XLSX, TXT<br />Max 20MB per file</p>
              </div>

              {attachedFiles.length > 0 ? (
                <div className="mt-3 grid gap-2">
                  {attachedFiles.map((file, index) => (
                    <div key={`${file.name}-${index}`} className="flex items-center justify-between gap-3 rounded-md border border-slate-200 bg-white px-3 py-2 text-sm">
                      <div className="min-w-0">
                        <p className="truncate font-medium text-slate-900">{file.name}</p>
                        <p className="text-xs text-slate-500">{formatBytes(file.size)} attached as deck context</p>
                      </div>
                      <button
                        type="button"
                        aria-label={`Remove ${file.name}`}
                        className="rounded-full p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                        onClick={() => setAttachedFiles((previous) => previous.filter((_, fileIndex) => fileIndex !== index))}
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>

            <div className="flex items-center justify-between border-t pt-5">
              <p className="text-sm text-slate-500">
                Context files are included in the deck brief.
              </p>
              <Button type="submit" disabled={isGenerating || !message.trim()} className="min-w-48 bg-blue-600 text-white hover:bg-blue-700">
                {isGenerating ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Sparkles className="mr-2 h-4 w-4" />}
                Generate deck
              </Button>
            </div>
          </CardContent>
        </Card>

        <aside className="flex flex-col gap-5">
          <Card className="border-slate-200 shadow-sm">
            <CardHeader className="flex flex-row gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                <FilePlus2 className="h-6 w-6" />
              </div>
              <div>
                <CardTitle>Output</CardTitle>
                <CardDescription>Downloads an editable .pptx file for PowerPoint.</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-5">
              <Button type="submit" disabled={isGenerating || !message.trim()} className="h-11 w-full bg-blue-600 text-white hover:bg-blue-700">
                {isGenerating ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />}
                Generate deck
              </Button>
              <div className="flex gap-3 rounded-lg border border-blue-100 bg-blue-50 p-4 text-sm text-slate-600">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-blue-600" />
                <div>
                  <p className="font-semibold text-blue-700">Secure & private</p>
                  <p>Your inputs are used only for this request and are not stored for training.</p>
                </div>
              </div>
              {status !== "idle" ? (
                <Alert variant={status === "error" ? "destructive" : "default"}>
                  <AlertTitle>{status === "error" ? "Generation failed" : "Deck ready"}</AlertTitle>
                  <AlertDescription>{statusMessage}</AlertDescription>
                </Alert>
              ) : null}
            </CardContent>
          </Card>

          <Card className="border-slate-200 shadow-sm">
            <CardHeader>
              <CardTitle>What you'll get</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {outputItems.map((item) => (
                <p key={item} className="flex items-center gap-3 text-sm text-slate-600">
                  <Check className="h-4 w-4 text-blue-600" />
                  {item}
                </p>
              ))}
            </CardContent>
          </Card>

          <Card className="border-blue-100 bg-blue-50/70 shadow-sm">
            <CardHeader>
              <CardTitle>Tips for best results</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {tips.map((item) => (
                <p key={item} className="flex items-center gap-3 text-sm text-slate-600">
                  <Check className="h-4 w-4 text-blue-600" />
                  {item}
                </p>
              ))}
            </CardContent>
          </Card>
        </aside>
      </form>

      {isGenerating ? (
        <div className="fixed inset-0 z-50 grid place-items-center bg-white/70 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-blue-100 bg-white p-6 text-center shadow-xl">
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-blue-50">
              <Loader2 className="h-7 w-7 animate-spin text-blue-600" />
            </div>
            <p className="font-semibold text-slate-950">Building your deck</p>
            <p className="mt-1 text-sm text-slate-600">Structuring slides and applying Company styling.</p>
            <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div className="h-full w-1/2 animate-[pulse_1.2s_ease-in-out_infinite] rounded-full bg-blue-500" />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
