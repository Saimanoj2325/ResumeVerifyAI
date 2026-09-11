import os
import hashlib
from typing import Optional
from diskcache import Cache
from app.config import settings

# Ensure cache directory exists
os.makedirs(settings.CACHE_DIR, exist_ok=True)

# Initialize the file-backed Cache
db_cache = Cache(settings.CACHE_DIR)

def generate_session_key(
    github_handle: Optional[str],
    leetcode_handle: Optional[str],
    resume_text: str
) -> str:
    """
    Generates a unique SHA-256 hash representing a specific candidate run.
    Used for caching reports for 24 hours.
    """
    gh = (github_handle or "").strip().lower()
    lc = (leetcode_handle or "").strip().lower()
    # Normalize whitespaces to make caching robust to minor format variations
    normalized_resume = " ".join(resume_text.split())
    
    input_str = f"gh:{gh}|lc:{lc}|resume:{normalized_resume}"
    
    sha256 = hashlib.sha256()
    sha256.update(input_str.encode("utf-8"))
    return sha256.hexdigest()
