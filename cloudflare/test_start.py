"""Run without credentials inside the rebuilt Linux API image or via unittest."""
import hashlib
import json
import os
import secrets
import stat
import sys
import tempfile
import unittest
from pathlib import Path

if Path("/app/cloudflare_start.py").is_file():
    sys.path.insert(0, "/app")
    from cloudflare_start import prepare
else:
    from cloudflare.api_start import prepare


class StartupTest(unittest.TestCase):
    def setUp(self):
        key = secrets.token_hex(32)
        database = "postgresql://tester:" + secrets.token_hex(16) + "@db.example.invalid/test?sslmode=verify-full"
        self.env = dict(
            API_KEYS=key,
            GROQ_API_KEY=secrets.token_hex(18),
            DOCUMENT_POLICY_JSON=json.dumps({
                "keys": {hashlib.sha256(key.encode()).hexdigest(): "reader"},
                "subjects": {"reader": ["example.txt"]},
            }),
            QDRANT_API_KEY=secrets.token_hex(16),
            QDRANT_CLUSTER_ENDPOINT="https://index.example.invalid:6333",
            QDRANT_COLLECTION="test",
            CHAT_DATABASE_URL=database,
            DATABASE_URL=database,
        )

    def test_policy_is_private_and_overrides_are_locked(self):
        self.env.update(AUTH_MODE="none", DOCUMENT_ACCESS_MODE="shared", ENABLE_EVAL_TRACE="true", GUARD_MODE="nemo")
        with tempfile.TemporaryDirectory() as folder:
            from unittest.mock import patch
            with patch("tempfile.tempdir", folder):
                prepare(self.env)
            filename = Path(self.env["DOCUMENT_POLICY_FILE"])
            self.assertNotIn("DOCUMENT_POLICY_JSON", self.env)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(filename.stat().st_mode), 0o600)
            self.assertEqual(json.loads(filename.read_text())["subjects"], {"reader": ["example.txt"]})
            self.assertEqual(self.env["AUTH_MODE"], "apikey")
            self.assertEqual(self.env["DOCUMENT_ACCESS_MODE"], "restricted")
            self.assertEqual(self.env["ENABLE_EVAL_TRACE"], "false")
            self.assertEqual(self.env["GUARD_MODE"], "nemo")

    def test_missing_secrets_cannot_fall_back_to_disk(self):
        for key in self.env:
            with self.subTest(name=key), self.assertRaises(ValueError):
                prepare({**self.env, key: ""})

    def test_insecure_settings_fail(self):
        invalid = [
            ("CHAT_DATABASE_URL", self.env["CHAT_DATABASE_URL"].replace("verify-full", "require")),
            ("DATABASE_URL", self.env["DATABASE_URL"].replace("verify-full", "disable")),
            ("QDRANT_CLUSTER_ENDPOINT", "http://index.example.invalid"),
            ("QDRANT_CLUSTER_ENDPOINT", ":memory:"),
            ("API_KEYS", secrets.token_hex(32)),
            ("GUARD_MODE", "off"),
        ]
        for key, value in invalid:
            with self.subTest(name=key), self.assertRaises(ValueError):
                prepare({**self.env, key: value})


if __name__ == "__main__":
    unittest.main()
