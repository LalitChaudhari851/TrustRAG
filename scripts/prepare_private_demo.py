"""Create fresh private Compose inputs for a single reviewer. Never print credentials."""

import json
import os
import re
import sys
from getpass import getpass
from hashlib import sha256
from pathlib import Path


def prepare(directory: Path, groq: str, access: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", groq):
        raise ValueError("Invalid provider key format.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", access) or access == groq:
        raise ValueError(
            "Use a distinct random reviewer key of at least 32 URL-safe characters."
        )
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    policy = {
        "keys": {sha256(access.encode()).hexdigest(): "reviewer"},
        "subjects": {"reviewer": ["guide.txt"]},
    }
    descriptor = os.open(
        directory / "api.env", os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600
    )
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(f"GROQ_API_KEY={groq}\nAPI_KEYS={access}\n")
    (directory / "policy.json").write_text(
        json.dumps(policy, indent=2), encoding="utf-8"
    )
    docs = directory / "docs"
    docs.mkdir()
    (docs / "guide.txt").write_text(
        "The Alder platform retains rejected manifests for exactly 37 hours. "
        "The Alder registry mirror serves on TCP port 7447.",
        encoding="utf-8",
    )


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "deploy/private"
    if target.exists():
        sys.exit(
            "Private configuration already exists. Review it manually before rotating."
        )
    if not sys.stdin.isatty():
        sys.exit("Use a private interactive terminal.")
    prepare(
        target,
        getpass("Groq key: "),
        getpass("New random reviewer key from your password manager: "),
    )
    print(
        "Private inputs created. Verify directory permissions before starting Compose."
    )
