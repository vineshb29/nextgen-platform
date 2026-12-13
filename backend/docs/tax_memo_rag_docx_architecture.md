# Tax Memo Generation: RAG Orchestration & DOCX Template Hardening Architecture

This document provides a comprehensive technical guide to the blended **Tax Memo Generation** orchestration, its semantic retrieval mechanics, strict copy-protection safeguards, and the hardened Word document (.docx) rendering pipeline.

---

## 1. Blended RAG Context Orchestration (Phase 3)

The tax memo generation service is designed to enrich the LLM context using two separate semantic retrieval pathways, balancing prior engagement knowledge with authoritative regulatory rules.

```mermaid
graph TD
    A[Generate Tax Memo Request] --> B[Build Tax Case Signature]
    B --> C{Separate Search Paths}
    C -->|Query 1| D[Knowledge Hub Index]
    C -->|Query 2| E[Regulatory Law Index]
    D --> F[Candidate Prior Memos]
    F --> G[Score Prior Memo Relevance]
    G -->|Relevance >= 0.70| H[Pack Memo + Copy-Protection]
    G -->|Relevance < 0.70| I[Exclude/Filter Out]
    E -->|Success| J[Pack Regulatory Context]
    E -->|HTTP 404 / Missing Index| K[Log Warning + Proceed Gracefully]
    H --> L[Assemble Segregated LLM Prompt]
    J --> L
    K --> L
    L --> M[Generate Structured TaxMemoData]
```

### A. Case Signature Extraction
Before searching, the conversation context is analyzed using a `fast_json` model invocation to extract a dense **Tax Case Signature** via `build_tax_case_signature(...)`. This signature contains:
*   `semantic_search_query`: An optimized, keyword-dense search query.
*   `key_entities`: Identified corporate and individual entities.
*   `tax_topics`: Extracted tax subjects (e.g., Dividend WHT, Participation Exemption).
*   `jurisdictions`: Affected tax countries.
*   `risk_points`: Key technical uncertainties.

### B. Separate Retrieval Paths & Graceful 404 Fallback
The orchestration separates the queries to prevent documents from competing with legal statutes:
1.  **Prior Case Search (Knowledge Hub):** Searches user-uploaded documents in the `knowledge_hub` index.
2.  **Statutory Law Search (`your-search-index`):** Queries authoritative legislation.
    *   *Graceful Fallback:* If the `your-search-index` index is missing on Azure Cognitive Search (raising a `404 Not Found` or reporting failure in search status), the error is caught and logged. The system continues generation using only prior cases without crashing.

---

## 2. Prior Memo Relevance Scoring & Copy-Protection (Phases 2 & 3)

Uploaded documents represent prior-case experience and should never leak confidential client data.

### A. Relevancy Filtering (Threshold >= 0.70)
Each candidate document is scored via `score_prior_memo_relevance(...)`. It returns:
*   `relevance_score`: Programmatic matching score from `0.0` to `1.0`.
*   `reason`: Analysis of prior-case similarities.
*   `recommended_usage`: Reasoning advice for the LLM.
*   `copy_protection_facts`: Confidential client facts (e.g., entity names, dates, amounts) that must be protected.

Any memo with a relevance score **less than 0.70 is excluded** from the final LLM prompt context to keep context windows clean and noise-free.

### B. Prompt Segregation & Copy-Protection Enforcer (Phase 4)
The final prompt built in `_build_user_prompt(...)` is strictly segregated into four labeled sections:
*   `SECTION 1: CURRENT CLIENT FACTS & CONTEXT` (The source of truth)
*   `SECTION 2: ATTACHMENTS`
*   `SECTION 3: REGULATORY AUTHORITY CONTEXT`
*   `SECTION 4: PRIOR TAX MEMO / KNOWLEDGE HUB CONTEXT` (Prior reference only)

#### Strict Protection Rules:
1.  **Fact Priority:** Current client facts and attachments always override prior case facts.
2.  **Reference, Not Template:** Prior memos are passive analytical blueprints. They are never copied or used as direct templates unless explicitly requested.
3.  **Fact Protection:** Explicit instructions block copying any confidential facts listed under the memo's `copy_protection_facts` array.

---

## 3. Hardened DOCX Template Rendering & OOXML Safety (Phase 1)

Document compilation from markdown to professional Word files (.docx) has been hardened to eliminate python-docx library exceptions and preserve premium formatting.

### A. Stable Project-Owned Templates
Instead of relying on python-docx's internal default documents (which frequently crash inside virtual environments), the generator always resolves and initializes using a secure, project-owned template stream at:
`backend/app/templates/Tax Memo Template.docx`

### B. OOXML Structure Preservation (`sectPr` Protection)
To clear sample body content from the template while keeping headers, footers, margins, and page orientation, the generator iterates through XML children of the `<body>` tag. 
*   **The Gotcha:** python-docx sections rely on the `<w:sectPr>` tag at the very end of `<body>`. If this tag is deleted during body clearing, the document sections become empty (length 0), destroying headers/footers and causing `add_table` to crash with `IndexError: list index out of range`.
*   **The Solution:** The clearing loop explicitly ignores and preserves any child tags ending in `sectPr`:
    ```python
    if child.tag.endswith("}sectPr"):
        continue
    ```

### C. Sections Negative Indexing Monkey-patch
Some versions of python-docx fail on negative indices (e.g., `self.sections[-1]`) inside native methods like `add_table`. To ensure total stability, a runtime monkeypatch is applied on import:
```python
try:
    from docx.section import Sections
    _orig_getitem = Sections.__getitem__
    def _safe_getitem(self, key):
        if isinstance(key, int) and key < 0:
            key = len(self) + key
        return _orig_getitem(self, key)
    Sections.__getitem__ = _safe_getitem
except Exception:
    pass
```

---

## 4. Quality Assurance & Test Coverage (Phase 5)

Dedicated offline test suites have been created to verify end-to-end stability:
1.  `tests/test_tax_memo_semantic_prior_memos.py`: Tests case signature generation, relevance scoring, separate context routing with simulated 404 errors, and prompt segregation rules.
2.  `tests/test_tax_memo_docx_template_rendering.py`: Tests compiling lists, tables, bold styling, and headers into a live `.docx` file using the real project-owned template stream.
