import os
import time
import shutil
import json
import faiss
import numpy as np
from typing import List, Dict, Any, Tuple
from sentence_transformers import SentenceTransformer
from app.config import settings
from app.utils.logging import logger

_model = None

def get_embedding_model() -> SentenceTransformer:
    """Lazy-loads the SentenceTransformer model to optimize startup time."""
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model

def chunk_text(text: str, chunk_size_words: int = 150, overlap_words: int = 30) -> List[str]:
    """
    Splits text into chunks of specified word length with sliding overlap.
    """
    if not text:
        return []
    words = text.split()
    chunks = []
    
    if len(words) <= chunk_size_words:
        return [text]

    i = 0
    while i < len(words):
        chunk = " ".join(words[i : i + chunk_size_words])
        chunks.append(chunk)
        i += (chunk_size_words - overlap_words)
        
    return chunks

class RAGEngine:
    @staticmethod
    def build_and_save_index(session_id: str, chunks: List[str]) -> bool:
        """
        Embeds a list of chunks, builds a FAISS index, and saves it to disk
        keyed by the session_id under settings.FAISS_INDEX_DIR.
        """
        if not chunks:
            logger.info("rag_build_skipped_no_chunks", session_id=session_id)
            return False

        try:
            # 1. Generate embeddings
            model = get_embedding_model()
            embeddings = model.encode(chunks, show_progress_bar=False)
            embeddings = np.array(embeddings, dtype="float32")

            # 2. Construct FAISS Index
            dimension = embeddings.shape[1]
            index = faiss.IndexFlatL2(dimension)
            index.add(embeddings)

            # 3. Create indices directory
            session_dir = os.path.join(settings.FAISS_INDEX_DIR, session_id)
            os.makedirs(session_dir, exist_ok=True)

            # 4. Write files
            index_path = os.path.join(session_dir, "index.faiss")
            chunks_path = os.path.join(session_dir, "chunks.json")

            faiss.write_index(index, index_path)
            with open(chunks_path, "w", encoding="utf-8") as f:
                json.dump(chunks, f, ensure_ascii=False, indent=2)

            logger.info("rag_index_saved", session_id=session_id, chunk_count=len(chunks))
            return True
            
        except Exception as e:
            logger.error("rag_build_failed", session_id=session_id, error=str(e))
            return False

    @staticmethod
    def retrieve_evidence(session_id: str, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
        """
        Loads the FAISS index and chunk list for a session, and retrieves the
        top_k closest matching chunks for the query.
        """
        session_dir = os.path.join(settings.FAISS_INDEX_DIR, session_id)
        index_path = os.path.join(session_dir, "index.faiss")
        chunks_path = os.path.join(session_dir, "chunks.json")

        if not os.path.exists(index_path) or not os.path.exists(chunks_path):
            logger.warning("rag_retrieve_failed_missing_files", session_id=session_id)
            return []

        try:
            # 1. Load FAISS index and chunks
            index = faiss.read_index(index_path)
            with open(chunks_path, "r", encoding="utf-8") as f:
                chunks = json.load(f)

            # 2. Embed the query
            model = get_embedding_model()
            query_embedding = model.encode([query], show_progress_bar=False)
            query_embedding = np.array(query_embedding, dtype="float32")

            # 3. Search the index
            k = min(top_k, len(chunks))
            if k <= 0:
                return []
            distances, indices = index.search(query_embedding, k)

            # 4. Map back to text chunks
            results = []
            for i, idx in enumerate(indices[0]):
                if 0 <= idx < len(chunks):
                    # We normalize distances to a match percentage score if desired
                    results.append({
                        "chunk_id": f"chunk_{idx}",
                        "text": chunks[idx],
                        "distance": float(distances[0][i])
                    })
            return results
            
        except Exception as e:
            logger.error("rag_retrieve_failed", session_id=session_id, query=query, error=str(e))
            return []

    @staticmethod
    def clean_old_indices(max_age_hours: int = 24) -> int:
        """
        Scans settings.FAISS_INDEX_DIR and deletes session directories
        older than max_age_hours. Returns count of deleted directories.
        """
        if not os.path.exists(settings.FAISS_INDEX_DIR):
            return 0

        deleted_count = 0
        now = time.time()
        max_age_seconds = max_age_hours * 3600

        try:
            for session_id in os.listdir(settings.FAISS_INDEX_DIR):
                session_dir = os.path.join(settings.FAISS_INDEX_DIR, session_id)
                if os.path.isdir(session_dir):
                    stat = os.stat(session_dir)
                    age_seconds = now - stat.st_mtime
                    if age_seconds > max_age_seconds:
                        shutil.rmtree(session_dir)
                        deleted_count += 1
                        logger.info("rag_cleaned_old_index", session_id=session_id, age_hours=round(age_seconds / 3600, 2))
        except Exception as e:
            logger.error("rag_clean_failed", error=str(e))
            
        return deleted_count
