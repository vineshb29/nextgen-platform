"use client"
export const dynamic = "force-static"

import { useMemo, useState } from "react"
import { useRouter } from "next/navigation"
import { useUser } from "@clerk/nextjs"
import { ArrowLeft, BookOpen, Copy, Loader2, Save, Sparkles } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { useToast } from "@/hooks/use-toast"
import { useAuth } from "@/contexts/auth-context"
import { savePrompt, type PromptBuilderState, type SavedPromptCategory } from "@/lib/prompt-library"

const initialState: PromptBuilderState = {
  scenarioName: "",
  objective: "",
  taxArea: "Corporate tax",
  jurisdiction: "Netherlands",
  deliverable: "Advisory memo",
  tone: "Client-ready and practical",
  facts: "",
  constraints: "",
  outputFormat: "Use clear headings, concise paragraphs, and a short action list.",
}

const categoryForTaxArea = (taxArea: string): SavedPromptCategory => {
  const normalized = taxArea.toLowerCase()
  if (normalized.includes("compliance") || normalized.includes("vat")) return "COMPLIANCE"
  if (normalized.includes("planning") || normalized.includes("restructuring")) return "TAX PLANNING"
  if (normalized.includes("report")) return "REPORTING"
  if (normalized.includes("corporate")) return "CORPORATE TAX"
  return "ADVISORY"
}

const buildPrompt = (state: PromptBuilderState) => {
  const scenario = state.scenarioName.trim() || "Tax advisory request"
  const objective = state.objective.trim() || "Assess the tax position and recommend practical next steps."
  const facts = state.facts.trim() || "[Add client facts, transaction details, dates, amounts, and entities here.]"
  const constraints = state.constraints.trim() || "State assumptions clearly and flag missing facts."

  return `You are a Company tax advisor. Prepare a ${state.deliverable.toLowerCase()} for the following tax scenario.

Scenario:
${scenario}

Objective:
${objective}

Tax area:
${state.taxArea}

Jurisdictional focus:
${state.jurisdiction}

Client facts and context:
${facts}

Constraints and review points:
${constraints}

Response style:
${state.tone}

Output requirements:
${state.outputFormat}

Include:
1. Key assumptions and missing facts.
2. Relevant Dutch, EU, treaty, or OECD tax considerations where applicable.
3. Risk assessment and client-ready recommendations.
4. Source/citation prompts for any legal or regulatory authority that should be verified before delivery.`
}

export default function PromptGeneratorPage() {
  const router = useRouter()
  const { toast } = useToast()
  const { user: clerkUser } = useUser()
  const { user: authUser } = useAuth()
  const effectiveUserId = clerkUser?.id ?? authUser?.id ?? null

  const [state, setState] = useState<PromptBuilderState>(initialState)
  const [title, setTitle] = useState("")
  const [description, setDescription] = useState("")
  const [isSaving, setIsSaving] = useState(false)

  const generatedPrompt = useMemo(() => buildPrompt(state), [state])
  const category = categoryForTaxArea(state.taxArea)
  const tags = useMemo(
    () =>
      [state.taxArea, state.jurisdiction, state.deliverable]
        .map((item) => item.trim().toLowerCase())
        .filter(Boolean),
    [state.taxArea, state.jurisdiction, state.deliverable],
  )

  const updateField = (field: keyof PromptBuilderState, value: string) => {
    setState((current) => ({ ...current, [field]: value }))
  }

  const handleSave = async () => {
    if (!effectiveUserId) {
      toast({
        title: "Sign in required",
        description: "Prompts are saved to your account, so a Clerk user is required.",
        variant: "destructive",
      })
      return
    }

    const promptTitle = title.trim() || state.scenarioName.trim()
    if (!promptTitle) {
      toast({
        title: "Add a prompt title",
        description: "Use a short name so you can find this prompt in the library.",
        variant: "destructive",
      })
      return
    }

    setIsSaving(true)
    try {
      await savePrompt({
        userId: effectiveUserId,
        title: promptTitle,
        description: description.trim() || state.objective.trim() || "Tax prompt generated from the prompt builder.",
        category,
        tags,
        prompt: generatedPrompt,
        builderState: state,
      })
      toast({
        title: "Prompt saved",
        description: "It is now available in your Prompt Library.",
      })
      router.push("/dashboard/modules/fixed-prompts")
    } catch (error) {
      toast({
        title: "Save failed",
        description: error instanceof Error ? error.message : "The prompt could not be saved.",
        variant: "destructive",
      })
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-[1200px] flex-col gap-6">
      <div className="flex flex-col gap-4 border-b pb-5 md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-sky-600">Tax Prompt Generator</p>
          <h1 className="mt-1 text-3xl font-bold text-slate-950">Build reusable tax prompts</h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-600">
            Create focused Company tax prompts, then save them to your account-specific Prompt Library.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => router.push("/dashboard/modules/fixed-prompts")}>
            <BookOpen className="mr-2 h-4 w-4" />
            Prompt Library
          </Button>
          <Button variant="outline" onClick={() => router.push("/dashboard/modules")}>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Applications
          </Button>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,0.9fr)_minmax(420px,1.1fr)]">
        <Card className="border-slate-200">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <Sparkles className="h-5 w-5 text-sky-600" />
              Prompt inputs
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="prompt-title">Library title</Label>
              <Input id="prompt-title" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Dutch dividend withholding review" />
            </div>

            <div className="space-y-2">
              <Label htmlFor="scenario">Scenario name</Label>
              <Input id="scenario" value={state.scenarioName} onChange={(event) => updateField("scenarioName", event.target.value)} placeholder="Short client or tax scenario" />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2">
                <Label>Tax area</Label>
                <Select value={state.taxArea} onValueChange={(value) => updateField("taxArea", value)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Corporate tax">Corporate tax</SelectItem>
                    <SelectItem value="VAT compliance">VAT compliance</SelectItem>
                    <SelectItem value="Withholding tax">Withholding tax</SelectItem>
                    <SelectItem value="Transfer pricing">Transfer pricing</SelectItem>
                    <SelectItem value="Tax planning">Tax planning</SelectItem>
                    <SelectItem value="Tax reporting">Tax reporting</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="jurisdiction">Jurisdiction</Label>
                <Input id="jurisdiction" value={state.jurisdiction} onChange={(event) => updateField("jurisdiction", event.target.value)} />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2">
                <Label>Deliverable</Label>
                <Select value={state.deliverable} onValueChange={(value) => updateField("deliverable", value)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Advisory memo">Advisory memo</SelectItem>
                    <SelectItem value="Client email">Client email</SelectItem>
                    <SelectItem value="Risk assessment">Risk assessment</SelectItem>
                    <SelectItem value="Checklist">Checklist</SelectItem>
                    <SelectItem value="Meeting briefing">Meeting briefing</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label>Tone</Label>
                <Select value={state.tone} onValueChange={(value) => updateField("tone", value)}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Client-ready and practical">Client-ready</SelectItem>
                    <SelectItem value="Technical and detailed">Technical</SelectItem>
                    <SelectItem value="Concise partner briefing">Partner briefing</SelectItem>
                    <SelectItem value="Plain-English executive summary">Executive summary</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="objective">Objective</Label>
              <Textarea id="objective" value={state.objective} onChange={(event) => updateField("objective", event.target.value)} placeholder="What should the prompt help the user produce?" className="min-h-20" />
            </div>

            <div className="space-y-2">
              <Label htmlFor="facts">Facts and context</Label>
              <Textarea id="facts" value={state.facts} onChange={(event) => updateField("facts", event.target.value)} placeholder="Key facts the user should fill in before running the prompt" className="min-h-24" />
            </div>

            <div className="space-y-2">
              <Label htmlFor="constraints">Constraints and review points</Label>
              <Textarea id="constraints" value={state.constraints} onChange={(event) => updateField("constraints", event.target.value)} placeholder="Assumptions, missing facts, source checks, or risk areas" className="min-h-20" />
            </div>

            <div className="space-y-2">
              <Label htmlFor="description">Library description</Label>
              <Input id="description" value={description} onChange={(event) => setDescription(event.target.value)} placeholder="One sentence shown in the Prompt Library" />
            </div>
          </CardContent>
        </Card>

        <Card className="border-slate-200">
          <CardHeader className="flex flex-row items-start justify-between gap-3">
            <div>
              <CardTitle className="text-lg">Generated prompt</CardTitle>
              <p className="mt-1 text-sm text-slate-500">Review before saving. Saved prompts appear only for your account.</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => navigator.clipboard?.writeText(generatedPrompt)}>
              <Copy className="mr-2 h-4 w-4" />
              Copy
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            <Textarea value={generatedPrompt} readOnly className="min-h-[520px] font-mono text-xs leading-relaxed" />
            <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
              <div className="text-xs text-slate-500">
                Category: <span className="font-semibold text-slate-700">{category}</span> · Tags: {tags.join(", ")}
              </div>
              <Button onClick={handleSave} disabled={isSaving} className="bg-sky-600 text-white hover:bg-sky-700">
                {isSaving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
                Save to Prompt Library
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </main>
  )
}
