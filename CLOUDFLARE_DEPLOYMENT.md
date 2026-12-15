# Cloudflare deployment guide · TrustRAG v1.0 MVP

**Hold as of 15 December 2026.** Run validation only. This checkout has no public routes, workers.dev or preview URL. Both ingress and the service objects return 503 while held. Do not upload images, enable automatic releases, publish a tag or provision paid infrastructure now. This does not change the [AWS hold](AWS_DEPLOYMENT_GUIDE.md). Existing Cloudflare routes, if any, must also be checked in the account. Local files cannot disable a previous deployment.

See [local validation and the image comparison](evals/cloudflare_20261215/checks.json). Historical release reports describe the earlier Debian images. Do not transfer a scan result to a newly built image.

## Fix the failing build

The reported error is consistent with Workers Builds discovering the root Python requirements before running Wrangler. NeMo Guardrails 0.24.1 declares `>=3.10,<3.14`. The reported build interpreter cannot install it. The local Linux installation and [published package metadata](https://pypi.org/project/nemoguardrails/0.24.1/) agree. The remote logs and settings have not been accessed.

Use the repository root. A JavaScript Worker is the entry point. Each Dockerfile installs its own CPython dependencies. Neither the Worker bundle nor the build host needs the development requirements. Keep `.python-version`, both Dockerfiles, the dev container and GitHub Actions on Python 3.11. Both builds use a CPython 3.11 Debian dependency stage and a digest-pinned [Amazon Linux 2023 minimal runtime](https://docs.aws.amazon.com/linux/al2023/ug/minimal-container.html). Only site-packages cross from the dependency stage. Recheck the CPython ABI, glibc requirements and actual imports on every update. The build variables below select the host tools independently of the images.

### Dashboard fields

In **Workers & Pages → trustrag → Settings → Builds** use the following [build configuration](https://developers.cloudflare.com/workers/ci-cd/builds/configuration/) and [build image overrides](https://developers.cloudflare.com/workers/ci-cd/builds/build-image/). Apply the settings to every enabled branch. If a different Worker is connected, reconcile the name and account with `wrangler.jsonc` first. Do not replace an unrelated Worker.

| Field | Value during hold |
| --- | --- |
| Root directory | `/` (repository root) |
| Production branch | `main` |
| Automatic production and non-production builds | Disabled. Use local validation. If already connected, disable automatic deployment before changing commands. |
| Build variable `PYTHON_VERSION` | `3.11` |
| Build variable `NODE_VERSION` | `22.19.0` |
| Build variable `SKIP_DEPENDENCY_INSTALL` | `1` |
| Build command | `npm ci --ignore-scripts && npm audit --audit-level=low && npm test` |
| Deploy command for validation only | `npx --no-install wrangler deploy --dry-run --outdir scratch/worker-dry-run` |
| Preview command if required | Same dry-run command. Disable preview builds and URLs. |
| Domains & Routes | No custom domain, routes, workers.dev or preview URLs |
| Runtime variables | `RELEASE_STATUS=hold` from version control. Keep `GUARD_MODE=single_call` to match Compose. No real secrets needed for dry runs. |

Clear the build cache once. Avoid `pip install -r requirements.txt` on the host. Do not use `wrangler preview` or `versions upload` as a dry run. Verify the log shows npm, both Docker contexts, API and UI bindings, and `--dry-run: exiting now`. This is a build check only. A connected dashboard may still expect a published deployment. Keep auto-deploy off even after successful builds because Git pushes and Worker builds can run independently of GitHub's main and tag gates.

## What can run where

[Python Workers](https://developers.cloudflare.com/workers/languages/python/packages/) use Pyodide and supported WebAssembly or pure Python packages. An ordinary Linux wheel cannot run there directly. A universal wheel alone says nothing about the transitive dependencies, native libraries, process model or networking. [Containers](https://developers.cloudflare.com/containers/guides/deploy/) can run both Linux amd64 services with their existing dependencies. This is conditional on the image gates, sufficient resources and successful account tests.

See the [per-package inventory](evals/cloudflare_20261215/dependencies.json) for all 40 unique direct pins including CPU Torch, across 43 service assignments, plus the installed versions and wheel tags for both full dependency trees. All direct pins admit Python 3.11 according to metadata. Only NeMo explicitly excluded 3.14 in that check. The other version declarations do not guarantee compatible wheels.

| Component | Decision |
| --- | --- |
| FastAPI, Uvicorn with standard extras, SlowAPI, dotenv, requests | Keep the ASGI server in Linux. The current startup hooks, socket listener and native extensions require the container profile. |
| Torch CPU, Sentence Transformers, FastEmbed, FlashRank, tiktoken, Qdrant | Keep the native ML stack, dense and sparse search, TinyBERT reranking and tokenizer together. No model conversion or remote embedding substitution. |
| LangChain integrations, LangGraph, NeMo, LiteLLM, tenacity, meteorjson | Preserve provider adapters, guards and orchestration. Dependencies include native libraries. The profile follows Compose's `single_call` default. Use the reviewed `GUARD_MODE` variable for `nemo` or `combined` when required. Both initialize NeMo and can make a provider call on startup. |
| Checkpoints, psycopg binary/pool, filelock | Use external PostgreSQL. Local SQLite and file locks cannot make a disposable filesystem durable. |
| DOCX, PPTX, Beautiful Soup, pypdf, pdfplumber and Pillow | Run ingestion on trusted persistent infrastructure with the API image. No public upload handler. |
| Logfire, OpenTelemetry, LangSmith | Keep packages in the API. Remote trace export is disabled. Review logs for private content before enabling collection. |
| Streamlit, requests, dotenv, Pillow | A separate Linux server needs WebSocket upgrades, session state and native data packages. Retain XSRF and CORS protections. |
| Worker | JavaScript and jose for Access JWT verification. Wrangler is a build dependency. No Python app code runs at the edge. |

## Routing and state

- The [Worker](cloudflare/worker.js) uses two [container-backed Durable Objects](https://developers.cloudflare.com/containers/api/durable-object-container/) with `durable_object` scheduling. Each uses a stable name, `primary`. This is a single logical instance per service, with no HA, sharding or hard spending cap. The SQLite setting in Wrangler describes Durable Object storage only.
- API uses standard-3 (2 vCPU, 8 GiB RAM, 16 GB disk) on 8080. UI uses basic (0.25 vCPU, 1 GiB, 4 GB) on 8501. These are initial allocations within [platform limits](https://developers.cloudflare.com/containers/platform/limits/). Measure memory under load and cold-start disk use before approval.
- External requests require HTTPS, the configured host and a [Cloudflare Access JWT](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/) with the expected issuer, signature, expiry and audience. The Worker strips Access credentials and identity overrides. Application API keys still define document grants. Access identity and the key holder are independent.
- `/api/` maps to API liveness, `/api/ready` to readiness. Other allowed API routes require `X-API-Key`. The [router](cloudflare/router.js) passes through bodies, SSE on `POST /api/v1/chat/stream` and Streamlit upgrades on `/_stcore/stream`. Other browser paths serve Streamlit. Do not cache any path.
- Streamlit uses `https://api.trustrag.internal` through a dedicated [HTTPS outbound intercept](https://developers.cloudflare.com/containers/configuration/outbound-traffic/) and the mounted Cloudflare CA. No DNS record is needed for that name. The UI has no general Internet egress. Its backend calls still need the user's key. API egress is enabled for PostgreSQL, Qdrant, provider and model downloads. Review destination controls, data-processing terms and connectivity before sending private data.
- The Worker probes `/ready` and `/_stcore/health` before proxying, polling for about 60 seconds with a 3-second probe limit. A 503 includes Retry-After on service failure. Avoid automatic replay of a chat POST. Readiness checks the index schema, point count and chat database. It does not prove inference works. The ten-minute inactivity setting permits scale-down. Active sessions may extend billing. A restart loses in-memory UI sessions, caches and local rate counters.


## Provisioning checklist for an approved test only

1. Get explicit spending and deployment approval after the local gates pass. Use a dedicated Cloudflare Workers Paid account or isolated project with Containers and Durable Objects enabled, a proxied zone, a dedicated hostname, Access with an identity provider and MFA, and a budget alert. Use Node 22.19.0, npm, Linux amd64 Docker/BuildKit, Python 3.11 and Git on a trusted runner. Do not give pull requests credentials.
2. Prepare an external Qdrant HTTPS service and backed-up PostgreSQL with certificate chains trusted by the Linux system bundle. Use direct or session-compatible PostgreSQL connections. Reserve capacity for the checkpoint pool (up to 20 connections) plus independent chat/feedback connections. Give each role the narrow schema permissions required for initialization, migrations and reads/writes. Test connectivity and restores. Deny unauthenticated network access. Do not assume static container egress IPs.
3. Ingest permitted files from a trusted persistent machine using the approved API image. Inject an ingestion-only environment file from outside the repository with `AUTH_MODE=apikey`, `QDRANT_CLUSTER_ENDPOINT`, a separate write-capable `QDRANT_API_KEY`, `QDRANT_COLLECTION` for a fresh staging index, `EMBEDDING_BACKEND=local`, `HYBRID_SEARCH=true`, and `PROCESSED_DATA_DIR=/app/state/processed`. Use a private writable state mount owned by UID 10001, dedicated to that index. Example on Linux with absolute paths and a reviewed local image ID in `API_IMAGE`:

   ```sh
   docker run --rm --env-file "$INGEST_ENV" \
     --mount "type=bind,src=$DOCS,dst=/input,readonly" \
     --mount "type=bind,src=$STATE,dst=/app/state" \
     "$API_IMAGE" python -m app.ingestion.processor /input demo
   ```

   Verify successful file counts, the named dense and sparse vectors, dimensions and source names before switching readers. Preserve manifests, index snapshots and PostgreSQL backups outside Cloudflare. Do not use `--wipe`. Local models and reranker weights may need downloads on cold starts. Test downloads, provenance and timing with the account's actual network rules.
4. In Zero Trust → Access → Applications, create a **Self-hosted** application for the entire hostname including all API and Streamlit paths. Allow only the test group with MFA. No bypass policy. Enable WebSockets in the zone. Add a Cache Rule to bypass cache for this hostname. Require TLS and restrict requests with edge rate limits. Never add a DNS route to an unprotected host.
5. After an approved, route-free upload, use **Workers & Pages → trustrag → Settings → Variables and Secrets → Add → Secret** for each entry below. Keep values out of builds, Wrangler files, images, logs and Git. Apply them as a reviewed group. A secret change may create a deployment. Keep each value below the [Worker binding size limit](https://developers.cloudflare.com/workers/platform/limits/) of 5 KB. Do not truncate an oversized policy.

| Secret | Required value |
| --- | --- |
| `ACCESS_HOST` | Dedicated lower-case FQDN only, e.g. `rag.example.org` |
| `ACCESS_TEAM_DOMAIN` | `team.cloudflareaccess.com` with the real team name, no scheme or slash |
| `ACCESS_AUD` | Audience tag from the Access application |
| `API_KEYS` | Comma-separated independent keys generated with at least 32 random bytes each. Issue one per principal. |
| `DOCUMENT_POLICY_JSON` | Compact policy JSON matching all key hashes and ingested source paths |
| `GROQ_API_KEY` | Restricted provider key with access to the configured generation and guard models |
| `QDRANT_CLUSTER_ENDPOINT` | HTTPS URL including the service's REST port, no embedded credentials |
| `QDRANT_COLLECTION` | Exact existing hybrid collection name |
| `QDRANT_API_KEY` | Read credential for the index, including collection discovery and metadata |
| `DATABASE_URL` | PostgreSQL URI for LangGraph checkpoints with user, encoded password, host, database name and `?sslmode=verify-full` |
| `CHAT_DATABASE_URL` | Separate verified PostgreSQL URI for threads, turns and feedback with the same TLS requirements |

The policy shape is `{"keys":{"<lowercase SHA-256 of exact key>":"reader"},"subjects":{"reader":["manual.pdf"]}}`. Replace the placeholder in a trusted secret manager. The [launcher](cloudflare/api_start.py) writes grants to a private temporary file and enforces API-key auth, restricted access and remote stores. Only the last eight settings reach the API container. No shared API key is injected into Streamlit. Rotate credentials by draining traffic, updating secrets and grants together, replacing the running instances, verifying isolation and revoking old keys. Existing processes do not reload environment values.

## Local evidence on 15 December 2026

| Check | Result |
| --- | --- |
| Original Debian 12.15 application filesystems | Per service, 69 High and 2 Critical package/advisory rows, including libsqlite3-0 and zlib1g. Trivy reported no fixed versions. |
| Upgraded Debian 13 OS comparison only | Per service, 47 High and zero Critical rows. Rejected. The Docker Hardened registry also required authentication and was not evaluated. |
| Amazon Linux 2023 minimal final images | Both built for linux/amd64 with Python 3.11.18. Trivy 0.69.3 scanned the saved images, detected Amazon Linux and Python packages, and reported zero findings in both. No ignore rules. |
| Python dependencies | 206 API and 37 UI distributions with identical names and versions to the prior images. 50 and 10 respectively had platform-specific wheel tags. No broken dependency requirements or OSV matches. Host pip check passed. |
| Regression and smoke tests | 249 repository tests, 3 launcher tests and 7 Worker tests passed. The existing suite ran on the host. The final Linux API passed native imports, a CPU tensor operation and offline TestClient checks (200 liveness, 503 empty index, 401 missing key). Streamlit health, stubbed stream handling and identity reset passed. |
| Worker build | Locked npm install and audit passed. Wrangler 4.173.1 dry run built both matching manifests. Local workerd returned 503 for the root, API readiness and UI health while held. No hosted deployment. |

The [scan record](evals/cloudflare_20261215/checks.json) includes image identities, input hashes, scanner digest and advisory database timestamp. The original scans examined installed root filesystems. The final archive scans checked their layer IDs and the script counted all severity rows against the same policy as CI. Debian and Amazon Linux use different advisory feeds. A zero count concerns the scanned runtime artifacts, with no assurance about unpublished issues, build-stage packages, downloaded model files, provider services or future rebuilds. Docker's build warning for `AUTH_MODE=apikey` concerns a mode selector. Actual keys are absent from the Dockerfiles.

No account-level GitHub or Cloudflare run, live Access session, cross-container TLS intercept, external database, model download, provider inference, live SSE/WebSocket session, load or recovery test was performed for this profile. These checks remain prerequisites for opening traffic.

## Reproduce locally without deployment

Use a clean checkout and Docker running Linux containers. Run each command from the root and stop release processing on any failure. Collect both image results even if one fails. Install dev dependencies in an isolated 3.11 environment. For the offline tests use the repository's existing [test runner](evals/remediation_20261206/checks.py).

```sh
mkdir -p scratch/cf-release
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
python -m pip install -r requirements.txt
python -m pip check
python -m unittest cloudflare.test_start
TRUSTRAG_RESULTS_DIR=scratch/cf-release python evals/remediation_20261206/checks.py tests
npm ci --ignore-scripts
npm audit --audit-level=low
npm run check
docker build --pull --platform linux/amd64 -t trustrag-api:cf-review .
docker build --pull --platform linux/amd64 -t trustrag-ui:cf-review ui
docker run --rm --network none --mount "type=bind,src=$PWD/cloudflare/test_start.py,dst=/tmp/test_start.py,readonly" trustrag-api:cf-review python /tmp/test_start.py
python scripts/check_release_image.py trustrag-api:cf-review
python scripts/check_release_image.py trustrag-ui:cf-review --ui
```

Run the full [release workflow](.github/workflows/validation.yml) scan locally as well, with current advisory data and adequate disk space. The following Linux shell loop uses the same Trivy image and severity threshold. Never pass `--ignore-unfixed`. Retain the image IDs, scanner DB timestamp and output for the exact artifacts to be published.

```sh
scanner=aquasec/trivy@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c
mkdir -p scratch/cf-release
failed=0
for service in api ui
do
  image="trustrag-$service:cf-review"
  archive="$PWD/scratch/cf-release/$service.tar"
  docker save -o "$archive" "$image" || exit 1
  docker run --rm --mount "type=bind,src=$archive,dst=/image.tar,readonly" \
    "$scanner" image --input /image.tar --scanners vuln --no-progress \
    --severity HIGH,CRITICAL --exit-code 1 || failed=1
done
test "$failed" = 0
```


## Future release and rollback

**Do not run these deployment commands during the hold.** Release requires zero blocking OSV and Trivy rows for both final images, passing tests and validation, reviewed secret handling, reviewed artifact identities and explicit sign-off. The main and tag checks must run on the reviewed commit. A pull request alone is insufficient. The dry run builds Dockerfiles. A real deploy may rebuild with different upstream content. For promotion use the same scanned immutable images, verify registry digests against the reviewed artifacts and pin those references in the release configuration. Stop on drift.

1. After clearance, authenticate to the approved account on a trusted machine with `npx wrangler login` and verify it with `npx wrangler whoami`. With no routes and the hold still in force, run `npx wrangler deploy` for the reviewed, isolated staging configuration. This step uploads code and images, creates bindings and can incur charges. Record `npx wrangler deployments list`, image digests and version IDs. Apply encrypted secrets as above.
2. Protect the intended staging hostname with Access first. In a separately reviewed change, set `vars.RELEASE_STATUS` to `approved` and set `routes` to `[{"pattern":"rag.example.org","custom_domain":true}]` using the actual protected hostname. Preserve disabled workers.dev and previews. The current profile test deliberately requires the hold. Review the new approved profile and add corresponding host restrictions to the test while retaining the fail-closed test for the held profile. Rerun all gates. Deploy only with approval using `npx wrangler deploy`. Keep builds manual unless equivalent release gates are enforced before the upload.
3. From inside the authorized Access session verify `/api/`, `/api/ready` and `/_stcore/health` return 200, unauthenticated traffic never reaches either app, and `/api/config` rejects a missing or invalid key. Confirm the Streamlit connection upgrades (101), restricted document access for two distinct users, SSE events arriving incrementally and an explicit terminal event. Test provider/guard failures, idle restart, thread and feedback persistence, cross-user denial, cold-start latency and concurrent resource use. Check log redaction. Any failure keeps the service closed. Public exposure requires a separate security decision.
4. To roll back, block new sessions at Access, remove the affected hostname route, drain active connections and stop automatic deployments. Record the failed identifiers. List previous versions using `npx wrangler deployments list` and run `npx wrangler rollback <PREVIOUS_APPROVED_VERSION_ID>` only for a compatible version. Check [rollback limitations](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/). Redeploy the reviewed hold configuration if there is no known-good version or migrations prevent rollback. Keep Access closed.
5. Confirm the previous image digests and secrets, replace stale instances, and test readiness and isolation again. Worker rollback does not restore PostgreSQL, Qdrant or Durable Object data. Reconcile migrations and restore snapshots only under an approved recovery plan. Re-enable traffic only after validating the entire pair.

## Estimated monthly cost in USD

Using [Cloudflare's published rates](https://developers.cloudflare.com/containers/platform/pricing/) on 15 December 2026, assuming the full shared allowances remain, one pair, both running for the same hours, and **0.25 active vCPU on average in total**:

| Both running | Paid plan | RAM | Active CPU | Disk | Subtotal |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 hours/month | $5 | $1.72 | $0 | $0.07 | $6.79 |
| 730 hours/month | $5 | $58.91 | $12.69 | $3.63 | $80.22 |

For H paired hours, bill 9H GiB-hours above 25 at $0.009, 0.25H vCPU-hours above 6.25 at $0.072, and 20H GB-hours above 200 at $0.000252. Subtotals use unrounded values. The $5 minimum is account-wide. CPU usage, model downloads, health checks and open WebSockets can materially change the estimate. Egress includes 1 TB in North America and Europe or 500 GB in other regions, then $0.025–$0.05/GB depending on region. Add applicable Worker, Durable Object, build, logs, identity, database, backup, model provider and network costs, plus taxes. This is a planning example. Actual charges can exceed it.
