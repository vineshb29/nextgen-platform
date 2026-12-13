"""
Tax Memo Schema Definitions
Comprehensive data structures for LLM-generated tax memoranda
"""

from __future__ import annotations

from enum import Enum
from typing import Optional, List
from datetime import date

from pydantic import BaseModel, Field, ConfigDict


class CompanyBaseModel(BaseModel):
    """Base model config for all memo schemas."""
    model_config = ConfigDict(extra="ignore", use_enum_values=True)


class RiskLevel(str, Enum):
    """Risk level enumeration"""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class Priority(str, Enum):
    """Priority level enumeration"""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    URGENT = "Urgent"


class TaxType(str, Enum):
    """Types of taxes"""
    CORPORATE_INCOME_TAX = "Corporate Income Tax"
    VAT_GST = "VAT/GST"
    WITHHOLDING_TAX = "Withholding Tax"
    TRANSFER_PRICING = "Transfer Pricing"
    INTERNATIONAL_TAX = "International Tax"
    EU_TAX = "EU Tax Law"
    PAYROLL_TAX = "Payroll Tax"
    EMPLOYMENT_TAX = "Employment Tax"
    PERSONAL_INCOME_TAX = "Personal Income Tax"
    MA_TRANSACTION_TAX = "M&A / Transaction Tax"
    REAL_ESTATE_TAX = "Real Estate Tax"
    CUSTOMS_DUTIES = "Customs Duties"
    PILLAR_TWO = "Pillar Two/QDMTT"
    EXCISE_TAX = "Excise Tax"
    ENVIRONMENTAL_ENERGY_TAX = "Environmental and Energy Taxes"
    TAX_INCENTIVES = "Tax Incentives and Innovation"
    TAX_ACCOUNTING = "Tax Accounting and Reporting"
    TAX_COMPLIANCE = "Tax Compliance and Filing"
    TAX_CONTROVERSY = "Tax Controversy"
    TAX_GOVERNANCE = "Tax Governance and Control Framework"
    ENTITY_CLASSIFICATION = "Entity Classification"
    OTHER = "Other"


class DeadlineItem(CompanyBaseModel):
    """Critical deadline information"""
    date: str = Field(..., description="Deadline date in ISO format (YYYY-MM-DD)")
    description: str = Field(..., description="Description of the deadline")
    priority: Priority = Field(default=Priority.MEDIUM)


class Entity(CompanyBaseModel):
    """Entity involved in the tax matter"""
    name: str = Field(..., description="Entity name")
    jurisdiction: str = Field(..., description="Country/jurisdiction")
    tax_id: Optional[str] = Field(None, description="Tax identification number")
    entity_type: str = Field(..., description="Legal entity type (e.g., BV, GmbH, Inc.)")
    role: str = Field(..., description="Role in transaction/structure")


class TransactionDate(CompanyBaseModel):
    """Key transaction dates"""
    date: str = Field(..., description="Date in ISO format")
    event: str = Field(..., description="Event description")


class TaxIssue(CompanyBaseModel):
    """Tax issue definition"""
    title: str = Field(..., description="Issue title")
    statement: str = Field(..., description="Detailed issue statement")
    jurisdictions: List[str] = Field(default_factory=list, description="Affected jurisdictions")
    tax_types: List[str] = Field(default_factory=list, description="Types of tax involved")
    priority: Priority = Field(default=Priority.MEDIUM)


class Statute(CompanyBaseModel):
    """Statutory provision"""
    citation: str = Field(..., description="Full citation")
    description: str = Field(..., description="Description of provision")
    article: Optional[str] = Field(None, description="Article number")
    effective_date: Optional[str] = Field(None, description="Effective date")


class Regulation(CompanyBaseModel):
    """Regulation or guidance"""
    citation: str = Field(..., description="Citation")
    description: str = Field(..., description="Description")
    source: str = Field(..., description="Issuing authority")
    url: Optional[str] = Field(None, description="Reference URL")


class CaseLaw(CompanyBaseModel):
    """Case law reference"""
    name: str = Field(..., description="Case name")
    citation: str = Field(..., description="Case citation (e.g., ECLI)")
    holding: str = Field(..., description="Court's holding")
    relevance: str = Field(..., description="Relevance to current matter")


class TaxTreaty(CompanyBaseModel):
    """Tax treaty provision"""
    name: str = Field(..., description="Treaty name")
    article: str = Field(..., description="Article number")
    provision: str = Field(..., description="Provision text/summary")
    application: str = Field(..., description="Application to current matter")


class InternationalGuidance(CompanyBaseModel):
    """International guidance (OECD, EU, etc.)"""
    source: str = Field(..., description="Source (e.g., OECD, EU)")
    description: str = Field(..., description="Description")
    reference: Optional[str] = Field(None, description="Reference number")


class Jurisdiction(CompanyBaseModel):
    """Jurisdiction-specific legal framework"""
    name: str = Field(..., description="Jurisdiction name")
    statutes: List[Statute] = Field(default_factory=list)
    regulations: List[Regulation] = Field(default_factory=list)
    case_law: List[CaseLaw] = Field(default_factory=list)
    tax_treaties: List[TaxTreaty] = Field(default_factory=list)


class AnalysisFactor(CompanyBaseModel):
    """Factor in tax analysis"""
    description: str = Field(..., description="Factor description")
    weight: str = Field(..., description="Weight/importance")
    impact: str = Field(..., description="Impact on conclusion")


class AlternativeInterpretation(CompanyBaseModel):
    """Alternative interpretation of law/facts"""
    interpretation: str = Field(..., description="Alternative interpretation")
    support: str = Field(..., description="Supporting authority")
    risk_level: RiskLevel = Field(..., description="Risk level of this interpretation")


class AnalysisSection(CompanyBaseModel):
    """Analysis section"""
    title: str = Field(..., description="Section title")
    content: str = Field(..., description="Analysis content")
    factors: List[AnalysisFactor] = Field(default_factory=list)
    calculations: Optional[str] = Field(None, description="Calculations if applicable")
    alternatives: List[AlternativeInterpretation] = Field(default_factory=list)


class TransferPricingAnalysis(CompanyBaseModel):
    """Transfer pricing specific analysis"""
    functional_analysis: str = Field(..., description="Functional analysis")
    comparability: str = Field(..., description="Comparability analysis")
    method: str = Field(..., description="Selected TP method")
    method_justification: str = Field(..., description="Why this method was selected")
    arms_length_range: str = Field(..., description="Arm's length range determination")


class TaxPosition(CompanyBaseModel):
    """Tax position and risk assessment"""
    title: str = Field(..., description="Position title")
    position_statement: str = Field(..., description="Clear statement of position")
    technical_support: str = Field(..., description="Technical support for position")
    risk_level: RiskLevel = Field(..., description="Overall risk level")
    audit_likelihood: str = Field(..., description="Likelihood of audit")
    controversy_potential: str = Field(..., description="Potential for controversy")
    authority_position: Optional[str] = Field(None, description="Expected tax authority position")
    defensibility: str = Field(..., description="Defensibility assessment")
    probability_audit: int = Field(..., ge=0, le=100, description="Success probability on audit (%)")
    probability_appeal: int = Field(..., ge=0, le=100, description="Success probability on appeal (%)")
    probability_litigation: int = Field(..., ge=0, le=100, description="Success probability in litigation (%)")


class Conclusion(CompanyBaseModel):
    """Tax conclusion"""
    issue: str = Field(..., description="Issue addressed")
    conclusion_text: str = Field(..., description="Conclusion statement")
    basis: str = Field(..., description="Basis for conclusion")
    conditions: List[str] = Field(default_factory=list, description="Conditions or assumptions")


class RecommendedAction(CompanyBaseModel):
    """Recommended action item"""
    action: str = Field(..., description="Action to take")
    rationale: str = Field(..., description="Rationale for action")
    owner: str = Field(..., description="Responsible party")
    deadline: str = Field(..., description="Deadline (ISO format)")
    priority: Priority = Field(default=Priority.MEDIUM)
    dependencies: List[str] = Field(default_factory=list, description="Dependencies")
    documentation_required: List[str] = Field(default_factory=list)


class Alternative(CompanyBaseModel):
    """Alternative approach"""
    title: str = Field(..., description="Alternative title")
    description: str = Field(..., description="Description")
    advantages: List[str] = Field(default_factory=list)
    disadvantages: List[str] = Field(default_factory=list)
    tax_impact: str = Field(..., description="Tax impact analysis")
    risk_comparison: str = Field(..., description="Risk comparison to recommended approach")


class ComplianceRequirement(CompanyBaseModel):
    """Compliance requirement"""
    type: str = Field(..., description="Type of requirement")
    description: str = Field(..., description="Detailed description")
    due_date: str = Field(..., description="Due date (ISO format)")
    frequency: str = Field(..., description="Filing frequency")
    estimated_amount: Optional[str] = Field(None, description="Estimated tax amount")
    forms: List[str] = Field(default_factory=list, description="Required forms")
    supporting_docs: List[str] = Field(default_factory=list)
    owner: str = Field(..., description="Responsible party")
    penalty: str = Field(..., description="Penalty for non-compliance")


class ComplianceByJurisdiction(CompanyBaseModel):
    """Compliance requirements by jurisdiction"""
    name: str = Field(..., description="Jurisdiction name")
    requirements: List[ComplianceRequirement] = Field(default_factory=list)


class DocumentationRequirement(CompanyBaseModel):
    """Documentation requirement"""
    name: str = Field(..., description="Document name")
    purpose: str = Field(..., description="Purpose")
    retention_period: Optional[str] = Field(None, description="Retention period")
    status: str = Field(..., description="Current status")


class DocumentationCategory(CompanyBaseModel):
    """Category of documentation"""
    category: str = Field(..., description="Category name")
    items: List[DocumentationRequirement] = Field(default_factory=list)


class TPDocumentation(CompanyBaseModel):
    """Transfer pricing documentation requirement"""
    type: str = Field(..., description="Type (Master File, Local File, CbCR, etc.)")
    description: str = Field(..., description="Description")
    deadline: str = Field(..., description="Deadline")
    threshold: str = Field(..., description="Applicable threshold")


class Control(CompanyBaseModel):
    """Control measure"""
    control: str = Field(..., description="Control description")
    owner: str = Field(..., description="Owner")
    timeline: str = Field(..., description="Implementation timeline")


class Risk(CompanyBaseModel):
    """Risk item"""
    title: str = Field(..., description="Risk title")
    description: str = Field(..., description="Risk description")
    category: str = Field(..., description="Risk category")
    likelihood: str = Field(..., description="Likelihood (Low/Medium/High)")
    impact: str = Field(..., description="Impact (Low/Medium/High)")
    rating: RiskLevel = Field(..., description="Overall risk rating")
    triggers: List[str] = Field(default_factory=list, description="Potential triggers")
    mitigation: str = Field(..., description="Mitigation strategy")
    controls: List[Control] = Field(default_factory=list)
    residual_risk: RiskLevel = Field(..., description="Residual risk after mitigation")


class WithholdingTax(CompanyBaseModel):
    """Withholding tax item"""
    type: str = Field(..., description="Type of WHT")
    amount: str = Field(..., description="Amount")
    rate: float = Field(..., description="Rate (%)")
    treaty_relief: Optional[str] = Field(None, description="Treaty relief available")


class FinancialPeriod(CompanyBaseModel):
    """Financial period analysis"""
    period_name: str = Field(..., description="Period name (e.g., FY 2025)")
    taxable_income: str = Field(..., description="Taxable income")
    tax_rate: float = Field(..., description="Tax rate (%)")
    tax_liability: str = Field(..., description="Tax liability")
    alt_taxable_income: Optional[str] = Field(None, description="Alternative position taxable income")
    alt_tax_liability: Optional[str] = Field(None, description="Alternative position tax liability")
    tax_difference: Optional[str] = Field(None, description="Tax difference")
    withholding_taxes: List[WithholdingTax] = Field(default_factory=list)


class Subtask(CompanyBaseModel):
    """Action plan subtask"""
    task: str = Field(..., description="Subtask description")
    owner: str = Field(..., description="Owner")
    deadline: str = Field(..., description="Deadline")


class ActionPlanStep(CompanyBaseModel):
    """Action plan step"""
    action: str = Field(..., description="Action description")
    owner: str = Field(..., description="Owner")
    deadline: str = Field(..., description="Deadline")
    status: str = Field(..., description="Status")
    subtasks: List[Subtask] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    success_criteria: str = Field(..., description="Success criteria")


class InformationSource(CompanyBaseModel):
    """Information source"""
    description: str = Field(..., description="Description of information")
    source: str = Field(..., description="Source")
    date: str = Field(..., description="Date")
    limitations: Optional[str] = Field(None, description="Known limitations")


class Appendix(CompanyBaseModel):
    """Appendix"""
    title: str = Field(..., description="Appendix title")
    content: str = Field(..., description="Appendix content")


class TaxMemoRequest(CompanyBaseModel):
    """Request to generate a tax memo"""
    conversation_id: Optional[str] = Field(None, description="Conversation ID for context")
    client_name: str = Field(..., description="Client name")
    client_entity: str = Field(..., description="Client entity name")
    subject_line: str = Field(..., description="Subject line for memo")
    include_sections: List[str] = Field(
        default_factory=lambda: ["all"],
        description="Sections to include (e.g., ['executive_summary', 'analysis', 'recommendations'])"
    )
    focus_jurisdictions: List[str] = Field(default_factory=list, description="Specific jurisdictions to focus on")
    focus_tax_types: List[TaxType] = Field(default_factory=list, description="Specific tax types to focus on")
    additional_context: Optional[str] = Field(None, description="Additional context or instructions")


class TaxMemoData(CompanyBaseModel):
    """Complete tax memo data structure"""

    # Header information
    recipient_name: str = Field(..., description="Recipient name")
    recipient_title: Optional[str] = Field(None, description="Recipient title")
    client_entity: str = Field(..., description="Client entity name")
    preparer_name: str = Field(default="Company Tax Team", description="Preparer name")
    preparer_title: str = Field(default="Tax Director", description="Preparer title")
    preparer_email: Optional[str] = Field(None, description="Preparer email")
    preparer_phone: Optional[str] = Field(None, description="Preparer phone")
    reviewer_name: Optional[str] = Field(None, description="Reviewer name")
    reviewer_title: Optional[str] = Field(None, description="Reviewer title")
    technical_reviewer: Optional[str] = Field(None, description="Technical reviewer name")
    technical_reviewer_title: Optional[str] = Field(None, description="Technical reviewer title")
    memo_date: str = Field(..., description="Memo date (ISO format)")
    subject_line: str = Field(..., description="Subject line")
    tax_reference: Optional[str] = Field(None, description="Tax reference number")
    year: Optional[str] = Field(None, description="Year for reference")
    sequence: Optional[str] = Field(None, description="Sequence number")
    memo_purpose: str = Field(..., description="Purpose of the memo")

    # Executive Summary
    executive_summary: str = Field(..., description="Executive summary")
    key_conclusion: str = Field(..., description="Key conclusion")
    critical_deadlines: List[DeadlineItem] = Field(default_factory=list)

    # Background
    business_context: str = Field(..., description="Business context")
    key_facts: List[str] = Field(default_factory=list)
    entities: List[Entity] = Field(default_factory=list)
    transaction_structure: str = Field(..., description="Transaction structure/timeline")
    transaction_dates: List[TransactionDate] = Field(default_factory=list)

    # Issues
    tax_issues: List[TaxIssue] = Field(default_factory=list)

    # Law
    jurisdictions: List[Jurisdiction] = Field(default_factory=list)
    international_guidance: List[InternationalGuidance] = Field(default_factory=list)

    # Analysis
    analysis_sections: List[AnalysisSection] = Field(default_factory=list)
    transfer_pricing_analysis: Optional[TransferPricingAnalysis] = Field(None)

    # Positions
    tax_positions: List[TaxPosition] = Field(default_factory=list)

    # Conclusions
    conclusions: List[Conclusion] = Field(default_factory=list)
    recommended_actions: List[RecommendedAction] = Field(default_factory=list)
    alternatives: List[Alternative] = Field(default_factory=list)

    # Compliance
    compliance_by_jurisdiction: List[ComplianceByJurisdiction] = Field(default_factory=list)

    # Documentation
    documentation_requirements: List[DocumentationCategory] = Field(default_factory=list)
    tp_documentation: List[TPDocumentation] = Field(default_factory=list)
    contemporaneous_documentation_notes: Optional[str] = Field(None)

    # Risks
    risks: List[Risk] = Field(default_factory=list)

    # Financial Impact
    financial_periods: List[FinancialPeriod] = Field(default_factory=list)
    multi_year_impact: Optional[str] = Field(None)
    etr_impact: Optional[str] = Field(None)
    cash_flow_analysis: Optional[str] = Field(None)

    # Action Plan
    action_plan: List[ActionPlanStep] = Field(default_factory=list)

    # Assumptions
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    information_sources: List[InformationSource] = Field(default_factory=list)

    # Appendices
    appendices: List[Appendix] = Field(default_factory=list)

    # Additional
    additional_disclaimers: Optional[str] = Field(None)


class TaxMemoResponse(CompanyBaseModel):
    """Response containing generated tax memo"""
    success: bool = Field(..., description="Whether generation was successful")
    memo_content: Optional[str] = Field(None, description="Generated memo content (Markdown)")
    memo_data: Optional[TaxMemoData] = Field(None, description="Structured memo data")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    warnings: List[str] = Field(default_factory=list, description="Warnings or notes")


# --- USAGE EXAMPLE ---
if __name__ == "__main__":
    try:
        # 1. Define sample entities
        dutch_co = Entity(
            name="TechCorp NL B.V.",
            jurisdiction="Netherlands",
            entity_type="BV",
            role="Holding Company"
        )

        # 2. Define a sample issue
        residency_issue = TaxIssue(
            title="Corporate Tax Residency",
            statement="Whether TechCorp NL B.V. is considered a tax resident of the Netherlands.",
            jurisdictions=["Netherlands", "United Kingdom"],
            tax_types=[TaxType.CORPORATE_INCOME_TAX],
            priority=Priority.HIGH
        )

        # 3. Create sample analysis
        analysis = AnalysisSection(
            title="Place of Effective Management",
            content="Under Dutch law, a corporation is resident where its effective management is located...",
            factors=[
                {
                    "description": "Board meetings held in Amsterdam", 
                    "weight": "High", 
                    "impact": "Supports NL Residency"
                }
            ]
        )

        # 4. Instantiate the full Memo
        memo = TaxMemoData(
            recipient_name="Board of Directors",
            client_entity="TechCorp Global",
            memo_date=date.today().isoformat(),
            subject_line="Tax Residency Analysis - TechCorp NL B.V.",
            memo_purpose="To determine tax residency status.",
            
            executive_summary="TechCorp NL B.V. is likely to be considered a Dutch resident.",
            key_conclusion="Primary residency is Netherlands.",
            business_context="Client is expanding operations into Europe.",
            transaction_structure="TopCo -> NL HoldCo -> OpCos",
            
            entities=[dutch_co],
            tax_issues=[residency_issue],
            analysis_sections=[analysis],
            
            conclusions=[
                Conclusion(
                    issue="Residency Status",
                    conclusion_text="The entity is a Dutch tax resident.",
                    basis="Article 4 of the NL Corporate Income Tax Act."
                )
            ]
        )

        print("✅ Tax Memo Schema is valid.")
        print("JSON Output Preview:")
        print(memo.model_dump_json(indent=2))

    except Exception as e:
        print(f"❌ Validation Error: {e}")
