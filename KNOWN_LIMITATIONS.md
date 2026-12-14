# TrustRAG v1.0 review | Known limitations

The [validation report](FINAL_VALIDATION_REPORT.md) controls deployment scope. These limitations remain after maintenance.

## Evidence and reliability

- The [Atlas study](GENERALIZATION_AND_RELIABILITY.md) missed four tasks, including difficult cross-document and policy cases. It reported 13/15 multi-source successes, 9/11 indirect relationships and 8/9 evidence-based negatives. Crowded candidate pools can omit the needed file. Linking references can also displace a valid source. Results on synthetic data do not establish performance on unfamiliar business documents.
- One inline citation was incorrect and one assessed claim lacked citation coverage. A range check cannot establish factual entailment. Require human review for consequential uses.
- Groq availability, rate limits, model retirement, provider policy decisions and timeouts remain external dependencies. A closed guard prevents an unsafe fallback but can reject legitimate questions during an outage. A disconnected stream can expose partial text before failure. A client must discard incomplete results and avoid automatic duplicate submissions.
- Readiness covers the index and chat store. It cannot guarantee successful guard, tokenizer, sparse encoder, reranker or generation calls. Use a separate end-to-end canary.
- Vector writes, processed outputs and the local manifest lack a distributed transaction. A failed batch can require reconciliation. Deleted files, source renames, permission changes, and model changes require an explicit lifecycle process. An image rollback alone cannot restore data.

## Security and operability

- Treat submitted documents as trusted inputs only. A malicious document may influence a model despite prompt separation. Parser isolation, malware scanning, resource budgets and adversarial independent review remain necessary before accepting uploads.
- Static API keys and source-name grants provide a limited identity model. No SSO, automated revocation, tamper-evident audit or database-enforced tenant isolation was validated. A reused name or subject can grant unintended access. Conversation records can outlive access changes. No retention or privacy compliance guarantee.
- Raw source text, prompts, chat, snippets, feedback, manifests and backups require protection. Model requests transfer content to an external provider. Existing public evidence may also include prompts and trace data. Secret scanners cannot approve a dataset for publication.
- Peer quotas can be shared behind the UI or a proxy. No distributed abuse controls, tested public TLS ingress, production SLO, regional failover or independently witnessed disaster recovery. A single instance and local volume remain failure domains.
- The historical workstation has unresolved dependency findings. Use fresh release environments. Check [the audit](FINAL_SECURITY_AUDIT.md) for image findings and the temporary JSON fork's maintenance deadline. Rebuilds can change transitive packages, OS libraries and model files. Revalidate the exact artifacts before any promotion.
- A private demo assumes an approved reviewer, restricted network and fictional or explicitly approved non-sensitive data. Public code review and public application hosting are separate decisions.
