import os
import sys
import time
import tempfile
from pathlib import Path
from filelock import FileLock
import uuid
import json
import hashlib
from typing import Optional, List, Dict, Any
import logfire

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.config import settings
from app.services.retrieval.embedding import (
    embed_texts,
    embed_sparse_texts,
    get_embedding_dim,
    get_embedding_identity,
)
from app.ingestion.loaders.pdf import parse_pdf
from app.ingestion.loaders.html import parse_html
from app.ingestion.loaders.text import parse_text
from app.ingestion.loaders.office import parse_docx, parse_pptx
from app.ingestion.chunking.splitter import split_units

if __name__ == "__main__":
    logfire.configure(service_name="enterprise-ingestion-service")

PROCESSED_DATA_DIR = os.getenv("PROCESSED_DATA_DIR") or "processed_data"
PROJECT_UUID_NAMESPACE = uuid.UUID(settings.PROJECT_UUID_NAMESPACE)

from app.services.retrieval.qdrant_service import client as qdrant_client




def compute_point_id(filename: str, chunk_index: int, text: str) -> str:
    """
    Computes a deterministic, idempotent UUID5 using a project-specific namespace.
    """
    content_hash = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]
    unique_key = f"{filename}:{chunk_index}:{content_hash}"
    return str(uuid.uuid5(PROJECT_UUID_NAMESPACE, unique_key))


def save_processed_locally(data: dict, source_type: str, filename: str) -> str:
    """Save parsed chunk metadata as JSON in processed_data/<source_type>/."""
    folder = os.path.join(PROCESSED_DATA_DIR, source_type)
    dest = os.path.join(folder, f"{filename}.json")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return dest


def ensure_collection_exists(
    client: QdrantClient,
    collection_name: str,
    wipe: bool = False
) -> None:
    """
    Ensures the target collection exists with named dense and FastEmbed BM25 sparse vectors.
    Sets modifier=models.Modifier.IDF on the sparse vector.
    """
    if wipe and client.collection_exists(collection_name):
        logfire.warning(f"Wiping existing collection '{collection_name}' as requested.")
        client.delete_collection(collection_name)

    if not client.collection_exists(collection_name):
        dim = get_embedding_dim()
        logfire.info(f"Creating collection '{collection_name}' with dense ({dim}-dim) and sparse (BM25 IDF)...")
        client.create_collection(
            collection_name=collection_name,
            vectors_config={
                "dense": models.VectorParams(
                    size=dim,
                    distance=models.Distance.COSINE,
                )
            },
            sparse_vectors_config={
                "sparse": models.SparseVectorParams(
                    modifier=models.Modifier.IDF
                )
            },
        )
        logfire.info(f"✅ Collection '{collection_name}' created successfully.")

    # Ensure required payload indices exist for filtering & deletion
    try:
        client.create_payload_index(
            collection_name=collection_name,
            field_name="source",
            field_schema=models.PayloadSchemaType.KEYWORD,
        )
        client.create_payload_index(
            collection_name=collection_name,
            field_name="source_type",
            field_schema=models.PayloadSchemaType.KEYWORD,
        )
        client.create_payload_index(
            collection_name=collection_name,
            field_name="managed_upload",
            field_schema=models.PayloadSchemaType.BOOL,
        )
    except Exception as e:
        logfire.info("Payload index check", error_type=type(e).__name__)


SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf", ".docx", ".pptx", ".html", ".htm"}
MANIFEST_FILE = os.path.join(PROCESSED_DATA_DIR, "ingestion_manifest.json")


def load_manifest() -> dict:
    if os.path.exists(MANIFEST_FILE):
        try:
            with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError) as exc:
            raise RuntimeError("Cannot read ingestion manifest. Restore or reconcile it before indexing.") from exc
    return {}


def save_manifest(manifest: dict) -> None:
    """Publish one complete checkpoint. Never truncate a locked destination."""
    target = Path(MANIFEST_FILE).absolute()
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(mode="w", dir=target.parent, encoding="utf-8", delete=False)
    try:
        with temp:
            json.dump(manifest, temp, indent=2)
            temp.flush()
            os.fsync(temp.fileno())
        for attempt in range(9):
            try:
                os.replace(temp.name, target)
                return
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32) or attempt == 8:
                    raise
                # Windows indexers can briefly hold a sharing-denying handle.
                time.sleep(min(1.0, 0.05 * 2**attempt))
    finally:
        Path(temp.name).unlink(missing_ok=True)


def get_file_hash(file_path: str) -> str:
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


CHUNKING_CONFIG_VERSION = "v3.1-tokenguard-merge-384max"


def process_file(
    file_path: str,
    filename: str,
    source_type: str,
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None,
    force_reindex: bool = False
) -> List[Dict[str, Any]]:
    """Serialize manifest updates and concurrent replacements in a shared local workspace."""
    os.makedirs(os.path.dirname(os.path.abspath(MANIFEST_FILE)), exist_ok=True)
    with FileLock(MANIFEST_FILE + ".lock"):
        return _index_file(file_path, filename, source_type, client, collection_name, force_reindex)


def index_upload(file_path, filename, document_id, client, collection_name):
    """Use the same loaders, splitter, embeddings and writes without CLI files."""
    ensure_collection_exists(client, collection_name)
    return _index_file(file_path, filename, "managed:" + document_id, client, collection_name, True, managed=True)


def _index_file(file_path, filename, source_type, client, collection_name, force_reindex, *, managed=False):
    target_client = client or qdrant_client
    target_collection = collection_name or settings.QDRANT_COLLECTION
    embedding_model_name = get_embedding_identity()

    file_hash = get_file_hash(file_path)
    manifest_key = json.dumps([target_collection, source_type, filename])
    source_conditions = [
        models.FieldCondition(key="source", match=models.MatchValue(value=filename)),
        models.FieldCondition(key="source_type", match=models.MatchValue(value=source_type)),
    ]
    revision = hashlib.sha256(json.dumps([file_hash, CHUNKING_CONFIG_VERSION, embedding_model_name]).encode()).hexdigest()
    revision_condition = models.FieldCondition(key="revision", match=models.MatchValue(value=revision))
    manifest = {} if managed else load_manifest()

    if not force_reindex and manifest_key in manifest:
        entry = manifest[manifest_key]
        if (
            entry.get("status") == "completed"
            and entry.get("hash") == file_hash
            and entry.get("config_version") == CHUNKING_CONFIG_VERSION
            and entry.get("embedding_model") == embedding_model_name
            and entry.get("collection") == target_collection
            and target_client.count(target_collection, count_filter=models.Filter(must=source_conditions + [revision_condition])).count == entry.get("chunks_count")
            and not target_client.count(target_collection, count_filter=models.Filter(must=source_conditions, must_not=[revision_condition])).count
        ):
            logfire.info(f"⏩ Resumable Ingest: Skipping {filename} (cached for collection='{target_collection}', config='{CHUNKING_CONFIG_VERSION}', model='{embedding_model_name}').")
            return []

    with logfire.span("Processing File", file=filename, source=source_type):
        try:
            # 1. Extract structured units based on file extension
            ext = filename.lower().rsplit(".", 1)[-1]
            if ext == "pdf":
                units = parse_pdf(file_path)
            elif ext in ("html", "htm"):
                units = parse_html(file_path)
            elif ext in ("txt", "md", "markdown"):
                units = parse_text(file_path)
            elif ext == "docx":
                units = parse_docx(file_path)
            elif ext == "pptx":
                units = parse_pptx(file_path)
            else:
                logfire.warning(f"Skipping unsupported file type: {filename}")
                return []

            if managed and sum(len(unit["text"]) for unit in units) > 250_000:
                raise ValueError("Extracted document exceeds upload limit.")
            chunks = split_units(units, chunk_size=1200, chunk_overlap=200) if units else []
            if managed and len(chunks) > 256:
                raise ValueError("Too many document chunks.")
            if not chunks:
                if target_client.count(target_collection, count_filter=models.Filter(must=source_conditions)).count:
                    raise ValueError("Replacement contains no extractable text. Existing index retained.")
                return []

            # 5. Embed (Dense + BM25 Sparse)
            texts = [c["text"] for c in chunks]
            dense_vectors = embed_texts(texts)
            sparse_vectors = embed_sparse_texts(texts)

            # 6. Build PointStructs with deterministic UUID5 IDs
            points = []
            for c, dense_vec, sparse_vec in zip(chunks, dense_vectors, sparse_vectors, strict=True):
                identity = filename if source_type == "true" else json.dumps([source_type, filename])
                pid = compute_point_id(identity, c["chunk_index"], c["text"])
                payload = {
                    "text": c["text"],
                    "revision": revision,
                    "source": filename,
                    "source_type": source_type,
                    "chunk_index": c["chunk_index"],
                    "section": c.get("section", "General"),
                }
                if managed:
                    payload["managed_upload"] = True
                if "page" in c:
                    payload["page"] = c["page"]
                    if "total_pages" in c:
                        payload["total_pages"] = c["total_pages"]
                if "slide" in c:
                    payload["slide"] = c["slide"]

                points.append(
                    models.PointStruct(
                        id=pid,
                        vector={
                            "dense": dense_vec,
                            "sparse": sparse_vec,
                        },
                        payload=payload,
                    )
                )

            # Invalidate the previous cache entry before the first index mutation.
            if manifest_key in manifest:
                del manifest[manifest_key]
                save_manifest(manifest)

            # 7. Upsert into Qdrant in batches with per-batch logging
            BATCH_SIZE = 50
            total_batches = (len(points) + BATCH_SIZE - 1) // BATCH_SIZE
            for b_idx in range(0, len(points), BATCH_SIZE):
                batch_points = points[b_idx : b_idx + BATCH_SIZE]
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        target_client.upsert(
                            collection_name=target_collection,
                            points=batch_points,
                            wait=True,
                        )
                        break
                    except Exception as upsert_err:
                        if attempt == max_retries - 1:
                            raise upsert_err
                        logfire.warning("Index write retry", attempt=attempt+1, error_type=type(upsert_err).__name__)
                        time.sleep(3.0)
                b_num = (b_idx // BATCH_SIZE) + 1
                logfire.info(f"  [Batch {b_num}/{total_batches}] Upserted {len(batch_points)} points for {filename} to '{target_collection}'")

            # Remove only obsolete chunks after every replacement batch is acknowledged.
            target_client.delete(
                collection_name=target_collection,
                points_selector=models.Filter(
                    must=source_conditions,
                    must_not=[revision_condition],
                ),
                wait=True,
            )
            if managed:
                return chunks
            save_processed_locally({"filename": filename, "source_type": source_type, "chunks": chunks}, source_type, filename)
            # 8. Record in manifest
            manifest[manifest_key] = {
                "filename": filename,
                "hash": file_hash,
                "config_version": CHUNKING_CONFIG_VERSION,
                "embedding_model": embedding_model_name,
                "collection": target_collection,
                "status": "completed",
                "chunks_count": len(points),
                "source_type": source_type
            }
            try:
                save_manifest(manifest)
            except OSError as exc:
                raise RuntimeError(
                    "Vector writes succeeded but the manifest could not be published. "
                    "Check the state directory and repeat ingestion before serving this index."
                ) from exc
            logfire.info(f"Indexed {len(points)} points to '{target_collection}' from {filename} (manifest recorded).")
            return chunks

        except Exception as e:
            logfire.error("Ingestion failed", error_type=type(e).__name__)
            raise


def process_directory(
    dir_path: str,
    source_type: str,
    client: Optional[QdrantClient] = None,
    collection_name: Optional[str] = None
) -> None:
    """Use relative paths so identically named files in nested folders stay distinct."""
    root = Path(dir_path)
    for folder, directories, files in os.walk(root, followlinks=False):
        directories.sort()
        for filename in sorted(files):
            path = Path(folder) / filename
            if path.is_symlink() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            process_file(str(path), path.relative_to(root).as_posix(), source_type,
                         client=client, collection_name=collection_name)


def run_universal_ingestion(
    base_dir: str,
    explicit_source_type: Optional[str] = None,
    wipe: bool = False,
    collection_name: Optional[str] = None
) -> None:
    """
    Scans base_dir and ingests all documents into the specified collection.
    """
    col_name = collection_name or settings.QDRANT_COLLECTION
    with logfire.span("Universal Ingestion Started", base_directory=base_dir, collection=col_name):
        ensure_collection_exists(qdrant_client, col_name, wipe=wipe)

        subdirs = [
            d for d in os.listdir(base_dir)
            if os.path.isdir(os.path.join(base_dir, d))
        ]

        if explicit_source_type or not subdirs:
            if explicit_source_type:
                source_type = explicit_source_type
            else:
                base_name = os.path.basename(os.path.normpath(base_dir)).lower()
                source_type = (
                    "true" if "true" in base_name
                    else "noisy" if "noisy" in base_name
                    else "general"
                )
            process_directory(base_dir, source_type, client=qdrant_client, collection_name=col_name)
        else:
            for path in sorted(Path(base_dir).iterdir()):
                if path.is_file() and not path.is_symlink() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                    process_file(str(path), path.name, "general", client=qdrant_client, collection_name=col_name)
            for subdir in sorted(subdirs):
                if Path(base_dir, subdir).is_symlink():
                    continue
                source_type = (
                    "true" if "true" in subdir.lower()
                    else "noisy" if "noisy" in subdir.lower()
                    else subdir
                )
                process_directory(
                    os.path.join(base_dir, subdir),
                    source_type,
                    client=qdrant_client,
                    collection_name=col_name
                )


if __name__ == "__main__":
    wipe_requested = "--wipe" in sys.argv
    clean_args = [a for a in sys.argv if a != "--wipe"]

    target_dir = clean_args[1] if len(clean_args) > 1 else "DATA"
    explicit_type = clean_args[2] if len(clean_args) > 2 else None

    if not os.path.exists(target_dir):
        print(f"Error: path '{target_dir}' does not exist.")
        sys.exit(1)

    run_universal_ingestion(target_dir, explicit_source_type=explicit_type, wipe=wipe_requested)
    logfire.info("Ingestion job completed.")
