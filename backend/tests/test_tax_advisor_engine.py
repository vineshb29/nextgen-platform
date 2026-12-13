from __future__ import annotations

import json

from app.tax_velocity.services.tax_advisor_engine import (
    build_tax_advisor_context,
    build_tax_issue_frame,
    build_tax_retrieval_plan,
    validate_tax_advisory_answer,
)


def test_permanent_establishment_query_uses_cit_frame_and_excludes_vat_fe() -> None:
    frame = build_tax_issue_frame(
        "Assess permanent establishment risk for a UK company with a Dutch sales agent in 2025."
    )
    plan = build_tax_retrieval_plan(
        "Assess permanent establishment risk for a UK company with a Dutch sales agent in 2025.",
        frame=frame,
    )

    assert frame.domain == "CIT / International Tax"
    assert frame.primary_topic == "Permanent Establishment"
    assert "Agency PE" in frame.supporting_legal_tags
    assert "Treaty PE" in frame.supporting_legal_tags
    assert "PE Attribution" in frame.supporting_legal_tags
    assert "VAT Fixed Establishment" in plan.exclusion_tags
    assert plan.source_hierarchy[:3] == ["treaty", "statute", "case law"]
    assert plan.relevant_period == "2025"
    assert "permanent establishment" in plan.expanded_query.lower()
    assert "vat fixed establishment" not in plan.expanded_query.lower()


def test_vat_fixed_establishment_query_stays_in_vat_domain() -> None:
    frame = build_tax_issue_frame(
        "Does a warehouse create a VAT fixed establishment for place of supply purposes?"
    )
    plan = build_tax_retrieval_plan(
        "Does a warehouse create a VAT fixed establishment for place of supply purposes?",
        frame=frame,
    )

    assert frame.domain == "VAT"
    assert frame.primary_topic == "VAT Fixed Establishment"
    assert "Permanent Establishment" in plan.exclusion_tags
    assert plan.source_hierarchy[:3] == ["EU law", "CJEU", "national implementation"]
    assert "vat fixed establishment" in plan.expanded_query.lower()


def test_pillar_two_plan_prioritizes_implementation_and_oecd_guidance() -> None:
    frame = build_tax_issue_frame(
        "Prepare a quick view on Pillar 2 GIR filing exposure for a Dutch constituent entity."
    )
    plan = build_tax_retrieval_plan(
        "Prepare a quick view on Pillar 2 GIR filing exposure for a Dutch constituent entity.",
        frame=frame,
    )

    assert frame.domain == "CIT / International Tax"
    assert frame.primary_topic == "Pillar 2"
    assert "GloBE Information Return" in frame.supporting_legal_tags
    assert plan.source_hierarchy[:4] == [
        "domestic implementing law",
        "OECD administrative guidance",
        "official filing materials",
        "legislative notes",
    ]
    assert plan.answer_mode == "quick_research"


def test_tax_advisor_context_serializes_shared_ontology_for_prompting() -> None:
    context_json = build_tax_advisor_context(
        "What should we check for 30%-regeling eligibility for an inbound employee?",
        search_result={"citations": [{"title": "Dutch wage tax guidance", "legal_type": "guidance"}]},
    )
    context = json.loads(context_json)

    assert context["issue_frame"]["domain"] == "Payroll / Global Mobility"
    assert context["issue_frame"]["primary_topic"] == "30%-regeling"
    assert "salary norm" in " ".join(context["retrieval_plan"]["decisive_missing_facts"]).lower()
    assert context["advisory_structure"][0] == "Conclusion"
    assert context["law_interpretation_uncertainty_recommendation_rule"] is True


def test_validator_flags_uncited_legal_answer_and_missing_period() -> None:
    result = validate_tax_advisory_answer(
        answer="The exemption applies and the client should proceed.",
        context={
            "retrieval_plan": {
                "citations_available": True,
                "relevant_period": None,
                "source_hierarchy": ["statute", "guidance"],
            }
        },
    )

    assert result.passed is False
    assert "missing_citations" in result.flags
    assert "missing_relevant_period" in result.flags
    assert "missing_uncertainty_section" in result.flags
