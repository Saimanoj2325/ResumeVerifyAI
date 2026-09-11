from slowapi import Limiter
from slowapi.util import get_remote_address

# Initialize SlowAPI Limiter using remote address as key
limiter = Limiter(
    key_func=get_remote_address,
    headers_enabled=True  # Adds X-RateLimit headers to responses automatically
)
