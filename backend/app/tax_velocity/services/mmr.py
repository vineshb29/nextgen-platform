import logging
from typing import List, Dict, Optional

import math
import numpy as np

logger = logging.getLogger(__name__)


def _cosine(a, b):
    a = np.array(a, dtype=float)
    b = np.array(b, dtype=float)
    if np.linalg.norm(a) == 0 or np.linalg.norm(b) == 0:
        return 0.0
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def mmr_select(
    query: str,
    docs: List[Dict],
    k: int = 10,
    lambda_reg: float = 0.7,
    embeddings_key_candidates=("embedding", "embedding_vector", "content_vector", "contentVector")
) -> List[Dict]:
    """
    Select k documents with MMR. Uses in-doc embeddings if present; if not present, function will attempt to
    call app.core.embeddings.get_embeddings(docs_texts).
    """
    if not docs:
        return docs

    # Try to find available embeddings in docs
    doc_embeddings = []
    for d in docs:
        for key in embeddings_key_candidates:
            if key in d and d[key] is not None:
                doc_embeddings.append(d[key])
                break
        else:
            doc_embeddings.append(None)

    # If any embeddings missing, try to compute them via existing module (best-effort)
    if any(e is None for e in doc_embeddings):
        try:
            from app.core import embeddings as embeddings_module
            texts = [ (d.get("content") or d.get("chunk_text") or d.get("summary") or "") for d in docs ]
            computed = embeddings_module.get_embeddings(texts)  # expect list[list[float]]
            for i, vec in enumerate(computed):
                if doc_embeddings[i] is None:
                    doc_embeddings[i] = vec
        except Exception:
            logger.warning("MMR: embeddings not available and embedding module not found; skipping MMR")
            return docs[:k]

    # Build similarities
    # Compute query embedding if embeddings module can provide it; otherwise we approximate with mean of docs
    try:
        from app.core import embeddings as embeddings_module
        q_emb = embeddings_module.get_embeddings([query])[0]
    except Exception:
        # fallback to mean doc vector
        q_emb = list(map(float, np.mean([np.array(e, dtype=float) for e in doc_embeddings], axis=0)))

    # Normalize
    doc_vectors = [np.array(e, dtype=float) for e in doc_embeddings]

    # Precompute similarities
    sim_to_query = [ _cosine(q_emb, v) for v in doc_vectors ]
    pairwise_sim = [[ _cosine(v_i, v_j) for v_j in doc_vectors ] for v_i in doc_vectors]

    selected = []
    selected_idxs = []

    # pick best by relevance first
    first_idx = int(max(range(len(docs)), key=lambda i: sim_to_query[i]))
    selected_idxs.append(first_idx)
    selected.append(docs[first_idx])

    while len(selected_idxs) < min(k, len(docs)):
        mmr_scores = []
        for idx in range(len(docs)):
            if idx in selected_idxs:
                mmr_scores.append(-math.inf)
                continue
            relevance = sim_to_query[idx]
            diversity = max(pairwise_sim[idx][j] for j in selected_idxs) if selected_idxs else 0.0
            mmr_score = lambda_reg * relevance - (1 - lambda_reg) * diversity
            mmr_scores.append(mmr_score)
        next_idx = int(max(range(len(mmr_scores)), key=lambda i: mmr_scores[i]))
        if mmr_scores[next_idx] == -math.inf:
            break
        selected_idxs.append(next_idx)
        selected.append(docs[next_idx])

    return selected