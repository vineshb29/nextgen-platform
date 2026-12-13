"""
Test Tax Memo Semantic Prior Memos
Verifies case signature extraction, semantic retrieval routing, prior memo scoring,
filtering, and segregated prompt orchestration.
"""

import sys
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add backend to path
backend_path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_path))

from app.tax_velocity.services.tax_memo_generator import (
    build_tax_case_signature,
    score_prior_memo_relevance,
    enrich_context_with_kb_search,
    _build_user_prompt,
    TaxMemoRequest
)


def test_build_tax_case_signature():
    """Test extracting structured case signatures from input facts."""
    print("Testing Case Signature Extraction...")
    
    mock_response = json.dumps({
        "semantic_search_query": "Netherlands Luxembourg participation exemption dividend withholding tax rules",
        "key_entities": ["Acme Netherlands BV", "Acme Luxembourg SA"],
        "tax_topics": ["Withholding Tax", "Participation Exemption"],
        "jurisdictions": ["Netherlands", "Luxembourg"],
        "risk_points": ["Substance requirement in Luxembourg parent"]
    })
    
    with patch("app.tax_velocity.services.tax_memo_generator.chat_for_purpose", return_value=mock_response) as mock_chat:
        sig = build_tax_case_signature(
            subject_line="WHT Lux parent",
            memo_prompt="Analyze Dutch dividend tax",
            chat_history=[{"role": "user", "content": "Dutch BV to Lux parent payment"}],
            attachments_text="Acme BV details",
            focus_jurisdictions=["Netherlands"],
            focus_tax_types=["Withholding Tax"]
        )
        
        # Assertions
        assert sig["semantic_search_query"] == "Netherlands Luxembourg participation exemption dividend withholding tax rules"
        assert "Luxembourg" in sig["jurisdictions"]
        assert mock_chat.called
        print("✅ Case signature extraction test passed!")


def test_score_prior_memo_relevance():
    """Test scoring prior memos for relevance and isolating copy-protection facts."""
    print("Testing Prior Memo Scoring & Copy Protection...")
    
    mock_relevance = json.dumps({
        "relevance_score": 0.85,
        "reason": "Highly similar Dutch-Lux structure",
        "recommended_usage": "Use holding period analysis and substance arguments.",
        "copy_protection_facts": ["Acme Dutch Holding", "EUR 2,500,000", "Luxemburg Gmbh"]
    })
    
    with patch("app.tax_velocity.services.tax_memo_generator.chat_for_purpose", return_value=mock_relevance) as mock_chat:
        case_sig = {
            "semantic_search_query": "Netherlands Luxembourg dividend tax",
            "jurisdictions": ["Netherlands", "Luxembourg"]
        }
        res = score_prior_memo_relevance(
            case_signature=case_sig,
            prior_memo_content="This memo discusses how Acme Dutch Holding paid EUR 2,500,000 to Luxemburg Gmbh...",
            prior_memo_metadata={"title": "Dutch Luxembourg Case Study 2024"}
        )
        
        assert res["relevance_score"] == 0.85
        assert len(res["copy_protection_facts"]) == 3
        assert "Luxemburg Gmbh" in res["copy_protection_facts"]
        assert mock_chat.called
        print("✅ Prior memo scoring and copy protection test passed!")


def test_enrich_context_with_kb_search_complete():
    """Test complete RAG routing: scoring, filtering (>=0.70), and regulatory 404 handling."""
    print("Testing Complete Context Enrichment & Graceful 404...")
    
    mock_case_sig = json.dumps({
        "semantic_search_query": "Netherlands Luxembourg participation exemption",
        "key_entities": [],
        "tax_topics": ["Participation Exemption"],
        "jurisdictions": ["Netherlands", "Luxembourg"],
        "risk_points": []
    })
    
    # Mocking two retrieve_context results
    # 1st call: Knowledge Hub (prior memos)
    # 2nd call: Regulatory (will simulate index not found/failed)
    mock_kh_res = {
        "raw_hits": [
            {
                "content": "This is content from a high-matching prior case memo that scores 0.90. It is sufficiently long to pass the 100-character validation limit of the service.",
                "original_filename": "dutch_lux_memo_2024.docx",
                "_source": "Knowledge Hub",
                "id": "1"
            },
            {
                "content": "This is a low-matching irrelevant memo about US sales tax that scores 0.30. It is also sufficiently long to pass the character check.",
                "original_filename": "us_sales_tax_memo.docx",
                "_source": "Knowledge Hub",
                "id": "2"
            }
        ]
    }
    
    mock_reg_res = {
        "search_status": "failed",
        "search_errors": ["Index 'your-search-index' not found / 404 error"],
        "kb_text": "",
        "citations": []
    }
    
    # We will mock score_prior_memo_relevance to return different scores for different files
    def mock_score(case_signature, prior_memo_content, prior_memo_metadata):
        if "high-matching" in prior_memo_content:
            return {
                "relevance_score": 0.90,
                "reason": "Dutch Lux matches signature",
                "recommended_usage": "Copy reasoning only",
                "copy_protection_facts": ["LowTaxCorp", "EUR 100,000"]
            }
        else:
            return {
                "relevance_score": 0.30,
                "reason": "US sales tax irrelevant",
                "recommended_usage": "Do not use",
                "copy_protection_facts": []
            }

    with patch("app.tax_velocity.services.tax_memo_generator.chat_for_purpose", return_value=mock_case_sig), \
         patch("app.tax_velocity.services.rag_core.retrieve_context") as mock_retrieve, \
         patch("app.tax_velocity.services.tax_memo_generator.score_prior_memo_relevance", side_effect=mock_score):
        
        # Setup retrieve_context returns sequentially
        mock_retrieve.side_effect = [mock_kh_res, mock_reg_res]
        
        context_res = enrich_context_with_kb_search(
            chat_history=[],
            focus_jurisdictions=["Netherlands", "Luxembourg"],
            focus_tax_types=["Withholding Tax"],
            existing_context=None
        )
        
        # Verify call counts and parameters
        assert mock_retrieve.call_count == 2
        
        # Verify filtering: Only the 0.90 memo is appended, the 0.30 memo is excluded
        search_results = context_res["search_results"]
        assert "dutch_lux_memo_2024.docx" in search_results
        assert "us_sales_tax_memo.docx" not in search_results
        assert "STRICT COPY PROTECTION RULES" in search_results
        
        # Verify regulatory 404 is gracefully handled: search did not crash, returns valid dict
        assert isinstance(context_res, dict)
        assert "search_results" in context_res
        assert len(context_res["citations"]) == 1  # Only the filtered KH memo citation remains
        print("✅ Graceful 404 handling and strict scoring filter test passed!")


def test_build_user_prompt_structure():
    """Test segregation of prompt into facts, attachments, law, and prior cases with copy protection."""
    print("Testing Segregated User Prompt Formatting...")
    
    request = TaxMemoRequest(
        client_name="Acme BV",
        client_entity="Dutch Parent",
        subject_line="Dividend distribution",
        focus_jurisdictions=["Netherlands"],
        focus_tax_types=["Withholding Tax"]
    )
    
    mock_context = {
        "search_results": (
            "### PRIOR MEMO REFERENCE: dutch_lux_memo_2024.docx\n"
            "**Relevance Score:** 0.90\n"
            "**STRICT COPY PROTECTION RULES - NEVER COPY THESE FACTS:**\n"
            "- LowTaxCorp\n\n"
            "### REGULATORY AND STATUTORY AUTHORITY\n"
            "Wet Vpb 1969 art. 10a is primary statute."
        )
    }
    
    prompt = _build_user_prompt(
        request=request,
        chat_history=[],
        context=mock_context,
        attachments_text="Attachment: Acme financial audit"
    )
    
    # Assert sections are clearly segregated
    assert "SECTION 1: CURRENT CLIENT FACTS" in prompt
    assert "SECTION 2: ATTACHMENTS" in prompt
    assert "SECTION 3: REGULATORY AUTHORITY CONTEXT" in prompt
    assert "SECTION 4: PRIOR TAX MEMO / KNOWLEDGE HUB CONTEXT" in prompt
    assert "CRITICAL EXECUTION AND COPY-PROTECTION RULES:" in prompt
    assert "dutch_lux_memo_2024.docx" in prompt
    assert "Wet Vpb 1969 art. 10a" in prompt
    assert "Attachment: Acme financial audit" in prompt
    print("✅ Segregated prompt format test passed!")


if __name__ == "__main__":
    print("\n🧪 Running Tax Memo Semantic Retrieval & Orchestration Tests\n")
    test_build_tax_case_signature()
    test_score_prior_memo_relevance()
    test_enrich_context_with_kb_search_complete()
    test_build_user_prompt_structure()
    print("\n🎉 ALL SEMANTIC RETRIEVAL TESTS PASSED!\n")
