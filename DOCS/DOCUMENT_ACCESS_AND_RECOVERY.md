# Document authorization and chat recovery

Both inference APIs filter Qdrant search before ranking, prompt construction, citations and retrieval traces. Restricted mode uses exact source paths from the ingestion manifest, including their relative directories. New documents are unavailable until granted. The key-to-subject mapping and source assignments are operator-managed deployment inputs.

## Configure restricted serving

Set `AUTH_MODE=apikey`, provision independent secrets in `API_KEYS`, set `DOCUMENT_ACCESS_MODE=restricted`, and point `DOCUMENT_POLICY_FILE` to a read-only JSON file. The keys in this file are full lowercase SHA-256 fingerprints of API keys. A file has this structure. Replace the example fingerprint with the digest of the provisioned secret.

```json
{
  "keys": {
    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa": "ops-oncall"
  },
  "subjects": {
    "ops-oncall": ["runbooks/cluster.md", "runbooks/storage.pdf"]
  }
}
```

Deploy the same policy to every replica and restart workers for changes to take effect. Drain replicas using the old grants before reopening traffic after revocation. A valid API key without a mapped subject receives HTTP 403. An empty source list allows zero documents. For key rotation, map old and new key fingerprints to the same subject during the transition. An unchanged subject and set of grants keeps the same chat identity. A changed grant set starts a separate history namespace so revoked passages cannot return through old transcripts. Older transcripts still exist under their previous identity and need an administrative retention workflow. Source identifiers must remain unique within the collection.

The compatibility default `DOCUMENT_ACCESS_MODE=shared` allows authenticated users to read the same indexed corpus. Use that setting only when every caller has identical document rights. The demo's anonymous mode accepts caller-supplied identities. Never expose that mode as organizational authentication. Restricted mode requires API keys.

## Chat storage and failure semantics

Set `CHAT_DATABASE_URL` to a dedicated PostgreSQL connection string on every API replica for shared chat, feedback and turn status. Provision CREATE/ALTER privileges for initial schema setup, connection limits, encryption and backups according to the deployment. SQLite at `FEEDBACK_DB_PATH` remains supported for one instance. `DATABASE_URL` configures the separate graph checkpointer. The two URLs are independent. Switching storage starts with the target database's contents. Existing SQLite chat data requires a separately verified migration or retention plan.

An incoming streaming user message is saved as `pending`. The assistant response and transition to `completed` commit together. Handled failures mark the user message `failed`. Responses expose `reply_to` and the user message's `turn_status` in thread history. Pre-migration messages have a null status. Pending and failed user messages are excluded from future retrieval context. A process killed before cleanup can leave a pending turn. An operator or client can identify that turn; automatic resume, exactly-once client retries and recovery of a partial token stream are outside the implemented contract.

For the SQLite path, copy via the SQLite backup API or a quiescent snapshot with WAL files. For PostgreSQL, validate a restore into a separate database before switching traffic. The local recovery drill builds the current Dockerfile, runs two Uvicorn instances against one disposable PostgreSQL database, stops one instance, then reads a restored record including terminal turn state. Its scope is shared chat persistence. Vector database failover, provider availability and the external load balancer require separate drills. [Drill](../evals/remediation_20261206/deployment.py)

## Retrieval and guard configuration

Default TinyBERT retrieval requests 30 hybrid candidates. A compound question with a missing numeric or quoted code value can trigger one additional authorized search. Both semantic rankings use the configured score floor and relative threshold. With default thresholds, a unique top-ranked exact value supported by terminology in the same sentence can supply one secondary passage even when the cross-encoder drops it. Explicit threshold overrides disable this fallback. Other retrieval modes retain their previous base candidate depth. The guard uses bounded prior user text to classify follow-ups. Model failure continues to block downstream calls. For the configured GPT-OSS models the client requests JSON output and reuses the provider connection. [Groq model capabilities](https://console.groq.com/docs/model/openai/gpt-oss-20b)

Monitor application-level rejection reasons, completed turns, failed or stale pending turns, and provider and database latency alongside HTTP statuses. Validate backups, data retention, provider terms, distributed rate limits and document policy rollout in the target environment before admitting sensitive records.
