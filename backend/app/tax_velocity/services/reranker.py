import json
import logging
from typing import List, Dict

from app.core.llm_client import chat_complete

logger = logging.getLogger(__name__)


def rerank_with_llm(query: str, docs: List[Dict], model: str = "gpt-5.2", max_tokens: int = 128) -> List[Dict]:
    """
    Re-rank docs using an LLM. Expects each doc to have a short 'content' or 'chunk_text' field.
    Returns docs in new order (falls back to original order on error).
    """
    if not docs:
        return docs

    # Prepare compact snippets
    items = []
    for i, d in enumerate(docs, start=1):
        text = (
            d.get("content")
            or d.get("_content")
            or d.get("chunk_text")
            or d.get("summary")
            or ""
        )[:800].replace("\n", " ")
        items.append(f"[{i}] {text}")

    prompt = (
        "Rank the following passages by how useful they are to answer the query below.\n"
        "Return a JSON array with passage indices in highest-to-lowest relevance order.\n\n"
        f"Query: {query}\n\nPassages:\n" + "\n\n".join(items)
    )

    try:
        resp = chat_complete(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_completion_tokens=max_tokens,
            temperature=0.0,
        )
        content = resp.get("choices", [{}])[0].get("message", {}).get("content", "")
        # Extract JSON array like [1,3,2]
        import re
        m = re.search(r"\[.*\]", content, re.S)
        if not m:
            logger.warning("Reranker: no JSON array found in LLM response, falling back")
            return docs
        order = json.loads(m.group(0))
        ordered = [docs[i - 1] for i in order if 1 <= i <= len(docs)]
        return ordered or docs
    except Exception as exc:
        logger.exception("Reranker error, falling back to original order: %s", exc)
        return docs


