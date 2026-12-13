import uuid
import hashlib
import hmac
from typing import Optional
from fastapi import Request, Response, HTTPException, status
from app.config import settings
from app.api.document_access import DocumentPolicy

COOKIE_NAME = "trustrag_user_id"


def load_document_policy():
    if settings.DOCUMENT_ACCESS_MODE == "shared" and not settings.DOCUMENT_POLICY_FILE:
        return None
    if settings.DOCUMENT_ACCESS_MODE != "restricted" or settings.AUTH_MODE != "apikey" or not settings.DOCUMENT_POLICY_FILE:
        raise RuntimeError("Restricted document access requires API-key authentication and a policy file.")
    return DocumentPolicy.load(settings.DOCUMENT_POLICY_FILE)


document_policy = load_document_policy()


def get_current_user(request: Request, response: Optional[Response] = None) -> str:
    """
    Derives the authenticated or anonymous user_id based on AUTH_MODE.
    Supports:
    - none: Issues an anonymous user ID cookie if absent. Accepts X-User-ID for testing.
    - apikey: Validates X-API-Key against settings.API_KEYS.
    Unsupported authentication modes fail closed.
    """
    mode = getattr(settings, "AUTH_MODE", "none").lower()

    if mode == "apikey":
        api_key = request.headers.get("x-api-key") or request.headers.get("X-API-Key")
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing X-API-Key header.",
                headers={"WWW-Authenticate": "ApiKey"}
            )
        valid_keys = getattr(settings, "API_KEYS", [])
        if not any(hmac.compare_digest(api_key.encode(), key.encode()) for key in valid_keys):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API Key.",
                headers={"WWW-Authenticate": "ApiKey"}
            )
        # Derive stable user_id from key
        digest = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
        if document_policy is not None:
            principal = document_policy.identities.get(digest)
            if principal is None:
                raise HTTPException(403, "No document principal configured.")
            return principal
        return f"apikey-{digest[:12]}"

    if mode != "none":
        raise HTTPException(status_code=503, detail="Authentication is unavailable.")

    # Default: AUTH_MODE="none" (Anonymous cookie mode)
    # Allow X-User-ID override for automated test isolation
    header_user_id = request.headers.get("x-user-id") or request.headers.get("X-User-ID")
    if header_user_id and header_user_id.strip():
        return header_user_id.strip()

    cookie_user_id = request.cookies.get(COOKIE_NAME)
    if cookie_user_id and cookie_user_id.strip():
        return cookie_user_id.strip()

    # Generate fresh anonymous user ID
    new_user_id = f"anon-{uuid.uuid4().hex[:12]}"
    if response is not None:
        response.set_cookie(
            key=COOKIE_NAME,
            value=new_user_id,
            httponly=True,
            samesite="lax",
            max_age=365 * 24 * 3600
        )
    return new_user_id
