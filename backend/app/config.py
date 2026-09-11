import os
from typing import List, Optional
from dotenv import load_dotenv, find_dotenv

# Search upward from the current working directory to locate .env
# This ensures the backend finds .env at the project root even when
# launched from backend/ subdirectory.
_dotenv_path = find_dotenv(usecwd=True)
if _dotenv_path:
    load_dotenv(dotenv_path=_dotenv_path, override=False)
else:
    # Fallback: try loading from parent directory of this file (project root)
    _this_dir = os.path.dirname(os.path.abspath(__file__))
    _project_root = os.path.abspath(os.path.join(_this_dir, "..", "..", ".."))
    _fallback_env = os.path.join(_project_root, ".env")
    if os.path.exists(_fallback_env):
        load_dotenv(dotenv_path=_fallback_env, override=False)


class Settings:
    def __init__(self):
        self.GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
        self.GITHUB_TOKEN: Optional[str] = os.getenv("GITHUB_TOKEN") or None
        self.SUPABASE_URL: Optional[str] = os.getenv("SUPABASE_URL") or None
        self.SUPABASE_SERVICE_KEY: Optional[str] = os.getenv("SUPABASE_SERVICE_KEY") or None
        self.SUPABASE_JWT_SECRET: Optional[str] = (
            os.getenv("SUPABASE_JWT_SECRET") or self.SUPABASE_SERVICE_KEY
        )
        self.MOCK_AUTH: bool = os.getenv("MOCK_AUTH", "false").lower() == "true"
        self.CACHE_DIR: str = os.getenv("CACHE_DIR", "./data/cache")
        self.FAISS_INDEX_DIR: str = os.getenv("FAISS_INDEX_DIR", "./data/indices")
        self.MAX_REQUESTS_PER_HOUR: int = int(os.getenv("MAX_REQUESTS_PER_HOUR", "100"))
        self.ALLOWED_ORIGINS: str = os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
        )

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]


settings = Settings()
