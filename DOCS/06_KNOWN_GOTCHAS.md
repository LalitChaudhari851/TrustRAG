# Operational troubleshooting

| Symptom | First checks and safe recovery |
|---|---|
| Compose cannot start | Check that deploy/private/api.env and policy.json exist, are readable by the correct process and have restrictive host ACLs. Validate with docker compose config --quiet. Avoid dumping resolved credentials. |
| 401 or 403 | Check the reviewer key, allowlist, exact SHA-256 fingerprint, subject, grants and thread owner. Restart after changes. Never switch to anonymous mode to repair access. |
| 422 | Check JSON field types, nonblank question up to 8,000 characters, IDs up to 128 characters and the retrieval enum. Inputs are intentionally absent from validation errors. |
| 429 or delayed answers | Review peer-based quotas, shared proxy IP and provider budgets. Back off and inspect terminal events. Do not blindly replay partial turns. |
| Liveness works but /ready is 503 | Check a nonempty index, correct named dense dimensions and hybrid sparse field. Check chat schema and DB connectivity. Inspect restricted logs using the request ID. Confirm the policy and models separately. |
| UI service waiting on dependency | Run the initial ingestion first. Check /ready, model downloads, cache permissions and memory. Recreate the UI with the API if its network namespace changed. |
| Model cache missing | The encoder, MPNet ingestion tokenizer, BM25 and FlashRank need their own files. Prepare all four before disabling network access. Check that the runtime UID can read and write its caches. |
| Embedded storage locked | Stop all serving workers before indexing. Use a single process per local index path. Never remove an active lock. |
| Manifest cannot be published | Stop concurrent writers, check permissions, temporary file locks and disk space. Back up both stores. Reconcile the affected document against source hashes and point counts and replay that input. For corrupt manifests restore a known matched pair or rebuild a separate index. |
| Interrupted stream or guard outage | Treat missing done, an error event or a failed dependency as incomplete. Confirm provider availability and credentials with an approved test. Keep fail-closed guards enabled. |
| Release scan fails or times out | Record the image ID. Inspect the package and its transitive requirements. Restore connectivity or update the scanner database and rerun the complete check. A missing result cannot authorize release. |

[Configuration](05_ENVIRONMENT_VARIABLES.md) · [Cold restore and rollback](../AWS_DEPLOYMENT_GUIDE.md#backup-restore-and-rollback) · [Known limitations](../KNOWN_LIMITATIONS.md)
