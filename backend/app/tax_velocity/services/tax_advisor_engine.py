from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Dict, Iterable, List, Optional


ADVISORY_STRUCTURE = [
    "Conclusion",
    "Relevant facts and assumptions",
    "Issue",
    "Applicable authorities",
    "Analysis",
    "Uncertainties / counterarguments",
    "Practical implications",
    "Recommended next steps",
]

ANSWER_MODE_TEMPLATES: Dict[str, List[str]] = {
    "technical_advisory": [
        "Conclusion",
        "Facts and assumptions",
        "Applicable law",
        "Analysis",
        "Risks and uncertainties",
        "Recommended next steps",
    ],
    "quick_research": [
        "Conclusion",
        "Key authority",
        "Brief explanation",
        "Missing facts",
    ],
    "research_memo": ADVISORY_STRUCTURE,
    "source_comparison": [
        "Conclusion",
        "Sources compared",
        "Hierarchy and conflicts",
        "Practical view",
    ],
    "monitor_development": [
        "What changed",
        "Why it matters",
        "Who is affected",
        "What to follow",
    ],
    "client_opportunity": [
        "Why this client matches",
        "Opportunity type",
        "Confidence",
        "Missing facts",
        "Recommended action",
        "Linked authorities / developments",
    ],
    "checklist": [
        "Scope",
        "Checks",
        "Evidence to retain",
        "Review triggers",
    ],
    "draft_email": [
        "Draft",
        "Assumptions",
        "Review points",
    ],
}

DOMAIN_SOURCE_HIERARCHIES: Dict[str, List[str]] = {
    "CIT / International Tax": [
        "statute",
        "treaty",
        "case law",
        "tax authority guidance",
        "OECD material",
        "parliamentary history",
        "commentary",
    ],
    "Procedure / Reporting / Controversy": [
        "statute",
        "tax authority guidance",
        "case law",
        "administrative practice",
        "parliamentary history",
        "commentary",
    ],
    "VAT": [
        "EU law",
        "CJEU",
        "national implementation",
        "national case law",
        "tax authority guidance",
    ],
    "Payroll / Global Mobility": [
        "domestic wage tax law",
        "treaties",
        "EU coordination rules",
        "social security guidance",
        "administrative practice",
    ],
    "Customs & Excise": [
        "UCC framework",
        "implementing rules",
        "CJEU",
        "customs guidance / tariff materials",
    ],
    "Real Estate & Other Business Taxes": [
        "statute",
        "case law",
        "tax authority guidance",
        "local practice",
        "commentary",
    ],
    "Transfer Pricing": [
        "OECD TP Guidelines",
        "domestic law",
        "decrees / administrative practice",
        "case law",
        "APA/MAP materials",
    ],
}

TOPIC_OVERRIDES: Dict[str, Dict[str, Any]] = {
    "Permanent Establishment": {
        "domain": "CIT / International Tax",
        "supporting": ["Agency PE", "Construction PE", "Treaty PE", "PE Attribution"],
        "exclusions": ["VAT Fixed Establishment"],
        "hierarchy": ["treaty", "statute", "case law", "OECD material", "tax authority guidance"],
        "missing_facts": [
            "jurisdiction and treaty",
            "authority to conclude contracts",
            "duration and location of activities",
            "entity and personnel structure",
        ],
        "boosts": ["agency PE", "construction PE", "treaty PE", "PE attribution"],
    },
    "VAT Fixed Establishment": {
        "domain": "VAT",
        "supporting": ["Place of Supply", "Taxable Person / Entrepreneur Status", "VAT Registration"],
        "exclusions": ["Permanent Establishment"],
        "missing_facts": [
            "customer status",
            "place of supply",
            "local human and technical resources",
            "relevant VAT period",
        ],
        "boosts": ["VAT fixed establishment", "place of supply", "human and technical resources"],
    },
    "Fiscal Unity": {
        "domain": "CIT / International Tax",
        "supporting": ["Loss Relief", "Profit Determination / Tax Base"],
        "exclusions": ["VAT Group"],
        "missing_facts": ["ownership percentage", "tax residence", "financial year alignment"],
        "boosts": ["fiscal unity", "corporate income tax consolidation"],
    },
    "VAT Group": {
        "domain": "VAT",
        "supporting": ["Taxable Person / Entrepreneur Status", "VAT Registration / VAT Group"],
        "exclusions": ["Fiscal Unity"],
        "missing_facts": ["financial, economic and organisational links", "VAT registration status"],
        "boosts": ["VAT group", "fiscal unity for VAT"],
    },
    "Pillar 2": {
        "domain": "CIT / International Tax",
        "supporting": ["GloBE Information Return", "Qualified Domestic Minimum Top-up Tax"],
        "hierarchy": [
            "domestic implementing law",
            "OECD administrative guidance",
            "official filing materials",
            "legislative notes",
        ],
        "missing_facts": ["group revenue threshold", "constituent entity profile", "jurisdiction mix"],
        "boosts": ["Pillar 2", "GloBE", "GloBE Information Return", "QDMTT"],
    },
    "30%-regeling": {
        "domain": "Payroll / Global Mobility",
        "supporting": ["Wage Tax Base / Taxable Wage", "Employment Qualification", "Payroll Compliance"],
        "missing_facts": [
            "inbound recruitment status",
            "salary norm",
            "start date and application deadline",
            "prior Dutch residence or employment",
        ],
        "boosts": ["30%-regeling", "30% ruling", "salary norm", "inbound employee"],
    },
    "Transfer Pricing": {
        "domain": "Transfer Pricing",
        "supporting": ["TP Methods & Benchmarking", "TP Documentation", "APA / MAP"],
        "exclusions": ["Customs Valuation"],
        "missing_facts": ["controlled transaction", "tested party", "functional profile", "period"],
        "boosts": ["transfer pricing", "benchmarking", "OECD TP Guidelines"],
    },
    "Customs Valuation": {
        "domain": "Customs & Excise",
        "supporting": ["Customs Compliance / Audit", "Origin", "Customs Procedures"],
        "exclusions": ["TP Methods & Benchmarking"],
        "missing_facts": ["importer of record", "transaction value", "incoterms", "related-party pricing"],
        "boosts": ["customs valuation", "Union Customs Code", "transaction value"],
    },
    "Article 23 Import VAT": {
        "domain": "VAT",
        "supporting": ["Import VAT / Article 23", "Cross-Border Goods Flows"],
        "exclusions": ["general import VAT discussion"],
        "missing_facts": ["importer status", "Article 23 licence", "import period"],
        "boosts": ["Article 23", "import VAT deferment", "Dutch import VAT"],
    },
}

TOPIC_PATTERNS: List[tuple[str, Iterable[str]]] = [
    ("VAT Fixed Establishment", ("vat fixed establishment", "fixed establishment for vat")),
    ("Permanent Establishment", ("permanent establishment", "agency pe", "construction pe", "dependent agent", " pe risk", "treaty pe")),
    ("Pillar 2", ("pillar 2", "pillar two", "globe", "global minimum tax", "gir filing")),
    ("30%-regeling", ("30%-regeling", "30% ruling", "30 %-regeling", "30 percent ruling")),
    ("Fiscal Unity", ("fiscal unity", "fiscale eenheid", "cit unity")),
    ("VAT Group", ("vat group", "btw fiscale eenheid")),
    ("Participation Exemption", ("participation exemption", "deelnemingsvrijstelling")),
    ("Withholding Taxes", ("withholding tax", "wht", "bronbelasting", "dividend withholding")),
    ("Tax Residence", ("tax residence", "resident for tax", "place of effective management")),
    ("Treaty Relief / Treaty Abuse", ("treaty relief", "treaty abuse", "principal purpose test", "ppt")),
    ("Loss Relief", ("loss relief", "loss carry", "carryforward", "carry back")),
    ("Interest Deduction Limitations", ("interest deduction", "earnings stripping", "atad1", "15b")),
    ("CFC", ("cfc", "controlled foreign company")),
    ("ATAD2 / Hybrid Mismatches", ("atad2", "hybrid mismatch", "12aa")),
    ("Corporate Reorganisations / M&A", ("reorganisation", "reorganization", "merger", "demerger", "m&a")),
    ("Exit Tax", ("exit tax", "emigration levy")),
    ("VAT Exemptions", ("vat exemption", "exempt from vat")),
    ("VAT Rates", ("vat rate", "reduced rate", "zero rate")),
    ("Place of Supply", ("place of supply", "place-of-supply")),
    ("E-commerce / OSS / IOSS", ("oss", "ioss", "e-commerce", "distance sales")),
    ("Invoicing / Digital Reporting / ViDA", ("vida", "e-invoicing", "digital reporting")),
    ("Deduction / Input VAT Recovery", ("input vat", "vat recovery", "deduct vat")),
    ("Social Security", ("social security", "a1 certificate", "eu coordination")),
    ("Employment Qualification", ("employment qualification", "contractor", "employee status")),
    ("Equity Compensation", ("stock option", "equity compensation", "rsu")),
    ("Transfer Pricing", ("transfer pricing", "tp documentation", "benchmark", "dempe")),
    ("Customs Valuation", ("customs valuation", "tariff classification", "origin", "ucc")),
    ("Article 23 Import VAT", ("article 23", "import vat")),
]

DEFAULT_TOPIC_BY_DOMAIN = {
    "CIT / International Tax": "Profit Determination / Tax Base",
    "Procedure / Reporting / Controversy": "Audit / Investigation",
    "VAT": "VAT Procedure / Evidence",
    "Payroll / Global Mobility": "Payroll Compliance",
    "Customs & Excise": "Customs Compliance / Audit",
    "Real Estate & Other Business Taxes": "RETT / Overdrachtsbelasting",
    "Transfer Pricing": "Transfer Pricing",
}

JURISDICTION_PATTERNS = {
    "Netherlands": ("netherlands", "dutch", "nl ", "bv", "belastingdienst"),
    "European Union": ("eu ", "european union", "cjeu", "directive", "eur-lex"),
    "Germany": ("germany", "german", "gmbh"),
    "United Kingdom": ("uk ", "united kingdom", "british"),
    "United States": ("us ", "u.s.", "united states", "irs"),
    "Luxembourg": ("luxembourg",),
}

ENTITY_PATTERNS = {
    "corporate taxpayer": ("company", "bv", "gmbh", "sa", "inc", "group", "subsidiary", "parent"),
    "individual employee": ("employee", "expat", "inbound", "salary", "wage"),
    "fund / investor": ("fund", "investor", "limited partner"),
    "importer": ("importer", "customs", "goods"),
}


@dataclass(frozen=True)
class TaxIssueFrame:
    domain: str
    primary_topic: str
    supporting_legal_tags: List[str] = field(default_factory=list)
    fact_pattern_tags: List[str] = field(default_factory=list)
    source_tags: List[str] = field(default_factory=list)
    action_status_tags: List[str] = field(default_factory=list)
    jurisdiction: Optional[str] = None
    taxpayer_entity_type: Optional[str] = None
    procedural_posture: Optional[str] = None
    relevant_period: Optional[str] = None
    answer_mode: str = "technical_advisory"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaxRetrievalPlan:
    expanded_query: str
    domain: str
    primary_topic: str
    semantic_boosts: List[str] = field(default_factory=list)
    lexical_terms: List[str] = field(default_factory=list)
    metadata_filters: Dict[str, Any] = field(default_factory=dict)
    exclusion_tags: List[str] = field(default_factory=list)
    source_hierarchy: List[str] = field(default_factory=list)
    decisive_missing_facts: List[str] = field(default_factory=list)
    relevant_period: Optional[str] = None
    answer_mode: str = "technical_advisory"
    recency_bias: bool = False
    citations_available: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaxValidationResult:
    passed: bool
    flags: List[str] = field(default_factory=list)
    checks: Dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _contains_any(cleaned_query: str, phrases: Iterable[str]) -> bool:
    padded = f" {cleaned_query} "
    return any(phrase in padded for phrase in phrases)


def _dedupe(values: Iterable[str]) -> List[str]:
    output: List[str] = []
    seen: set[str] = set()
    for value in values:
        item = _clean(value)
        key = item.lower()
        if item and key not in seen:
            seen.add(key)
            output.append(item)
    return output


def _detect_topic(query: str) -> str:
    cleaned = f" {_clean(query).lower()} "
    for topic, phrases in TOPIC_PATTERNS:
        if _contains_any(cleaned, phrases):
            return topic
    if any(term in cleaned for term in ("audit", "objection", "litigation", "penalt", "information exchange")):
        return "Audit / Investigation"
    if "vat" in cleaned or "btw" in cleaned:
        return DEFAULT_TOPIC_BY_DOMAIN["VAT"]
    if any(term in cleaned for term in ("payroll", "wage", "salary", "social security")):
        return DEFAULT_TOPIC_BY_DOMAIN["Payroll / Global Mobility"]
    if any(term in cleaned for term in ("customs", "excise", "tariff", "origin")):
        return DEFAULT_TOPIC_BY_DOMAIN["Customs & Excise"]
    return DEFAULT_TOPIC_BY_DOMAIN["CIT / International Tax"]


def _domain_for_topic(topic: str, query: str) -> str:
    override = TOPIC_OVERRIDES.get(topic)
    if override:
        return str(override["domain"])

    cleaned = f" {_clean(query).lower()} "
    if topic in {"Audit / Investigation", "Objection & Litigation", "Penalties & Interest"}:
        return "Procedure / Reporting / Controversy"
    if topic.startswith("VAT") or topic in {
        "Place of Supply",
        "E-commerce / OSS / IOSS",
        "Invoicing / Digital Reporting / ViDA",
        "Deduction / Input VAT Recovery",
    }:
        return "VAT"
    if topic in {"Social Security", "Employment Qualification", "Equity Compensation"}:
        return "Payroll / Global Mobility"
    if topic == "Transfer Pricing":
        return "Transfer Pricing"
    if topic == "Customs Valuation":
        return "Customs & Excise"
    if any(term in cleaned for term in ("payroll", "wage", "salary", "30%", "employee")):
        return "Payroll / Global Mobility"
    if "vat" in cleaned or "btw" in cleaned:
        return "VAT"
    return "CIT / International Tax"


def _detect_jurisdiction(query: str) -> Optional[str]:
    cleaned = f" {_clean(query).lower()} "
    for jurisdiction, phrases in JURISDICTION_PATTERNS.items():
        if _contains_any(cleaned, phrases):
            return jurisdiction
    return None


def _detect_entity_type(query: str) -> Optional[str]:
    cleaned = f" {_clean(query).lower()} "
    for entity_type, phrases in ENTITY_PATTERNS.items():
        if _contains_any(cleaned, phrases):
            return entity_type
    return None


def _detect_relevant_period(query: str) -> Optional[str]:
    cleaned = _clean(query)
    fy_match = re.search(r"\b(?:FY|tax year|year)\s*([12][0-9]{3})\b", cleaned, flags=re.IGNORECASE)
    if fy_match:
        return fy_match.group(1)
    date_match = re.search(r"\b([12][0-9]{3})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12][0-9]|3[01])\b", cleaned)
    if date_match:
        return date_match.group(0).replace("/", "-")
    year_match = re.search(r"\b(20[0-9]{2})\b", cleaned)
    if year_match:
        return year_match.group(1)
    if re.search(r"\b(current|today|latest|now|as of today)\b", cleaned, flags=re.IGNORECASE):
        return f"current law as of {date.today().isoformat()}"
    return None


def _detect_answer_mode(query: str) -> str:
    cleaned = _clean(query).lower()
    if any(term in cleaned for term in ("quick", "brief", "summary", "view on")):
        return "quick_research"
    if any(term in cleaned for term in ("memo", "memorandum")):
        return "research_memo"
    if any(term in cleaned for term in ("compare", "difference between", "versus", " vs ")):
        return "source_comparison"
    if any(term in cleaned for term in ("monitor", "development", "what changed", "update")):
        return "monitor_development"
    if any(term in cleaned for term in ("client opportunity", "which client", "client matches")):
        return "client_opportunity"
    if any(term in cleaned for term in ("checklist", "steps to check", "what to check")):
        return "checklist"
    if any(term in cleaned for term in ("draft email", "email to client", "client note")):
        return "draft_email"
    return "technical_advisory"


def _detect_action_status_tags(query: str) -> List[str]:
    cleaned = _clean(query).lower()
    tags: List[str] = []
    if any(term in cleaned for term in ("proposed", "consultation", "draft bill")):
        tags.append("proposed law")
    if any(term in cleaned for term in ("enacted", "in force", "effective")):
        tags.append("enacted law")
    if any(term in cleaned for term in ("audit", "objection", "appeal", "litigation")):
        tags.append("controversy")
    if any(term in cleaned for term in ("filing", "return", "deadline", "reporting")):
        tags.append("compliance")
    return tags


def _procedural_posture(query: str) -> Optional[str]:
    cleaned = _clean(query).lower()
    if "audit" in cleaned:
        return "audit"
    if "objection" in cleaned:
        return "objection"
    if any(term in cleaned for term in ("appeal", "litigation", "court")):
        return "litigation"
    if any(term in cleaned for term in ("filing", "return", "reporting")):
        return "filing / reporting"
    return None


def build_tax_issue_frame(query: str) -> TaxIssueFrame:
    topic = _detect_topic(query)
    domain = _domain_for_topic(topic, query)
    override = TOPIC_OVERRIDES.get(topic, {})
    supporting = list(override.get("supporting") or [])
    action_tags = _detect_action_status_tags(query)
    mode = _detect_answer_mode(query)

    source_tags = DOMAIN_SOURCE_HIERARCHIES.get(domain, DOMAIN_SOURCE_HIERARCHIES["CIT / International Tax"])[:3]
    if topic == "Pillar 2":
        source_tags = TOPIC_OVERRIDES["Pillar 2"]["hierarchy"][:3]

    return TaxIssueFrame(
        domain=domain,
        primary_topic=topic,
        supporting_legal_tags=supporting,
        fact_pattern_tags=_dedupe([topic, *supporting]),
        source_tags=source_tags,
        action_status_tags=action_tags,
        jurisdiction=_detect_jurisdiction(query),
        taxpayer_entity_type=_detect_entity_type(query),
        procedural_posture=_procedural_posture(query),
        relevant_period=_detect_relevant_period(query),
        answer_mode=mode,
    )


def _source_hierarchy_for(frame: TaxIssueFrame) -> List[str]:
    override = TOPIC_OVERRIDES.get(frame.primary_topic, {})
    if override.get("hierarchy"):
        return list(override["hierarchy"])
    return list(DOMAIN_SOURCE_HIERARCHIES.get(frame.domain, DOMAIN_SOURCE_HIERARCHIES["CIT / International Tax"]))


def _topic_missing_facts(frame: TaxIssueFrame) -> List[str]:
    override = TOPIC_OVERRIDES.get(frame.primary_topic, {})
    facts = list(override.get("missing_facts") or [])
    if not frame.relevant_period:
        facts.append("tax year, filing period or transaction date")
    if not frame.jurisdiction:
        facts.append("jurisdiction")
    return _dedupe(facts)


def _query_expansion_terms(frame: TaxIssueFrame) -> List[str]:
    override = TOPIC_OVERRIDES.get(frame.primary_topic, {})
    boosts = list(override.get("boosts") or [])
    boosts.extend(frame.supporting_legal_tags)
    boosts.append(frame.domain)
    if frame.jurisdiction:
        boosts.append(frame.jurisdiction)
    if frame.relevant_period:
        boosts.append(frame.relevant_period)
    return _dedupe(boosts)


def build_tax_retrieval_plan(query: str, *, frame: Optional[TaxIssueFrame] = None) -> TaxRetrievalPlan:
    issue_frame = frame or build_tax_issue_frame(query)
    override = TOPIC_OVERRIDES.get(issue_frame.primary_topic, {})
    exclusions = _dedupe(override.get("exclusions") or [])
    boosts = _query_expansion_terms(issue_frame)
    hierarchy = _source_hierarchy_for(issue_frame)

    exclusion_keys = {item.lower() for item in exclusions}
    safe_boosts = [item for item in boosts if item.lower() not in exclusion_keys]
    expanded_query = _clean(" ".join([query, *safe_boosts]))

    metadata_filters = {
        "domain": issue_frame.domain,
        "primary_topic": issue_frame.primary_topic,
        "jurisdiction": issue_frame.jurisdiction,
        "relevant_period": issue_frame.relevant_period,
        "taxpayer_entity_type": issue_frame.taxpayer_entity_type,
        "source_hierarchy": hierarchy,
    }

    recency_bias = bool(
        re.search(r"\b(latest|recent|current|new|updated|202[4-9])\b", query or "", flags=re.IGNORECASE)
    )

    return TaxRetrievalPlan(
        expanded_query=expanded_query,
        domain=issue_frame.domain,
        primary_topic=issue_frame.primary_topic,
        semantic_boosts=safe_boosts,
        lexical_terms=_dedupe([issue_frame.primary_topic, *issue_frame.supporting_legal_tags]),
        metadata_filters=metadata_filters,
        exclusion_tags=exclusions,
        source_hierarchy=hierarchy,
        decisive_missing_facts=_topic_missing_facts(issue_frame),
        relevant_period=issue_frame.relevant_period,
        answer_mode=issue_frame.answer_mode,
        recency_bias=recency_bias,
    )


def build_tax_advisor_context(
    query: str,
    *,
    search_result: Optional[Dict[str, Any]] = None,
    frame: Optional[TaxIssueFrame] = None,
    plan: Optional[TaxRetrievalPlan] = None,
) -> str:
    issue_frame = frame or build_tax_issue_frame(query)
    retrieval_plan = plan or build_tax_retrieval_plan(query, frame=issue_frame)
    citations = (search_result or {}).get("citations") or []
    retrieval_plan_payload = retrieval_plan.to_dict()
    retrieval_plan_payload["citations_available"] = bool(citations)

    payload = {
        "issue_frame": issue_frame.to_dict(),
        "retrieval_plan": retrieval_plan_payload,
        "advisory_structure": ANSWER_MODE_TEMPLATES.get(issue_frame.answer_mode, ADVISORY_STRUCTURE),
        "law_interpretation_uncertainty_recommendation_rule": True,
        "source_hierarchy_note": (
            "Rank sources by the domain-specific hierarchy and explain conflicts or lower-authority support."
        ),
        "clarifying_question_rule": (
            "Ask follow-up questions only when missing facts are materially outcome-determinative; otherwise answer "
            "provisionally with clear assumptions and branches."
        ),
        "validator_checks": [
            "supported_by_cited_authority",
            "right_source_hierarchy",
            "enacted_vs_proposed_law_separated",
            "relevant_period_used",
            "law_interpretation_uncertainty_recommendation_separated",
            "material_missing_facts_surfaced",
            "neighboring_tax_concepts_not_conflated",
            "recommendations_tied_to_analysis",
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


def _answer_has_citation(answer: str) -> bool:
    return bool(
        re.search(r"(?:\[[0-9]+\]|\([A-Za-z ]+:[^)]+\)|Footnotes?|Sources?|References?)", answer or "", flags=re.IGNORECASE)
    )


def validate_tax_advisory_answer(answer: str, context: Dict[str, Any] | str) -> TaxValidationResult:
    if isinstance(context, str):
        try:
            context_payload = json.loads(context or "{}")
        except json.JSONDecodeError:
            context_payload = {}
    else:
        context_payload = dict(context or {})

    retrieval_plan = context_payload.get("retrieval_plan") or {}
    answer_text = answer or ""
    checks = {
        "has_citations_when_available": (not retrieval_plan.get("citations_available")) or _answer_has_citation(answer_text),
        "has_relevant_period": bool(retrieval_plan.get("relevant_period")),
        "separates_uncertainty": bool(
            re.search(r"\b(uncertain|uncertainty|contested|assumption|counterargument)\b", answer_text, flags=re.IGNORECASE)
        ),
        "has_practical_recommendation": bool(
            re.search(r"\b(recommend|next step|document|retain|check|review)\b", answer_text, flags=re.IGNORECASE)
        ),
    }
    flags: List[str] = []
    if not checks["has_citations_when_available"]:
        flags.append("missing_citations")
    if not checks["has_relevant_period"]:
        flags.append("missing_relevant_period")
    if not checks["separates_uncertainty"]:
        flags.append("missing_uncertainty_section")
    if not checks["has_practical_recommendation"]:
        flags.append("missing_practical_recommendation")
    return TaxValidationResult(passed=not flags, flags=flags, checks=checks)
