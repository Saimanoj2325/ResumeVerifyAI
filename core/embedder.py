import os
os.environ["TQDM_DISABLE"] = "1"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
import transformers
transformers.utils.logging.disable_progress_bar()

import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def build_index(chunks):
    """Build a FAISS index from a list of text chunks."""
    if not chunks:
        return None, []

    model = _get_model()
    embeddings = model.encode(chunks, show_progress_bar=False)
    embeddings = np.array(embeddings, dtype="float32")

    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings)

    return index, chunks


def retrieve(query, chunks, index, top_k=4):
    """Retrieve top-k most relevant chunks for a query."""
    if index is None or not chunks:
        return "No evidence available."

    model = _get_model()
    query_embedding = model.encode([query], show_progress_bar=False)
    query_embedding = np.array(query_embedding, dtype="float32")

    k = min(top_k, len(chunks))
    distances, indices = index.search(query_embedding, k)

    results = []
    for i, idx in enumerate(indices[0]):
        if 0 <= idx < len(chunks):
            results.append(f"[Evidence {i+1}]: {chunks[idx]}")

    return "\n\n".join(results) if results else "No relevant evidence found."
