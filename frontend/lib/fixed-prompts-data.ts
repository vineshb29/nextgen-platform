export type FixedPromptCategory = "COMPLIANCE" | "TAX PLANNING" | "REPORTING" | "CORPORATE TAX" | "ADVISORY"

export type FixedPrompt = {
  id: string
  title: string
  description: string
  category: FixedPromptCategory
  tags: string[]
  prompt: string
}

export const fixedPrompts: FixedPrompt[] = [
  {
    id: "permanent-establishment-review",
    title: "Permanent Establishment Risk Review",
    description: "Assess the risk of creating a permanent establishment in a new jurisdiction.",
    category: "TAX PLANNING",
    tags: ["permanent establishment", "international tax", "risk"],
    prompt: `A client is deploying a sales team into a new jurisdiction.
Evaluate the permanent establishment risk by:
1. summarising relevant treaty articles
2. listing factual questions we must ask the client
3. providing risk mitigation actions.

Respond using numbered sections with concise bullet points.`,
  },
  {
    id: "vat-gap-analysis",
    title: "VAT Control Gap Analysis",
    description: "Highlight weaknesses in the client's VAT compliance controls.",
    category: "REPORTING",
    tags: ["vat", "controls", "compliance"],
    prompt: `Review the client's VAT process based on the following stages:
- transaction capture
- tax determination
- filing and payment
- reconciliations

For each stage, outline typical control weaknesses, recommended tests, and remediation steps. Present the answer as bullet lists grouped by stage.`,
  },
  {
    id: "loss-utilisation-plan",
    title: "Carry-Forward Loss Utilisation Plan",
    description: "Design a plan to utilise tax losses before they expire.",
    category: "CORPORATE TAX",
    tags: ["losses", "planning", "corporate tax"],
    prompt: `Prepare a three year plan showing how to utilise carry-forward tax losses that expire in five years.
Include:
- assumptions and constraints
- modelling approach
- recommended actions (e.g. group relief, asset disposals, financing adjustments)

Return the output as three sections with short paragraphs.`,
  },
  {
    id: "stakeholder-briefing",
    title: "Stakeholder Briefing Draft",
    description: "Draft a briefing note for internal stakeholders on a tax development.",
    category: "ADVISORY",
    tags: ["communication", "briefing", "stakeholders"],
    prompt: `Draft a one-page briefing for senior stakeholders about a recent OECD tax guidance update.
Structure the note as:
1. Executive summary (3 bullet points)
2. Impact assessment by business unit
3. Immediate recommended actions
4. Open questions for leadership.`,
  },
  {
    id: "tax-review-alert",
    title: "Tax Review Monitoring Alert",
    description: "Generate a monitoring alert for quarterly tax reviews.",
    category: "COMPLIANCE",
    tags: ["transfer pricing", "monitoring", "alerts"],
    prompt: `Compose a monitoring alert that the tax team can send to local controllers each quarter.
Include:
- purpose of the alert
- key thresholds or KPIs to review
- documentation reminders
- escalation path if variances are identified.

Write the alert in a professional tone with short paragraphs.`,
  },
]
