"""Deployment-owned document grants. Source IDs match ingestion's relative source field."""
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from qdrant_client import models


@dataclass(frozen=True)
class DocumentPolicy:
    identities: dict[str, str]
    sources: dict[str, tuple[str, ...]]
    uploaders: frozenset[str] = frozenset()

    @classmethod
    def load(cls, filename: str):
        policy = json.loads(Path(filename).read_text(encoding="utf-8"))
        if (not isinstance(policy, dict)
                or set(policy) - {"keys", "subjects", "upload_subjects"}
                or not isinstance(policy.get("keys"), dict)
                or not isinstance(policy.get("subjects"), dict)):
            raise ValueError("Document policy requires keys and subjects mappings.")
        writers = policy.get("upload_subjects", [])
        if not isinstance(writers, list) or any(not isinstance(s, str) or s not in policy["subjects"] for s in writers):
            raise ValueError("Upload privileges require explicitly defined subjects.")
        owners = {}
        grants = {}
        for subject, names in policy["subjects"].items():
            if not subject or not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
                raise ValueError("Subjects require an array of exact source names.")
            sources = tuple(sorted(set(names)))
            # A grant change isolates previously stored transcripts containing revoked evidence.
            scope = [subject, sources, "uploads"] if subject in writers else [subject, sources]
            version = hashlib.sha256(json.dumps(scope, ensure_ascii=False).encode()).hexdigest()
            owner = "scoped-" + version
            owners[subject] = owner
            grants[owner] = sources
        identities = {}
        for digest, subject in policy["keys"].items():
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest) or subject not in owners:
                raise ValueError("Each SHA-256 key fingerprint must map to a configured subject.")
            identities[digest] = owners[subject]
        return cls(identities, grants, frozenset(owners[s] for s in writers))

    def published(self, principal):
        if principal not in self.uploaders:
            return {}
        from app.models.documents import published
        return published(principal)

    def permits(self, principal, documents):
        uploads = None
        for doc in documents:
            kind = doc.get("source_type") or ""
            if kind.startswith("managed:"):
                if uploads is None:
                    uploads = self.published(principal)
                if kind not in uploads or uploads[kind] != doc.get("source"):
                    return False
            elif doc.get("source") not in self.sources.get(principal, ()):
                return False
        return True

    def filter_for(self, principal, *, document_names=None):
        sources = self.sources.get(principal, ())
        uploads = self.published(principal)
        if document_names:
            # Resolve every requested file inside the current grants. A missing or
            # ambiguous name must never broaden the search to the whole library.
            sources = tuple(name for name in sources if name.casefold() in document_names)
            uploads = {uid: name for uid, name in uploads.items() if name.casefold() in document_names}
            matches = [name.casefold() for name in (*sources, *uploads.values())]
            if len(matches) != len(document_names) or set(matches) != document_names:
                return None
        choices = []
        if sources:
            choices.append(models.Filter(
                must=[models.FieldCondition(key="source", match=models.MatchAny(any=list(sources)))],
                must_not=[managed_marker()],
            ))
        if uploads:
            choices.append(models.Filter(must=[
                managed_marker(), models.FieldCondition(key="source_type", match=models.MatchAny(any=list(uploads))),
            ]))
        return models.Filter(should=choices) if choices else None


def managed_marker():
    return models.FieldCondition(key="managed_upload", match=models.MatchValue(value=True))
