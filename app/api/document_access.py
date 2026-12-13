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

    @classmethod
    def load(cls, filename: str):
        policy = json.loads(Path(filename).read_text(encoding="utf-8"))
        if set(policy) != {"keys", "subjects"} or not isinstance(policy["keys"], dict) or not isinstance(policy["subjects"], dict):
            raise ValueError("Document policy requires keys and subjects mappings.")
        owners = {}
        grants = {}
        for subject, names in policy["subjects"].items():
            if not subject or not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
                raise ValueError("Subjects require an array of exact source names.")
            sources = tuple(sorted(set(names)))
            # A grant change isolates previously stored transcripts containing revoked evidence.
            version = hashlib.sha256(json.dumps([subject, sources], ensure_ascii=False).encode()).hexdigest()
            owner = "scoped-" + version
            owners[subject] = owner
            grants[owner] = sources
        identities = {}
        for digest, subject in policy["keys"].items():
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest) or subject not in owners:
                raise ValueError("Each SHA-256 key fingerprint must map to a configured subject.")
            identities[digest] = owners[subject]
        return cls(identities, grants)

    def filter_for(self, principal):
        sources = self.sources.get(principal, ())
        if not sources:
            return None
        return models.Filter(must=[models.FieldCondition(key="source", match=models.MatchAny(any=list(sources)))])
