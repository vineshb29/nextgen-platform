"""
Test tax memo generation with KB enrichment
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.tax_memo_generator import (
    extract_tax_topics_from_conversation,
    enrich_context_with_kb_search,
    generate_tax_memo_from_conversation,
)

# Sample conversation about Dutch tax topics
sample_conversation = [
    {
        "role": "user",
        "content": "What are the implications of the conditional dividend withholding tax regime in the Netherlands?"
    },
    {
        "role": "assistant",
        "content": "The Netherlands introduced a conditional dividend withholding tax (WHT) regime effective January 1, 2021, under Article 4a of the Wet bronbelasting 2021. This applies to dividends paid to entities in low-tax jurisdictions or in abusive situations..."
    },
    {
        "role": "user",
        "content": "How does this interact with the participation exemption?"
    },
    {
        "role": "assistant",
        "content": "The participation exemption (deelnemingsvrijstelling) under Article 13 Wet Vpb 1969 exempts qualifying participations from corporate income tax. However, the conditional WHT applies regardless of participation exemption availability..."
    },
    {
        "role": "user",
        "content": "What are the compliance requirements and deadlines for 2024?"
    },
    {
        "role": "assistant",
        "content": "For 2024, companies must file the dividend tax return (aangifte dividendbelasting) within one month after payment. The key deadlines include quarterly filings and annual reconciliation..."
    },
]


def test_topic_extraction():
    """Test 1: Extract tax topics from conversation"""
    print("=" * 80)
    print("TEST 1: Topic Extraction")
    print("=" * 80)
    
    topics = extract_tax_topics_from_conversation(
        chat_history=sample_conversation,
        focus_jurisdictions=["Netherlands"],
        focus_tax_types=["Corporate Income Tax", "Dividend Withholding Tax"]
    )
    
    print(f"\n✅ Extracted {len(topics)} topics:")
    for i, topic in enumerate(topics, 1):
        print(f"  {i}. {topic}")
    
    return topics


def test_kb_enrichment():
    """Test 2: Enrich context with KB searches"""
    print("\n" + "=" * 80)
    print("TEST 2: Knowledge Base Enrichment")
    print("=" * 80)
    
    enriched_context = enrich_context_with_kb_search(
        chat_history=sample_conversation,
        focus_jurisdictions=["Netherlands"],
        focus_tax_types=["Dividend Withholding Tax"]
    )
    
    print(f"\n✅ Enrichment Results:")
    print(f"  Topics searched: {len(enriched_context.get('topics_searched', []))}")
    print(f"  Citations found: {len(enriched_context.get('citations', []))}")
    print(f"  KB text length: {len(enriched_context.get('search_results', ''))} chars")
    
    if enriched_context.get("citations"):
        print(f"\n  Sample citations:")
        for i, citation in enumerate(enriched_context["citations"][:3], 1):
            print(f"    {i}. {citation.get('title', 'Untitled')}")
            print(f"       Source: {citation.get('source', 'Unknown')[:80]}")
            print(f"       Topic: {citation.get('search_topic', 'N/A')}")
    
    return enriched_context


def test_full_memo_generation():
    """Test 3: Generate complete memo with enrichment"""
    print("\n" + "=" * 80)
    print("TEST 3: Full Memo Generation with KB Enrichment")
    print("=" * 80)
    
    memo_markdown = generate_tax_memo_from_conversation(
        client_name="Test Client B.V.",
        subject_line="Dutch Dividend Withholding Tax Analysis",
        chat_history=sample_conversation,
        focus_jurisdictions=["Netherlands"],
        focus_tax_types=["Dividend Withholding Tax"],
        skip_kb_enrichment=False,  # Enable enrichment
    )
    
    print(f"\n✅ Memo Generated:")
    print(f"  Length: {len(memo_markdown)} chars")
    print(f"  Lines: {len(memo_markdown.split(chr(10)))}")
    
    # Check for key sections
    sections_found = []
    for section in ["Executive Summary", "Background", "Tax Issues", "Analysis", "Conclusions", "Recommendations"]:
        if section in memo_markdown:
            sections_found.append(section)
    
    print(f"  Sections found: {len(sections_found)}/6")
    print(f"    {', '.join(sections_found)}")
    
    # Save to file
    output_path = Path(__file__).parent / "output" / "test_tax_memo_enriched.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(memo_markdown, encoding="utf-8")
    print(f"\n  📄 Saved to: {output_path}")
    
    # Show first 500 chars
    print(f"\n  Preview:")
    print("  " + "-" * 76)
    for line in memo_markdown[:800].split("\n")[:15]:
        print(f"  {line}")
    print("  " + "-" * 76)
    
    return memo_markdown


def test_comparison():
    """Test 4: Compare with and without enrichment"""
    print("\n" + "=" * 80)
    print("TEST 4: Comparison - With vs Without KB Enrichment")
    print("=" * 80)
    
    print("\n  Generating memo WITHOUT enrichment...")
    memo_without = generate_tax_memo_from_conversation(
        client_name="Test Client B.V.",
        subject_line="Dutch Dividend Withholding Tax Analysis",
        chat_history=sample_conversation,
        focus_jurisdictions=["Netherlands"],
        skip_kb_enrichment=True,  # Disable enrichment
    )
    
    print("\n  Generating memo WITH enrichment...")
    memo_with = generate_tax_memo_from_conversation(
        client_name="Test Client B.V.",
        subject_line="Dutch Dividend Withholding Tax Analysis",
        chat_history=sample_conversation,
        focus_jurisdictions=["Netherlands"],
        skip_kb_enrichment=False,  # Enable enrichment
    )
    
    print(f"\n✅ Comparison Results:")
    print(f"  Without enrichment: {len(memo_without)} chars")
    print(f"  With enrichment:    {len(memo_with)} chars")
    print(f"  Difference:         {len(memo_with) - len(memo_without):+} chars ({((len(memo_with) - len(memo_without)) / len(memo_without) * 100):+.1f}%)")
    
    # Count citations
    citations_without = memo_without.count("Article") + memo_without.count("Wet ")
    citations_with = memo_with.count("Article") + memo_with.count("Wet ")
    print(f"\n  Statutory references:")
    print(f"  Without enrichment: ~{citations_without} references")
    print(f"  With enrichment:    ~{citations_with} references")


def main():
    """Run all tests"""
    print("\n" + "=" * 80)
    print("TAX MEMO KB ENRICHMENT - TEST SUITE")
    print("=" * 80)
    print("\nThis test suite validates the new KB enrichment feature for tax memos.")
    print("It will:")
    print("  1. Extract tax topics from conversation")
    print("  2. Search Azure AI Search and local KB")
    print("  3. Generate enriched tax memo")
    print("  4. Compare with/without enrichment")
    print("\n" + "=" * 80)
    
    try:
        # Test 1: Topic extraction
        topics = test_topic_extraction()
        
        # Test 2: KB enrichment
        if topics:
            enriched_context = test_kb_enrichment()
        
        # Test 3: Full memo generation
        memo = test_full_memo_generation()
        
        # Test 4: Comparison
        if memo:
            test_comparison()
        
        print("\n" + "=" * 80)
        print("✅ ALL TESTS COMPLETED")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
