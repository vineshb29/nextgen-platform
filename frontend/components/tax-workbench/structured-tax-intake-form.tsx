"use client"

import { ClipboardList } from "lucide-react"

import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import {
  OUTPUT_AUDIENCES,
  REVIEW_LEVELS,
  SOURCE_HIERARCHY,
  TAX_TOPIC_CATEGORIES,
  WORK_PRODUCT_TYPES,
  type TaxWorkbenchIntake,
} from "@/lib/tax-workbench"

type Props = {
  intake: TaxWorkbenchIntake
  onChange: (next: TaxWorkbenchIntake) => void
  mode?: "memo" | "document" | "presentation"
  compact?: boolean
}

const languages = ["English", "Dutch", "English with Dutch legal references", "Dutch with English executive summary"]
const technicalDepths = [
  "Concise practical answer",
  "Detailed tax technical analysis",
  "Partner review depth",
  "Client executive summary",
]

export function StructuredTaxIntakeForm({ intake, onChange, mode = "memo", compact = false }: Props) {
  const patch = (key: keyof TaxWorkbenchIntake, value: string) => {
    onChange({ ...intake, [key]: value })
  }

  return (
    <section className="space-y-5 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-md bg-sky-50 text-sky-700">
          <ClipboardList className="h-5 w-5" />
        </div>
        <div>
          <h2 className="text-lg font-semibold text-slate-950">Structured tax intake</h2>
          <p className="text-sm text-slate-600">
            Capture the tax frame before drafting so the output can self-check jurisdiction, period, facts, sources, and audience.
          </p>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <div className="space-y-1.5">
          <Label>Work product</Label>
          <Select value={intake.workProductType} onValueChange={(value) => patch("workProductType", value)}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {WORK_PRODUCT_TYPES.map((type) => (
                <SelectItem key={type} value={type}>
                  {type}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label>Tax area</Label>
          <Select value={intake.taxArea} onValueChange={(value) => patch("taxArea", value)}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {TAX_TOPIC_CATEGORIES.map((category) => (
                <SelectItem key={category.id} value={category.id}>
                  {category.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label>Jurisdiction</Label>
          <Input value={intake.jurisdiction} onChange={(event) => patch("jurisdiction", event.target.value)} />
        </div>

        <div className="space-y-1.5">
          <Label>Tax period / transaction date</Label>
          <Input
            placeholder="FY2025, 2026 transaction, return year..."
            value={intake.taxPeriod}
            onChange={(event) => patch("taxPeriod", event.target.value)}
          />
        </div>

        {mode === "presentation" ? (
          <div className="space-y-1.5">
            <Label>Number of slides</Label>
            <Input
              type="number"
              min={4}
              max={20}
              value={intake.slideCount}
              onChange={(event) => patch("slideCount", event.target.value)}
            />
          </div>
        ) : null}
      </div>

      {compact ? (
        <details className="rounded-md border border-slate-200 bg-slate-50 p-3">
          <summary className="cursor-pointer text-sm font-medium text-slate-800">More memo settings</summary>
          <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <ExtraFields intake={intake} patch={patch} />
          </div>
        </details>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          <ExtraFields intake={intake} patch={patch} />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-1.5">
          <Label>Client facts</Label>
          <Textarea
            className="min-h-[140px]"
            placeholder="Known facts, transaction steps, parties, dates, amounts, documents reviewed..."
            value={intake.clientFacts}
            onChange={(event) => patch("clientFacts", event.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label>Assumptions</Label>
          <Textarea
            className="min-h-[140px]"
            placeholder="Assumptions about facts, law, source currency, client-provided information..."
            value={intake.assumptions}
            onChange={(event) => patch("assumptions", event.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label>Missing facts / open points</Label>
          <Textarea
            className="min-h-[120px]"
            placeholder="Facts that could change the conclusion and should be requested from the client..."
            value={intake.missingFacts}
            onChange={(event) => patch("missingFacts", event.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label>Intended use</Label>
          <Textarea
            className="min-h-[120px]"
            placeholder="What the Company professional wants to do with this output..."
            value={intake.intendedUse}
            onChange={(event) => patch("intendedUse", event.target.value)}
          />
        </div>
      </div>

      <div className="space-y-1.5">
        <Label>Source basis</Label>
        <Textarea
          className="min-h-[90px]"
          value={intake.sourceBasis}
          onChange={(event) => patch("sourceBasis", event.target.value)}
        />
        <p className="text-xs text-slate-500">
          Source hierarchy to preserve: {SOURCE_HIERARCHY.slice(0, 6).join(" -> ")}.
        </p>
      </div>
    </section>
  )
}

function ExtraFields({
  intake,
  patch,
}: {
  intake: TaxWorkbenchIntake
  patch: (key: keyof TaxWorkbenchIntake, value: string) => void
}) {
  return (
    <>
      <div className="space-y-1.5">
        <Label>Taxpayer type</Label>
        <Input placeholder="BV, NV, fund, PE..." value={intake.taxpayerType} onChange={(event) => patch("taxpayerType", event.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label>Entity type</Label>
        <Input placeholder="Holding BV, branch..." value={intake.entityType} onChange={(event) => patch("entityType", event.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label>Transaction type</Label>
        <Input placeholder="Dividend, acquisition..." value={intake.transactionType} onChange={(event) => patch("transactionType", event.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label>Relevant countries</Label>
        <Input value={intake.relevantCountries} onChange={(event) => patch("relevantCountries", event.target.value)} />
      </div>
      <div className="space-y-1.5">
        <Label>Audience</Label>
        <Select value={intake.outputAudience} onValueChange={(value) => patch("outputAudience", value)}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent>{OUTPUT_AUDIENCES.map((audience) => <SelectItem key={audience} value={audience}>{audience}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label>Desired language</Label>
        <Select value={intake.desiredLanguage} onValueChange={(value) => patch("desiredLanguage", value)}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent>{languages.map((language) => <SelectItem key={language} value={language}>{language}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label>Review level</Label>
        <Select value={intake.reviewLevel} onValueChange={(value) => patch("reviewLevel", value)}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent>{REVIEW_LEVELS.map((level) => <SelectItem key={level} value={level}>{level}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <div className="space-y-1.5">
        <Label>Technical depth</Label>
        <Select value={intake.technicalDepth} onValueChange={(value) => patch("technicalDepth", value)}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent>{technicalDepths.map((depth) => <SelectItem key={depth} value={depth}>{depth}</SelectItem>)}</SelectContent>
        </Select>
      </div>
    </>
  )
}
