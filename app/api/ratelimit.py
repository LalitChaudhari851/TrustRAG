from slowapi import Limiter
from slowapi.util import get_remote_address
from fastapi import Request
from app.config import settings

def rate_limit_key_func(request: Request) -> str:
    """Use the peer address so caller-supplied identity hints cannot reset the quota."""
    return f"ip:{get_remote_address(request)}"

limiter = Limiter(
    key_func=rate_limit_key_func,
    storage_uri=settings.RATE_LIMIT_STORAGE_URI,
    default_limits=[getattr(settings, "RATE_LIMIT_PER_MINUTE", "60/minute")]
)
