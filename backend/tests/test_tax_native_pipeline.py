from __future__ import annotations

from app.services.pipeline import _detect_retrieval_plan


def test_pipeline_retrieval_plan_contains_tax_native_metadata_for_pe() -> None:
    domains, meta = _detect_retrieval_plan(
        "Analyze Dutch permanent establishment risk for a German company with a dependent sales agent.",
        "Tax",
    )

    assert domains == ["tax"]
    assert meta["tax_issue_frame"]["primary_topic"] == "Permanent Establishment"
    assert "VAT Fixed Establishment" in meta["tax_retrieval_plan"]["exclusion_tags"]
    assert meta["tax_retrieval_plan"]["source_hierarchy"][:2] == ["treaty", "statute"]


def test_pipeline_retrieval_plan_distinguishes_fiscal_unity_from_vat_group() -> None:
    _, meta = _detect_retrieval_plan(
        "Can a Dutch BV enter a fiscal unity with its subsidiary for CIT purposes?",
        "Tax",
    )

    assert meta["tax_issue_frame"]["primary_topic"] == "Fiscal Unity"
    assert "VAT Group" in meta["tax_retrieval_plan"]["exclusion_tags"]
