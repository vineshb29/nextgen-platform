export type QualityStatus = "pass" | "warning" | "fail" | "not_checked"

export type ReadinessLevel =
  | "brainstorming_only"
  | "internal_working_draft"
  | "ready_for_senior_review"
  | "client_facing_draft"
  | "not_suitable_for_use"

export type TaxTopicCategory = {
  id: string
  label: string
  topics: string[]
}

export type TaxWorkbenchIntake = {
  workProductType: string
  jurisdiction: string
  taxPeriod: string
  taxArea: string
  taxpayerType: string
  entityType: string
  transactionType: string
  relevantCountries: string
  clientFacts: string
  assumptions: string
  missingFacts: string
  sourceBasis: string
  outputAudience: string
  intendedUse: string
  desiredLanguage: string
  reviewLevel: string
  technicalDepth?: string
  slideCount?: string
}

export const DEFAULT_TAX_INTAKE: TaxWorkbenchIntake = {
  workProductType: "Technical memo",
  jurisdiction: "Netherlands",
  taxPeriod: "",
  taxArea: "dutch_cit",
  taxpayerType: "",
  entityType: "",
  transactionType: "",
  relevantCountries: "Netherlands",
  clientFacts: "",
  assumptions: "",
  missingFacts: "",
  sourceBasis: "Uploaded matter documents, Knowledge Hub, and approved official/internal tax sources",
  outputAudience: "Senior manager / partner review",
  intendedUse: "",
  desiredLanguage: "English",
  reviewLevel: "Ready for senior review",
  technicalDepth: "Detailed tax technical analysis",
  slideCount: "8",
}

export type QualityGateItem = {
  id: string
  label: string
  status: QualityStatus
  detail: string
}

export type QualityGateResult = {
  readiness: ReadinessLevel
  summary: string
  items: QualityGateItem[]
  seniorReviewTriggers: string[]
}

const isFilled = (value?: string) => Boolean(value && value.trim().length > 0)

const hasEnoughDetail = (value?: string, minWords = 8) =>
  Boolean(value && value.trim().split(/\s+/).filter(Boolean).length >= minWords)

export const TAX_TOPIC_CATEGORIES: TaxTopicCategory[] = [
  {
    id: "dutch_cit",
    label: "Dutch Corporate Income Tax",
    topics: [
      "taxable profit determination",
      "fiscal unity",
      "participation exemption",
      "innovation box",
      "liquidation loss rules",
      "object exemption for foreign permanent establishments",
      "earnings stripping rules",
      "interest deduction limitations",
      "anti-base erosion rules",
      "hybrid mismatch rules",
      "loss compensation",
      "fiscal reserves",
      "depreciation rules",
      "restructuring facilities",
      "merger and demerger facilities",
      "debt/equity qualification",
      "non-businesslike loans",
      "permanent establishment profit allocation",
      "substance and beneficial ownership",
      "anti-abuse provisions",
      "tax attributes in transactions",
      "fund and real estate holding structures",
    ],
  },
  {
    id: "withholding_tax",
    label: "Dividend and Other Withholding Taxes",
    topics: [
      "Dutch dividend withholding tax",
      "conditional withholding tax on interest and royalties",
      "withholding tax on dividends to low-tax jurisdictions",
      "beneficial ownership",
      "anti-abuse rules",
      "treaty relief",
      "EU Parent-Subsidiary Directive relief",
      "domestic exemptions",
      "refund and exemption procedures",
      "substance requirements",
      "conduit company risk",
      "hybrid entity issues",
      "dividend distributions",
      "deemed distributions",
      "share buybacks",
      "capital repayments",
      "liquidation distributions",
      "related-party payment analysis",
    ],
  },
  {
    id: "vat_indirect_tax",
    label: "VAT and Indirect Tax",
    topics: [
      "Dutch VAT treatment analysis",
      "EU VAT rules",
      "place of supply of goods",
      "place of supply of services",
      "fixed establishment",
      "VAT taxable person status",
      "VAT grouping",
      "VAT exemption analysis",
      "financial services exemptions",
      "insurance exemptions",
      "healthcare and education exemptions",
      "real estate VAT",
      "transfer of going concern",
      "input VAT recovery",
      "pro rata calculation",
      "reverse charge mechanism",
      "intra-Community supplies and acquisitions",
      "chain transactions",
      "call-off stock",
      "distance sales",
      "OSS and IOSS",
      "import and export VAT",
      "VAT invoicing requirements",
      "VAT audit support",
    ],
  },
  {
    id: "transfer_pricing",
    label: "Transfer Pricing",
    topics: [
      "master file",
      "local file",
      "country-by-country reporting",
      "functional analysis",
      "DEMPE analysis",
      "comparability analysis",
      "benchmarking",
      "intercompany services",
      "management fees",
      "cost contribution arrangements",
      "intra-group financing",
      "cash pooling",
      "guarantees",
      "intellectual property transactions",
      "business restructurings",
      "limited-risk distributor models",
      "contract manufacturer models",
      "principal structures",
      "hard-to-value intangibles",
      "year-end true-ups",
      "APAs and MAP procedures",
      "TP audit defense",
    ],
  },
  {
    id: "international_tax",
    label: "International Tax and Treaties",
    topics: [
      "tax treaty interpretation",
      "residence tie-breaker rules",
      "permanent establishment analysis",
      "dependent agent PE",
      "fixed place of business PE",
      "construction PE",
      "profit attribution",
      "treaty entitlement",
      "limitation on benefits",
      "principal purpose test",
      "beneficial ownership",
      "hybrid and transparent entities",
      "cross-border reorganizations",
      "foreign tax credits",
      "double tax relief",
      "cross-border financing",
      "cross-border licensing",
      "OECD Model Convention analysis",
      "Multilateral Instrument impact",
      "exit taxation",
      "migration of tax residence",
      "place of effective management",
    ],
  },
  {
    id: "eu_tax",
    label: "EU Tax Law",
    topics: [
      "Parent-Subsidiary Directive",
      "Interest and Royalties Directive",
      "Merger Directive",
      "Anti-Tax Avoidance Directive",
      "DAC6 and mandatory disclosure rules",
      "DAC7",
      "DAC8",
      "EU VAT Directive",
      "CJEU case law",
      "state aid tax issues",
      "fundamental freedoms",
      "abuse of law doctrine",
      "beneficial ownership developments",
      "EU public country-by-country reporting",
      "EU minimum taxation rules",
    ],
  },
  {
    id: "pillar_two",
    label: "Pillar Two and Global Minimum Tax",
    topics: [
      "Dutch Minimum Tax Act",
      "GloBE rules",
      "income inclusion rule",
      "undertaxed profits rule",
      "qualified domestic minimum top-up tax",
      "safe harbours",
      "transitional CbCR safe harbour",
      "substance-based income exclusion",
      "effective tax rate calculation",
      "covered taxes",
      "deferred tax accounting",
      "jurisdictional blending",
      "constituent entity identification",
      "excluded entities",
      "joint ventures",
      "investment funds",
      "permanent establishments",
      "data collection",
      "Pillar Two calculations",
      "Pillar Two disclosure",
    ],
  },
  {
    id: "employment_tax",
    label: "Wage Tax, Employment Tax and Global Mobility",
    topics: [
      "Dutch wage tax",
      "payroll withholding obligations",
      "employee versus contractor classification",
      "director remuneration",
      "management participation plans",
      "equity compensation",
      "stock options",
      "carried interest employment aspects",
      "30% ruling",
      "cross-border workers",
      "remote work",
      "social security coordination",
      "A1 certificates",
      "salary splits",
      "shadow payroll",
      "PE risk from employees",
      "benefits in kind",
      "company cars",
      "pension-related wage tax issues",
      "severance payments",
    ],
  },
  {
    id: "private_client",
    label: "Personal Income Tax and Private Client",
    topics: [
      "Box 1 income",
      "Box 2 substantial shareholding",
      "Box 3 savings and investments",
      "director-major shareholder issues",
      "owner-managed business structures",
      "mortgage interest deduction",
      "emigration and immigration",
      "double tax relief for individuals",
      "private investment structures",
      "family-owned businesses",
      "succession planning",
      "gifts and inheritance",
      "estate planning",
      "family foundations",
      "trusts and foreign legal arrangements",
      "high-net-worth individual planning",
    ],
  },
  {
    id: "ma_transaction_tax",
    label: "M&A Tax, Transaction Tax and Restructuring",
    topics: [
      "buy-side tax due diligence",
      "sell-side tax due diligence",
      "vendor assistance",
      "SPA tax clauses",
      "tax warranties and indemnities",
      "locked-box tax issues",
      "completion accounts tax issues",
      "transaction structuring",
      "acquisition financing",
      "interest deductibility",
      "fiscal unity impact",
      "loss utilization",
      "debt pushdown",
      "merger and demerger facilities",
      "asset deal versus share deal",
      "real estate transfer tax",
      "post-acquisition integration",
      "pre-sale restructuring",
      "management participation",
      "private equity and fund structures",
      "carve-outs",
      "step plans",
      "tax exposure quantification",
    ],
  },
  {
    id: "real_estate_tax",
    label: "Real Estate Tax",
    topics: [
      "real estate transfer tax",
      "VAT on real estate transactions",
      "transfer of going concern",
      "property development",
      "leasing structures",
      "property investment structures",
      "share deals involving real estate entities",
      "real estate-rich company rules",
      "RETT exemptions",
      "VAT and RETT concurrence",
      "real estate fiscal investment institutions",
      "building depreciation",
      "maintenance versus improvement costs",
      "local property taxes",
      "real estate funds",
    ],
  },
  {
    id: "customs_excise",
    label: "Customs, Excise and Trade-Related Tax",
    topics: [
      "customs duties",
      "customs valuation",
      "tariff classification",
      "origin of goods",
      "preferential origin",
      "non-preferential origin",
      "import VAT",
      "excise duties",
      "energy taxes",
      "environmental taxes",
      "carbon border adjustment mechanism",
      "customs authorizations",
      "bonded warehouses",
      "inward processing",
      "outward processing",
      "customs compliance",
      "customs audits",
      "supply chain tax impact",
    ],
  },
  {
    id: "environmental_energy_tax",
    label: "Environmental and Energy Taxes",
    topics: [
      "energy tax",
      "surcharge for sustainable energy",
      "carbon-related taxes",
      "waste tax",
      "water taxes",
      "airline tax",
      "motor vehicle taxes",
      "environmental levies",
      "CBAM",
      "sustainability tax incentives",
      "energy investment allowance",
      "environmental investment allowance",
      "random depreciation of environmental investments",
    ],
  },
  {
    id: "tax_incentives",
    label: "Tax Incentives and Innovation",
    topics: [
      "innovation box",
      "WBSO",
      "R&D wage tax credit",
      "energy investment allowance",
      "environmental investment allowance",
      "small-scale investment allowance",
      "arbitrary depreciation schemes",
      "regional incentives",
      "EU grants with tax interaction",
      "IP ownership and tax treatment",
      "R&D documentation",
    ],
  },
  {
    id: "tax_accounting",
    label: "Tax Accounting and Reporting",
    topics: [
      "current tax position",
      "deferred tax assets",
      "deferred tax liabilities",
      "uncertain tax positions",
      "effective tax rate reconciliation",
      "tax provisioning",
      "IFRS tax accounting",
      "Dutch GAAP tax accounting",
      "audit support",
      "tax disclosures",
      "Pillar Two accounting impact",
      "valuation allowance",
      "tax risk reporting",
      "tax control framework",
      "tax reporting packages",
    ],
  },
  {
    id: "compliance_filing",
    label: "Tax Compliance and Filing Support",
    topics: [
      "corporate income tax return support",
      "VAT return support",
      "dividend withholding tax filings",
      "wage tax filing support",
      "Pillar Two filing preparation",
      "DAC6 reporting",
      "country-by-country reporting",
      "transfer pricing documentation deadlines",
      "tax payment deadlines",
      "provisional assessments",
      "final assessments",
      "objections and appeals",
      "penalty mitigation",
      "filing position documentation",
      "return review checklist",
    ],
  },
  {
    id: "controversy",
    label: "Tax Controversy, Audit Defense and Procedural Tax",
    topics: [
      "tax audit response",
      "Dutch tax authority information requests",
      "tax authority correspondence",
      "voluntary disclosure",
      "objection procedures",
      "appeal procedures",
      "penalty defense",
      "interest calculations",
      "settlement discussions",
      "advance tax rulings",
      "advance pricing agreements",
      "horizontal monitoring",
      "litigation support",
      "evidence gathering",
      "procedural deadlines",
      "burden of proof",
    ],
  },
  {
    id: "governance_risk",
    label: "Governance, Risk and Tax Control Frameworks",
    topics: [
      "tax strategy",
      "tax policy",
      "tax risk management",
      "tax control framework",
      "horizontal monitoring",
      "governance documentation",
      "process controls",
      "tax assurance",
      "board reporting",
      "tax transparency reporting",
      "public tax strategy",
      "ESG tax transparency",
      "tax risk registers",
      "control testing",
      "remediation plans",
    ],
  },
  {
    id: "sector_tax",
    label: "Sector-Specific Tax",
    topics: [
      "real estate",
      "private equity",
      "funds",
      "financial services",
      "insurance",
      "healthcare",
      "education",
      "technology",
      "software and SaaS",
      "manufacturing",
      "logistics",
      "retail",
      "e-commerce",
      "energy and renewables",
      "construction",
      "agriculture",
      "charities and non-profits",
      "public sector",
      "family businesses",
      "start-ups and scale-ups",
    ],
  },
  {
    id: "entity_classification",
    label: "Cross-Border and Entity Classification",
    topics: [
      "Dutch entity classification",
      "foreign entity classification",
      "transparent versus opaque entities",
      "partnerships",
      "CV/BV structures",
      "funds",
      "cooperatives",
      "foundations",
      "trusts",
      "hybrid entities",
      "reverse hybrids",
      "disregarded entities",
      "check-the-box interaction",
      "tax residence",
      "place of effective management",
      "permanent establishment creation",
    ],
  },
]

export const WORK_PRODUCT_TYPES = [
  "Technical memo",
  "Internal workpaper",
  "Senior manager / partner review draft",
  "Client-facing memo",
  "Client email",
  "Client information request",
  "Source summary",
  "Legal framework section",
  "Issue tree",
  "Tax risk matrix",
  "Due diligence finding",
  "SPA tax clause comment",
  "Tax authority response",
  "Filing position note",
  "Controversy strategy note",
  "Compliance checklist",
  "Board-level tax summary",
  "Training deck",
]

export const OUTPUT_AUDIENCES = [
  "Internal Company working note",
  "Senior manager / partner review",
  "Client-facing draft",
  "Client email",
  "Tax authority response",
  "Audit file support",
  "Due diligence report",
  "Board or executive audience",
]

export const SOURCE_HIERARCHY = [
  "Dutch legislation",
  "EU directives and regulations",
  "Tax treaties",
  "CJEU case law",
  "Dutch Supreme Court case law",
  "Lower court case law",
  "Dutch tax authority guidance",
  "Parliamentary history",
  "OECD guidance",
  "Company internal guidance",
  "Client documents",
  "External commentary",
]

export const REVIEW_LEVELS = [
  "Brainstorming only",
  "Internal working draft",
  "Ready for senior review",
  "Client-facing draft",
]

export const DOCUMENT_SKILL_REQUIREMENTS = [
    "Use a project-owned DOCX template and structured Word styles for headings, tables, source tables, limitations, and review markers.",
  "Render generated documents to page images and check them before shipping.",
  "Inspect rendered pages for clipping, overlap, missing glyphs, broken tables, spacing drift, and header/footer issues.",
  "Keep comments and review notes separate from the clean final document text.",
  "Scrub private document metadata where possible before returning the file.",
]

export const PRESENTATION_SKILL_REQUIREMENTS = [
  "Use pptxgenjs as the preferred PPTX writer when Node can load it.",
  "Template-driven PPTX layouts must stay editable with slide-native text, tables, and shapes.",
  "Clear title, concise body, appendix/source slides, and no dense pasted memo text.",
  "Rendered slide previews should be inspected for clipping, overlap, and text fit before use.",
  "Speaker notes or appendices should hold source detail that would overcrowd live slides.",
]

export function getTaxAreaLabel(value: string) {
  return TAX_TOPIC_CATEGORIES.find((category) => category.id === value)?.label || value
}

export function runTaxQualityGate(intake: TaxWorkbenchIntake): QualityGateResult {
  const items: QualityGateItem[] = [
    {
      id: "jurisdiction",
      label: "Jurisdiction identified",
      status: isFilled(intake.jurisdiction) ? "pass" : "fail",
      detail: isFilled(intake.jurisdiction)
        ? `Jurisdiction set to ${intake.jurisdiction}.`
        : "Add the jurisdiction before generating a substantive tax output.",
    },
    {
      id: "tax_period",
      label: "Tax period identified",
      status: isFilled(intake.taxPeriod) ? "pass" : "fail",
      detail: isFilled(intake.taxPeriod)
        ? `Tax period set to ${intake.taxPeriod}.`
        : "Add the tax year, filing year, transaction date, or effective period.",
    },
    {
      id: "tax_area",
      label: "Tax area selected",
      status: isFilled(intake.taxArea) ? "pass" : "fail",
      detail: isFilled(intake.taxArea)
        ? `Tax area: ${getTaxAreaLabel(intake.taxArea)}.`
        : "Choose the COMPANY ADVISORY tax workstream before generation.",
    },
    {
      id: "facts",
      label: "Facts separated from assumptions",
      status: hasEnoughDetail(intake.clientFacts) ? "pass" : "fail",
      detail: hasEnoughDetail(intake.clientFacts)
        ? "Client facts contain enough detail for a reviewable first draft."
        : "Add the core client facts, transaction steps, parties, dates, and amounts.",
    },
    {
      id: "assumptions",
      label: "Assumptions explicit",
      status: hasEnoughDetail(intake.assumptions, 4) ? "pass" : "warning",
      detail: hasEnoughDetail(intake.assumptions, 4)
        ? "Assumptions are stated separately."
        : "Add assumptions or mark that no assumptions are being made.",
    },
    {
      id: "missing_facts",
      label: "Missing facts considered",
      status: hasEnoughDetail(intake.missingFacts, 4) ? "pass" : "warning",
      detail: hasEnoughDetail(intake.missingFacts, 4)
        ? "Missing facts are visible to the reviewer."
        : "List facts that could change the conclusion, even if the draft proceeds with caveats.",
    },
    {
      id: "source_basis",
      label: "Source basis selected",
      status: isFilled(intake.sourceBasis) ? "pass" : "warning",
      detail: isFilled(intake.sourceBasis)
        ? `Source basis: ${intake.sourceBasis}.`
        : "Specify whether to rely on uploaded matter documents, Knowledge Hub, official sources, or internal Company guidance.",
    },
    {
      id: "audience",
      label: "Audience and intended use clear",
      status: isFilled(intake.outputAudience) && isFilled(intake.intendedUse) ? "pass" : "fail",
      detail:
        isFilled(intake.outputAudience) && isFilled(intake.intendedUse)
          ? `${intake.outputAudience}; intended use: ${intake.intendedUse}.`
          : "Choose audience and intended use so the output can apply the right tone, caveats, and review markers.",
    },
  ]

  const seniorReviewTriggers = [
    intake.taxArea === "transfer_pricing" ? "Transfer pricing judgement or documentation position" : "",
    intake.taxArea === "pillar_two" ? "Pillar Two calculations, safe harbours, or covered tax treatment" : "",
    intake.taxArea === "ma_transaction_tax" ? "Transaction structuring, DD exposure, or SPA tax clauses" : "",
    intake.taxArea === "controversy" ? "Tax authority correspondence, objection, penalty, or litigation posture" : "",
    intake.taxArea === "withholding_tax" ? "Beneficial ownership, treaty relief, or anti-abuse risk" : "",
    intake.taxArea === "international_tax" ? "Treaty entitlement, PE, PPT, LOB, or residence position" : "",
    /client-facing|tax authority|board/i.test(intake.outputAudience)
      ? "External or board-level audience"
      : "",
  ].filter(Boolean)

  const failCount = items.filter((item) => item.status === "fail").length
  const warningCount = items.filter((item) => item.status === "warning").length

  let readiness: ReadinessLevel = "client_facing_draft"
  if (failCount > 0) readiness = "not_suitable_for_use"
  else if (seniorReviewTriggers.length > 0) readiness = "ready_for_senior_review"
  else if (warningCount > 1) readiness = "internal_working_draft"
  else if (/brainstorm/i.test(intake.reviewLevel)) readiness = "brainstorming_only"

  const summary =
    readiness === "not_suitable_for_use"
      ? "Not ready: fix failed intake or review checks before generation."
      : readiness === "ready_for_senior_review"
        ? "Draft can be generated, but senior tax review should be required before client use."
        : readiness === "internal_working_draft"
          ? "Suitable as an internal working draft with caveats and visible open points."
          : readiness === "brainstorming_only"
            ? "Suitable for issue exploration only, not for client reliance."
            : "Suitable as a client-facing draft after professional review."

  return { readiness, summary, items, seniorReviewTriggers }
}

export function readinessLabel(readiness: ReadinessLevel) {
  return readiness
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ")
}

export function formatQualityReportMarkdown(result: QualityGateResult) {
  const rows = result.items
    .map((item) => `- ${item.status.toUpperCase()}: ${item.label} - ${item.detail}`)
    .join("\n")
  const reviewTriggers = result.seniorReviewTriggers.length
    ? result.seniorReviewTriggers.map((trigger) => `- ${trigger}`).join("\n")
    : "- No automatic senior review trigger detected from intake."

  return `Quality gate result: ${readinessLabel(result.readiness)}\n\n${result.summary}\n\nChecks:\n${rows}\n\nSenior review triggers:\n${reviewTriggers}`
}

export function buildOutputPrompt(intake: TaxWorkbenchIntake, brief: string) {
  const qualityReport = formatQualityReportMarkdown(runTaxQualityGate(intake))
  return [
    "Generate a Company tax work product using the structured intake below.",
    "",
    `Work product type: ${intake.workProductType}`,
    `Jurisdiction: ${intake.jurisdiction}`,
    `Tax period: ${intake.taxPeriod}`,
    `Tax area: ${getTaxAreaLabel(intake.taxArea)}`,
    `Taxpayer type: ${intake.taxpayerType}`,
    `Entity type: ${intake.entityType}`,
    `Transaction type: ${intake.transactionType}`,
    `Relevant countries: ${intake.relevantCountries}`,
    `Output audience: ${intake.outputAudience}`,
    `Intended use: ${intake.intendedUse}`,
    `Desired language: ${intake.desiredLanguage}`,
    `Review level: ${intake.reviewLevel}`,
    `Source basis: ${intake.sourceBasis}`,
    "",
    "Client facts:",
    intake.clientFacts,
    "",
    "Assumptions:",
    intake.assumptions || "None stated.",
    "",
    "Missing facts / open points:",
    intake.missingFacts || "Not stated.",
    "",
    "User brief:",
    brief || "No additional brief provided.",
    "",
    "Mandatory drafting requirements:",
    "- Separate facts, assumptions, missing facts, legal framework, analysis, conclusion, risks, next steps, and limitations.",
    "- Map key tax propositions to sources where possible.",
    "- Distinguish binding law from guidance, commentary, internal Company guidance, and client factual documents.",
    "- Do not present final advice; mark the output as a reviewable draft.",
    "- Include a short quality report and readiness marker at the end.",
    "",
    "Pre-generation quality gate:",
    qualityReport,
  ].join("\n")
}
