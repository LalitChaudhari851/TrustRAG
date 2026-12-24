"""Small, operator-enabled upload library for one API worker."""
import asyncio
import logging
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import unquote
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, Header, HTTPException, Request, Response
from qdrant_client import models
from starlette.concurrency import run_in_threadpool

from app.api import auth
from app.api.document_access import managed_marker
from app.api.ratelimit import limiter
from app.config import settings
from app.models import documents as store
from app.services.retrieval import qdrant_service
from app.services.retrieval.suggestions import cached_suggestions

router = APIRouter(prefix="/v1/documents", tags=["Documents"])
logger = logging.getLogger(__name__)
MAX_BYTES = 4 * 1024 * 1024
MEDIA = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}
mutation = Lock()


def owner_for(request):
    owner = auth.get_current_user(request)
    policy = auth.document_policy
    if settings.AUTH_MODE != "apikey" or policy is None or owner not in policy.uploaders:
        raise HTTPException(403, "Document management is not enabled for this key.")
    return owner


def metadata(request, encoded):
    name = unquote(encoded)
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_ .()-]{0,110}\.(pdf|docx|txt)", name, re.I | re.ASCII)
            or ".." in name or re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", name.split(".")[0].strip(), re.I)):
        raise HTTPException(422, "Invalid document name.")
    suffix = Path(name).suffix.lower()
    if request.headers.get("content-type", "").split(";")[0].lower().strip() != MEDIA[suffix]:
        raise HTTPException(415, "Unexpected file type.")
    length = request.headers.get("content-length", "")
    if not re.fullmatch(r"[0-9]{1,12}", length) or request.headers.get("transfer-encoding"):
        raise HTTPException(411, "A fixed upload size is required.")
    if not 0 < int(length) <= MAX_BYTES:
        raise HTTPException(413, "Expected a nonempty file up to 4 MiB.")
    return name, suffix, int(length)


def validate_content(path):
    raw = path.read_bytes()
    if path.suffix == ".pdf":
        if not re.match(rb"%PDF-\d\.\d", raw) or b"%%EOF" not in raw[-1024:]:
            return False
        from pypdf import PdfReader
        try:
            pdf = PdfReader(path)
            return not pdf.is_encrypted and 0 < len(pdf.pages) <= 100
        except Exception:
            return False
    if path.suffix == ".txt":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            return False
        return bool(text.strip() and not raw.startswith((b"%PDF-", b"PK\x03\x04"))
                    and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text))
    if not raw.startswith(b"PK\x03\x04"):
        return False
    try:
        with ZipFile(path) as archive:
            files = archive.infolist()
            if len(files) > 512 or sum(f.file_size for f in files) > 16 * 1024 * 1024:
                return False
            names = set(archive.namelist())
            if len(names) != len(files) or not {"[Content_Types].xml", "word/document.xml", "_rels/.rels"} <= names:
                return False
            for entry in files:
                name = entry.filename
                if (entry.flag_bits & 1 or entry.compress_type not in (0, 8)
                        or name.startswith("/") or "\\" in name or ".." in name.split("/")
                        or name.lower().endswith((".bin", ".exe"))):
                    return False
                if name.endswith((".xml", ".rels")):
                    content = archive.read(entry)
                    if b"<!DOCTYPE" in content or b"<!ENTITY" in content:
                        return False
            return True
    except (BadZipFile, ValueError, RuntimeError, OSError):
        return False


def vector_filter(uid):
    return models.Filter(must=[
        managed_marker(),
        models.FieldCondition(key="source_type", match=models.MatchValue(value="managed:" + uid)),
    ])


def purge(uid):
    client, collection = qdrant_service.client, settings.QDRANT_COLLECTION
    if client.collection_exists(collection):
        scope = vector_filter(uid)
        client.delete(collection_name=collection, points_selector=scope, wait=True)
        if client.count(collection, count_filter=scope, exact=True).count:
            raise RuntimeError("Vector cleanup incomplete.")


def ingest(owner, uid, name, path):
    from app.ingestion import processor
    if not validate_content(path):
        raise HTTPException(415, "Invalid file content.")
    if not store.begin_index(owner, uid, processor.get_file_hash(path)):
        raise HTTPException(409, "Duplicate document.")
    try:
        client = qdrant_service.client
        chunks = processor.index_upload(str(path), name, uid, client, settings.QDRANT_COLLECTION)
        if not chunks or client.count(settings.QDRANT_COLLECTION, count_filter=vector_filter(uid),
                                      exact=True).count != len(chunks):
            raise ValueError("Incomplete index.")
        store.update(owner, uid, "ready", chunks=len(chunks))
    except Exception as exc:
        logger.warning("Upload indexing failed (%s)", type(exc).__name__)
        store.update(owner, uid, "cleanup_required")
        try:
            purge(uid)
        except Exception as cleanup:
            logger.warning("Upload cleanup pending (%s)", type(cleanup).__name__)
            return
        store.update(owner, uid, "failed")


def attach_suggestions(docs):
    client, collection = qdrant_service.client, settings.QDRANT_COLLECTION
    enriched = []
    for item in docs:
        if item.status == "ready" and item.chunks > 0:
            def load_payloads(uid=item.id):
                if not client.collection_exists(collection):
                    return []
                points, _ = client.scroll(
                    collection_name=collection,
                    scroll_filter=vector_filter(uid),
                    limit=16,
                    with_payload=True,
                    with_vectors=False,
                )
                return [p.payload or {} for p in points]

            suggestions = cached_suggestions(item.id, item.chunks, load_payloads)
            enriched.append(item.model_copy(update={"suggestions": suggestions}))
        else:
            enriched.append(item)
    return enriched


@router.get("", response_model=list[store.Document])
def list_documents(request: Request):
    return attach_suggestions(store.inventory(owner_for(request)))


@router.get("/{document_id}", response_model=store.Document)
def document_status(request: Request, document_id: str):
    rows = store.inventory(owner_for(request), document_id)
    if not rows:
        raise HTTPException(404, "Document unavailable.")
    return attach_suggestions(rows)[0]


@router.post("", response_model=store.Document, status_code=201,
             openapi_extra={"requestBody": {"required": True, "content": {
                 mime: {"schema": {"type": "string", "format": "binary"}} for mime in MEDIA.values()
             }}})
@limiter.limit("10/minute")
async def upload_document(request: Request, x_file_name: str = Header(max_length=360)):
    owner = owner_for(request)
    name, suffix, size = metadata(request, x_file_name)
    if not mutation.acquire(blocking=False):
        raise HTTPException(409, "Document library busy.")
    try:
        uid = await run_in_threadpool(store.reserve, owner, name, size)
        if not uid:
            raise HTTPException(409, "Name already used or library full.")
        with TemporaryDirectory(prefix="trustrag-upload-") as directory:
            # The supplied name is metadata only. No user-controlled path ever reaches a loader.
            path = Path(directory) / ("document" + suffix)
            try:
                received = reported = 0
                async with asyncio.timeout(60):
                    with path.open("xb") as output:
                        async for block in request.stream():
                            received += len(block)
                            if received > size:
                                raise HTTPException(413, "Upload exceeds declared size.")
                            output.write(block)
                            if received - reported >= 131072:
                                await run_in_threadpool(store.update, owner, uid, "uploading", received)
                                reported = received
                if received != size:
                    raise HTTPException(400, "Incomplete upload.")
                await run_in_threadpool(ingest, owner, uid, name, path)
            except BaseException:
                # Only forget an unindexed reservation. Never lose an outstanding cleanup task.
                rows = store.inventory(owner, uid)
                if rows and rows[0].status == "uploading":
                    store.discard(owner, uid)
                raise
        return store.inventory(owner, uid)[0]
    except TimeoutError:
        raise HTTPException(408, "Transfer timed out.") from None
    finally:
        mutation.release()


@router.delete("/{document_id}", status_code=204)
def delete_document(request: Request, document_id: str):
    owner = owner_for(request)
    if not mutation.acquire(blocking=False):
        raise HTTPException(409, "Document library busy.")
    try:
        if not store.inventory(owner, document_id):
            raise HTTPException(404, "Document unavailable.")
        # Commit revocation before contacting the vector store. Failed purges are retryable.
        store.update(owner, document_id, "cleanup_required")
        try:
            purge(document_id)
        except Exception:
            raise HTTPException(503, "Cleanup incomplete. Retry deletion.") from None
        store.discard(owner, document_id)
        return Response(status_code=204)
    finally:
        mutation.release()
