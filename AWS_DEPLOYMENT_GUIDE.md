# TrustRAG v1.1 | Private EC2 deployment

**Hold launch.** The v1.1 image checks failed. Keep RELEASE_STATUS=hold. The December 2026 cost model below is historical. Recheck pricing, credit eligibility and any uncovered costs before seeking approval. This is an operator runbook for **after** the [security decision](FINAL_VALIDATION_V1_1.md) changes and the owner approves the spend. No account, subnet, IAM policy or EC2 host was exercised. No AWS resources were created.

**Earlier v1.0 verification (two services).** Docker Compose v5.3.1 resolved the final file with temporary synthetic secrets. Project and volume names, read-only policy, API-only credentials, restricted mode, loopback bindings, UI network sharing, health dependency and required flags matched this procedure. Both amd64 image IDs matched their inventories. Offline containers confirmed UIDs 10001 and 10002. The [isolated rehearsal](evals/final_v1/compose-smoke.json) exercised ingestion, service health and UI-to-API connectivity without published ports. Linux host ACLs, IAM, transfer, tunnels, cold downloads and AWS recovery remain untested.

## Cost model

USD before taxes, no credits or commitments, Linux on demand in **us-east-1 (N. Virginia)**. This is a reference region. Confirm latency, provider policy, data location and rates for the actual account first. Prices were checked against the [AWS regional EC2 price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/us-east-1/index.csv) on 14 December 2026 using OnDemand rows effective 1 December.

| Item | Rate and quantity | 730-hour month |
|---|---|---:|
| t3.large, shared Linux, 2 vCPU and 8 GiB RAM | $0.0832/hour, SKU HBVJM3Q9S8K6MNPJ | $60.74 |
| One encrypted 60 GiB gp3 root volume | $0.08/GiB-month, SKU JG3KUJMBRGHV3N8G, baseline 3,000 IOPS and 125 MiB/s | $4.80 |
| [Standard snapshots](https://docs.aws.amazon.com/prescriptive-guidance/latest/optimize-costs-microsoft-workloads/ebs-migrate-ebs-snapshots.html) | Assumed 20 GB-month of billed incremental storage × $0.05 | $1.00 |
| [Session Manager on EC2](https://aws.amazon.com/systems-manager/pricing/) | Standard EC2 session access | $0.00 |
| **Existing approved egress, excluding usage fees** | **730 running hours** | **$66.54** |
| **Same volume and snapshot, short trial** | **24 total running hours in a month** | **$7.80** |

Formula before networking is $0.0832 × running hours + $4.80 + $1.00 if both storage assumptions hold for a month. If stopped the whole month, those two storage items still cost $5.80. Standard CPU credits avoid surplus-credit charges but may throttle sustained use. Check [EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/) and the [AWS calculator](https://calculator.aws/) before approval.

**Network sensitivity.** Prefer an existing, approved same-AZ egress route. A dedicated zonal public NAT for the private subnet with one public IPv4 costs $0.045/hour plus $0.045/GB processed (SKUs M2YSHUBETB3JX4M4 and 59S5R83GFPUAGVR5) plus [$0.005 per address-hour](https://aws.amazon.com/vpc/pricing/). At 730 hours and 10 GB processed that adds $36.95, giving **$103.49/month** running continuously or **$44.75** for the 24-hour case if NAT runs all month. Shared NAT can still bill for processing. Do not add NAT automatically. A VPC endpoint for SSM alone cannot reach Groq. Excludes internet and cross-AZ transfer, endpoint charges, image transport, object storage, optional KMS keys, logs, backup variation, extra CPU credits, taxes and Groq usage. Configure budget alerts and an end date. Alerts do not cap spending.

## Prerequisites and boundaries

- Obtain explicit release and spending approval, reviewed Git revision, all three approved Linux amd64 images, matching inventories, release gate results and a rollback set. Re-run all gates on changed images. Only fictional or explicitly approved non-sensitive documents and a trusted reviewer are in scope.
- Use one supported, patched Ubuntu Server 24.04 LTS x86-64 EC2 image, current SSM Agent (port forwarding minimum 2.3.672.0), Python 3, curl, GNU tar, ACL tools, AWS CLI v2 and Docker Engine 28+ with Compose plugin 2.24.4+ or compatible later version. Use a maintained host image with these preinstalled if egress is constrained. Size is a starting estimate. Run one API worker, one nginx web service and one Streamlit process. Avoid concurrent indexing. No GPU, managed database or load balancer required.
- Select an existing VPC with DNS resolution, a **private subnet**, no public IP, no publicly routed IPv6 and an approved outbound route. Use a security group with **no inbound rules**, including 22, 80, 443, 8080 and 8501. Permit required DNS and outbound HTTPS through controlled egress for [regional SSM and messaging](https://docs.aws.amazon.com/systems-manager/latest/userguide/setup-create-vpc.html), the approved artifact source, Groq and model downloads (Hugging Face, BM25, FlashRank and their storage/CDN redirects). Pre-stage verified model caches if these endpoints are unavailable. Apply OS patches through approved repositories. Do not open inbound ports to fix connectivity.
- Attach an EC2 instance profile with AmazonSSMManagedInstanceCore or equivalent least privilege. For the transfer example allow s3:GetObject on the two exact private release objects and kms:Decrypt only if needed. Require [IMDSv2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html), hop limit 1 and [encrypted EBS](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/EBSEncryption.html). Keep root-volume deletion and snapshot retention intentional. No static AWS keys in containers.
- On the workstation use AWS CLI v2, the [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html), MFA and a short-lived operator role scoped to the instance, shell and forwarding documents, session lifecycle, and approved object transfer. Only trusted admins should receive an SSM shell or the general port-forwarding document. For others restrict forwarding to the UI through a reviewed IAM/document design.
- Use an approved Groq secret with access to both configured models and a separate random 32+ character reviewer secret from a password manager. Never paste keys into commands, source files or cloud-init. Docker administrators can inspect the API environment.

## Deployment steps after approval

1. **Prepare the artifacts on a trusted review workstation.** Use a clean checkout of the approved commit. Load the three verified image tags from the release record. An approved operator may use an existing encrypted, access-restricted bucket and a new version-specific prefix. The example uses PowerShell. Record both SHA-256 values independently of the bucket. Do not upload the working directory, credentials, state or evaluation logs.

```powershell
$revision = git rev-parse HEAD
$prefix = "s3://APPROVED-PRIVATE-BUCKET/trustrag/$revision"
git archive --format=tar --output=scratch/release.tar HEAD compose.yaml scripts/prepare_private_demo.py
docker image save -o scratch/images.tar trustrag-api:v1-review trustrag-ui:v1-review trustrag-web:v1.1-review
Get-FileHash -Algorithm SHA256 scratch/release.tar,scratch/images.tar
docker image inspect --format '{{.Id}} {{json .RootFS.Layers}}' trustrag-api:v1-review trustrag-ui:v1-review trustrag-web:v1.1-review
aws s3 cp scratch/release.tar "$prefix/release.tar" --region us-east-1
aws s3 cp scratch/images.tar "$prefix/images.tar" --region us-east-1
```

2. **Launch only after sign-off.** In the EC2 console select the region, approved AMI, t3.large on demand with Standard CPU credits, approved private subnet, disabled public IP, no inbound SG, role, metadata restrictions and encrypted 60 GiB gp3 volume. Tag the owner and expiration. Use SSM without SSH. Wait for EC2 status checks and Systems Manager managed-node status Online. If missing, verify the role, agent, routing and DNS. See [SSM on Ubuntu](https://docs.aws.amazon.com/systems-manager/latest/userguide/agent-install-ubuntu-64-snap.html).

3. **Open a management session** from PowerShell. Keep this separate from the later forwarding session.

```powershell
$instance = "i-REPLACE_WITH_APPROVED_ID"
aws sts get-caller-identity
aws ssm start-session --region us-east-1 --target $instance
```

4. **Prepare the host.** In the SSM shell use Bash and verify identity and available space. If missing, use the [official Ubuntu Docker repository procedure](https://docs.docker.com/engine/install/ubuntu/) to install docker-ce, docker-ce-cli, containerd.io, docker-buildx-plugin and docker-compose-plugin. Install acl, curl, python3 and the approved AWS CLI v2 if needed. Avoid granting general Docker group membership. Confirm Docker storage is on encrypted persistent EBS. Start with a new project directory. Substitute the exact prefix and the two independent checksums below. Stop on any failure.

```bash
bash
set -euo pipefail
umask 077
uname -m
sudo systemctl enable --now docker
sudo docker version
sudo docker compose version
sudo docker info --format '{{.DockerRootDir}}'
df -h /
free -h
sudo install -d -m 0700 -o "$(id -u)" -g "$(id -g)" /opt/trustrag
cd /opt/trustrag
prefix='s3://APPROVED-PRIVATE-BUCKET/trustrag/APPROVED_COMMIT'
aws s3 cp "$prefix/release.tar" release.tar --region us-east-1
aws s3 cp "$prefix/images.tar" images.tar --region us-east-1
printf '%s  %s\n' 'RELEASE_SHA256' release.tar 'IMAGES_SHA256' images.tar | sha256sum -c -
tar -xf release.tar
sudo docker image load -i images.tar
sudo docker image inspect --format '{{.Id}} {{json .RootFS.Layers}}' trustrag-api:v1-review trustrag-ui:v1-review trustrag-web:v1.1-review
```

5. **Verify the loaded artifacts against the release record before proceeding.** Investigate any mismatch. Compose uses fixed local review tags. Do not pull or rebuild at startup. The helper refuses to overwrite an existing private directory. Owner-only permissions are appropriate for api.env. Provide the non-root container user read access to the policy and fictional input, including directory traversal inside the docs mount.

```bash
python3 scripts/prepare_private_demo.py
chmod 600 deploy/private/api.env
setfacl -m u:10001:r-- deploy/private/policy.json deploy/private/docs/guide.txt
setfacl -m u:10001:r-x deploy/private/docs
sudo docker compose config --quiet
sudo docker compose config --services
sudo docker compose run --rm --no-deps --pull never -v "$PWD/deploy/private/docs:/docs:ro" api python -m app.ingestion.processor /docs demo
sudo docker compose up -d --no-build --pull never --wait --wait-timeout 600
sudo docker compose ps
sudo docker volume inspect trustrag_state --format '{{.Mountpoint}}'
```

6. **Verify from the host.** All three ports belong to the API service and bind only to host loopback. Streamlit and nginx share the API network namespace. nginx serves React on container port 8081, mapped to host port 3000. Keep the optional upload grant disabled. Confirm 200 for liveness, readiness and UI health, and 401 for anonymous config. Check that an unrelated client cannot access any of these ports. Do not print full resolved Compose configuration.

```bash
sudo docker compose port api 8080
sudo docker compose port api 8501
sudo docker compose port api 8081
curl -fsS http://127.0.0.1:3000/chat -o /dev/null
curl -fsS http://127.0.0.1:3000/api/ready
test "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:3000/api/config)" = 401
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/ready
curl -fsS http://127.0.0.1:8501/_stcore/health
test "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/config)" = 401
```

7. **Forward only the UI.** From a second workstation PowerShell terminal with the same credentials run the following. Keep the terminal open. The shorthand parameters avoid platform-dependent JSON quoting.

```powershell
$instance = "i-REPLACE_WITH_APPROVED_ID"
aws ssm start-session --region us-east-1 --target $instance --document-name AWS-StartPortForwardingSession --parameters "portNumber=3000,localPortNumber=3000"
```

Open http://127.0.0.1:3000 on the workstation. For Streamlit instead use 8501 at both ends of the tunnel and in the URL. Enter only the reviewer key. Ask about Alder manifest retention and check 37 hours and its citation in guide.txt. Confirm a completed response and a rejected invalid key. Verify denial against an ungranted fictional document before expanding scope. Record CPU, memory and provider failures. Failure of authentication, scope or readiness means close the tunnel, stop services and investigate.

8. **Finish the trial.** Close the forwarding session, drain and stop both UIs and the API, and take the approved cold backup. End SSM, then stop the instance in EC2. Verify the stopped state and check remaining EBS, NAT, address and snapshot charges. Remove temporary object access. Revoke reviewer and provider secrets when no longer needed. Termination and removal of retained data require separate approval.

## Operations

- Inspect `docker compose ps`, `docker stats --no-stream`, volume usage, health transitions, restart count, dropped streams, terminal outcomes, guard outages, HTTP 429/503, provider budgets and latency. Health failure alone does not cause a Compose restart. Alert separately on a failed fictional canary. Logs rotate locally. Export only approved sanitized counts and request IDs, never prompts, key headers, raw traces or database URLs.
- Keep anonymous mode, eval traces, remote telemetry and graph preview off. A tunnel protects access to loopback. Any future shared HTTPS deployment needs authenticated ingress, trusted proxy configuration, body limits, per-principal quotas and CSRF/session review. Retain host and WebSocket upgrade headers for Streamlit, disable buffering and caching for SSE, set read timeouts beyond the client budget, handle disconnects and test terminal events. Uvicorn ignores forwarded headers. Never trust arbitrary client forwarding headers. A remote Streamlit backend requires HTTPS and certificate validation.
- For a later shared store, use a private TLS endpoint and restricted DB role with `CHAT_DATABASE_URL` for chat and feedback. Use `DATABASE_URL` separately for graph checkpoints. Verify certificates and hostname, plan schema permissions and migrations, bound connections and test reconnects. For remote Qdrant replace the Compose endpoint override with an authenticated HTTPS endpoint. Confirm collection name, dimensions, sparse index and grants. Never expose database ports. Replication requires separate review of rate limiting, ingestion coordination and availability.

## Backup, restore and rollback

1. Record image IDs, config and policy versions, embedding model revision, collection, source hashes, manifest and a known scoped answer. Drain streams. Stop both UIs then the API with `docker compose stop web ui api`. Confirm all writers including ingestion are stopped. Never use `down -v` for upgrades.
2. Find the actual mount using `docker volume inspect trustrag_state`. Take a consistent encrypted cold snapshot of the backing volume including SQLite journals, the complete index, manifest and processed files. Back up original inputs, policy and secret recovery instructions separately under restricted access. For external stores coordinate native Qdrant snapshots and PostgreSQL custom-format dumps of each database at the same quiet point. Check backup integrity and retention before restarting.
3. Restore to a **new isolated** volume and test host. Restore ownership and keys securely. Use the recorded models and images. Restore Postgres into fresh databases with `pg_restore --exit-on-error`. Check database consistency, counts, scoped history, unauthorized access, citations, readiness and a replay of one unchanged file. Record elapsed recovery time and maximum data loss. A local database drill cannot establish AWS recovery objectives.
4. For upgrades, retain the last approved image set and snapshot. If readiness, isolation or canary fails, stop traffic, preserve sanitized diagnostics and switch back to the verified set with the matching schema, state and policy. Never revert a revoked key or grant. Revalidate first, then reopen only the tunnel. If previous images have unresolved security blockers, remain offline.
