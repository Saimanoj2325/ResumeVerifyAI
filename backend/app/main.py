from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from app.config import settings
from app.rate_limiter import limiter
from app.utils.logging import setup_logging, logger
from app.models import HealthResponse
import time

# Initialize structured logging
setup_logging()

app = FastAPI(
    title="ResumeVerify AI API",
    description="RAG-Powered Multi-Agent Resume Credibility & Intelligence Engine",
    version="1.1.0"
)

from app.api.verify import router as verify_router

# Connect SlowAPI to the FastAPI state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Configure CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(verify_router)


# Request duration logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    
    # Log incoming request summary
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=round(duration * 1000, 2)
    )
    return response

from fastapi.responses import JSONResponse

@app.get("/api/health", response_model=HealthResponse)
@limiter.limit("5/hour")
def health_check(request: Request):
    """
    Health check endpoint returning application status, version, and Groq API availability status.
    """
    # Simply check if the GROQ_API_KEY environment variable is populated
    groq_status = "Available" if settings.GROQ_API_KEY else "Unavailable"
    
    return JSONResponse(content={
        "status": "healthy",
        "version": "1.1.0",
        "groq_quota_remaining": groq_status
    })
