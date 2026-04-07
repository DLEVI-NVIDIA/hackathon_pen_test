# Pentest CI/CD — Implementation Plan & Candidate Analysis

## 1. Architecture Overview

The system has 3 phases that map cleanly to a CI/CD pipeline:

```
┌─────────────────────────────────────────────────────────────────┐
│  PHASE 1: ANALYSIS AGENT (Static — runs on every PR/push)      │
│                                                                  │
│  Inputs:                                                         │
│  ├── Source code (git clone)                                     │
│  ├── Docs (README, API specs, architecture docs)                │
│  ├── K8s manifests / Docker configs / Helm charts               │
│  └── Dependency lockfiles (package-lock.json, requirements.txt) │
│                                                                  │
│  LLM Agent (Claude) reasons about:                              │
│  ├── API routes + auth flows                                     │
│  ├── Input validation / injection points                         │
│  ├── Exposed services + network policies                         │
│  ├── Hardcoded secrets / env var handling                        │
│  ├── Known CVEs in dependencies                                  │
│  └── Auth/authz boundaries                                       │
│                                                                  │
│  Output: pentest-plan.md (committed to repo as artifact)        │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼ PR review gate (human approves plan)
┌─────────────────────────────────────────────────────────────────┐
│  PHASE 2: TEST GENERATION (compile plan → executable tests)     │
│                                                                  │
│  For each test case in plan:                                     │
│  ├── Generate test script (Python / shell)                       │
│  ├── Wire into test harness (pytest + requests/httpx)           │
│  ├── Configure target URL from CI env vars                       │
│  └── Set expected outcomes (pass/fail criteria)                  │
│                                                                  │
│  Tooling layer (what actually executes the attacks):             │
│  ├── nuclei — template-based vuln scanning (OWASP, CVEs)       │
│  ├── OWASP ZAP — DAST proxy + active scanner                   │
│  ├── sqlmap — SQL injection testing                              │
│  ├── httpx — HTTP probing + tech detection                      │
│  ├── Custom Python scripts — business logic tests               │
│  └── trivy — container image + dependency CVE scanning          │
│                                                                  │
│  Output: test suite in tests/pentest/ directory                  │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼ on deploy to staging/K8s
┌─────────────────────────────────────────────────────────────────┐
│  PHASE 3: CI EXECUTION (Docker container, runs post-deploy)     │
│                                                                  │
│  Container runs OUTSIDE the cluster (external attacker model):  │
│  ├── Hits deployed service via ingress/LB URL                   │
│  ├── Executes all approved test cases                            │
│  ├── Captures evidence (HTTP responses, timing, errors)         │
│  └── Generates pentest-report.md                                │
│                                                                  │
│  Report includes:                                                │
│  ├── Overall pass/fail                                           │
│  ├── Per-test results with evidence                              │
│  ├── Regressions (previously passing, now failing)              │
│  └── New findings outside approved plan                          │
│                                                                  │
│  v1.1: Auto-file bugs + propose fix PRs                         │
└─────────────────────────────────────────────────────────────────┘
```

## 2. Implementation Stack

### Core Components

| Component | Tool | Why |
|-----------|------|-----|
| Analysis Agent | Claude API + custom prompt chain | Reads code, reasons about attack surface, generates plan |
| Plan format | Markdown (version-controlled) | Human-readable, diffable, lives in repo |
| Test harness | Python (pytest + httpx) | Easy to generate, familiar, extensible |
| Vuln scanning | nuclei + custom templates | 9000+ built-in templates, OWASP coverage, YAML-based |
| DAST | OWASP ZAP (headless) | Industry standard, CI-friendly, API scanning |
| Dependency audit | trivy + grype | Container + lockfile CVE scanning |
| SQL injection | sqlmap (targeted) | Best-in-class for SQLi detection |
| Container | Docker (pentest-harness) | Portable, runs anywhere CI runs |
| CI integration | GitHub Actions / GitLab CI | .yml job definition, post-deploy trigger |

### Key OSS References

| Project | What to borrow |
|---------|---------------|
| Shannon (KeygraphHQ) | White-box analysis pattern: code → attack vectors → live exploits → report |
| PentestAgent (nbshenxm) | Multi-agent architecture: recon → planning → execution |
| CAI (aliasrobotics) | Modular agent framework, self-hosted LLM support |
| nuclei (ProjectDiscovery) | Template-based scanning, massive community templates |

## 3. Candidate Target Services (NVIDIA-dev)

### 🏆 Recommendation: `local-token-tracker`

**Why this is the ideal first target:**

- *FastAPI Python service* with clear HTTP API endpoints
- *Docker + docker-compose deployment* — easy to spin up
- *Real attack surface:*
  - `POST /api/v1/usage` — data ingestion endpoint, no visible auth
  - `GET /api/v1/usage/summary` — query endpoint with `since` param (potential injection)
  - `GET /api/v1/sessions` — query with `since`, `limit`, `user` params
  - `GET /sessions` — HTML rendering endpoint (potential XSS via user/project fields)
  - `GET /metrics` — Prometheus metrics (info disclosure)
  - `GET /health` — health check
  - SQLite backend — potential SQL injection
  - No authentication on any endpoint
  - HTML template rendering with f-strings (XSS risk)
  - User-supplied data rendered directly into HTML
- *Small codebase* — perfect for demo (5-6 Python files)
- *Fully open within NVIDIA-dev* — no access issues
- *Docker-deployed* — matches the K8s/container target model

**Expected findings (high confidence):**
1. No authentication — any endpoint is publicly accessible
2. Potential SQL injection via `since`, `user`, `limit` parameters in `query_summary`/`query_sessions`
3. XSS via user/project/model fields rendered in `/sessions` HTML (f-string template, no escaping)
4. No rate limiting on ingestion endpoint
5. No input validation on token counts (negative numbers? overflow?)
6. Prometheus metrics exposed without auth (info disclosure)
7. Default credentials in Grafana (`admin/admin`)
8. No HTTPS enforcement
9. No CORS restrictions meaningful for the API

### 🥈 Runner-up: `Rocky-Command-Center`

**Why it's interesting but harder:**
- Larger Node.js codebase (Express + raw HTTP)
- Real auth system (Bearer tokens) — but with hardcoded default token `wq-dash-token-2026` in source
- SquirrelBus agent-to-agent messaging — interesting lateral movement surface
- File read/write operations (queue.json, agents.json) — path traversal potential
- `execFile`/`spawn` usage in dashboard — command injection surface
- CORS set to `*` — permissive cross-origin
- Fan-out to peer agents — SSRF potential
- Systemd deployment (not containerized) — harder to reproduce

**More complex but more realistic attack surface.** Better for v1.1.

### ❌ Skip: `kit-inspector`
- Omniverse Kit extension, not a standalone web service
- Requires Kit runtime — not easily deployable in CI

## 4. Implementation Roadmap (Hackathon Timeline)

### Day 1 (Today — remaining hours)
- [ ] Create the analysis agent prompt chain
- [ ] Run it against `local-token-tracker` to produce `pentest-plan.md`
- [ ] Validate the plan makes sense

### Day 2 (Wednesday)
- [ ] Build the test harness Docker container
- [ ] Implement test generation from plan → pytest scripts
- [ ] Write nuclei custom templates for the specific findings
- [ ] Create GitHub Actions workflow (`.github/workflows/pentest.yml`)
- [ ] Run first end-to-end: code → plan → tests → report

### Day 3 (Thursday, demo by 3PM)
- [ ] Polish the report format
- [ ] Add the human approval gate (PR-based)
- [ ] Demo: push code change → agent generates updated plan → approved → CI runs pentest → report
- [ ] Stretch: auto-file bug + propose fix PR for one finding

## 5. How to Attach to Any Service

The tool should be pluggable. Here's the integration pattern:

```yaml
# .github/workflows/pentest.yml
name: AI Penetration Test
on:
  deployment_status:
    types: [success]    # runs after deploy succeeds

jobs:
  pentest:
    if: github.event.deployment_status.state == 'success'
    runs-on: ubuntu-latest
    container:
      image: ghcr.io/nvidia-dev/pentest-harness:latest

    steps:
      - uses: actions/checkout@v4

      - name: Generate pentest plan
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          TARGET_URL: ${{ github.event.deployment.payload.url }}
        run: |
          python analyze.py \
            --source . \
            --target $TARGET_URL \
            --output pentest-plan.md

      - name: Check for approved plan
        run: |
          if [ -f pentest-plan.approved.md ]; then
            echo "PLAN=pentest-plan.approved.md" >> $GITHUB_ENV
          else
            echo "No approved plan found. Generating new plan for review."
            # Create PR with new plan
            exit 0
          fi

      - name: Execute pentest
        run: |
          python execute.py \
            --plan $PLAN \
            --target $TARGET_URL \
            --output pentest-report.md

      - name: Upload report
        uses: actions/upload-artifact@v4
        with:
          name: pentest-report
          path: pentest-report.md
```

**Detection heuristic for "is this service pentestable?":**
```
Service is a candidate if:
  ├── Has Dockerfile or docker-compose.yml
  ├── OR has Helm chart (Chart.yaml)
  ├── OR has K8s manifests (deployment.yaml, service.yaml)
  ├── AND exposes HTTP endpoints (FastAPI, Express, Flask, etc.)
  └── AND has network-reachable deployment
```

## 6. MEGA as a Target (Stretch Goal)

Repo: `NVIDIA-dev/bsanganee-hackathon2026` (branch `mirror/main`)

MEGA is NVIDIA's robotics simulation platform deployed via Helm to GKE clusters.
This is a much larger and more realistic pentest target than `local-token-tracker`.

### How MEGA deploys
- Umbrella Helm chart (`mega-simulation`) pulled from NGC Helm registry
- Deploys ~14 pods to K8s: runner, worldsim, SRTX (rendering), storage, bridges, scheduler
- Multiple NGC image pull secrets + AWS S3 credentials + API keys
- Has agent skills for automated GKE cluster provisioning + deployment

### Attack surface (from code/config analysis)
1. **Secrets management** — AWS keys, NGC API keys, Neo4j passwords passed via env vars and K8s secrets. `envsubst` used for credential injection — if misconfigured, creds could leak into Helm values committed to repo
2. **Storage service** — S3-backed storage API with credentials mounted as JSON file. OMNI_STORAGE_HOST DNS alias via ExternalName service — potential SSRF vector
3. **mega-runner / mega-worldsim** — REST APIs for simulation control (`/runner/launch`). Need to check auth on these endpoints
4. **RabbitMQ + etcd** — messaging infra exposed as K8s services, may have default creds
5. **Network policies** — unclear if any exist; all services may be reachable within cluster
6. **NGC pull secrets** — `$oauthtoken` pattern, key rotation practices
7. **Dashboard/frontend** — omniverse-core-frontend exposed, auth model unclear
8. **Hardcoded default auth token** — `wq-dash-token-2026` in dashboard code (if connected)
9. **CORS/ingress** — external exposure model needs assessment

### Deployment for testing
The repo has full automation via agent skills:
1. `cluster-bootstrap` — provisions GKE cluster (VPC, IAM, GPU nodes)
2. `mega-payload-to-values` — converts simulation payload → Helm values
3. `vanilla-helm-deploy` — deploys the Helm chart
4. `vanilla-helm-invoke` — launches simulation and polls results

We could spin up a test deployment specifically for pentesting. The skills handle everything from cluster provisioning to running simulations.

### Why MEGA is compelling for pentest demo
- Real production-grade K8s deployment with secrets, RBAC, networking
- Multiple services with different auth models
- S3 integration (cloud credential handling)
- GPU workloads (unique attack surface)
- Perfect "stretch goal" to show the pentest tool works on complex real infra

## 7. Open Questions

1. *Where does Claude API access come from in CI?* — Need an API key as a CI secret
2. *Target environment* — Do we pentest staging only, or also production?
3. *Scope boundaries* — Should the agent test auth bypass, or only test what's explicitly in the plan?
4. *Report storage* — Committed to repo? Uploaded as artifact? Sent to Slack?
5. *The inference key you sent (`sk-JQHtl-...`)* — Is this for the analysis agent's Claude API access? Which provider endpoint?
6. *MEGA access* — Do we have GCP/NGC credentials to stand up a test MEGA deployment for pentesting? Or is there an existing staging deployment we can target?
