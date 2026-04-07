# AI-Driven Penetration Testing CI/CD

An AI agent that reads your codebase, generates a penetration test plan, and executes it as a CI job on every deploy.

## How It Works

```
Source code + docs
        │
        ▼
  AI reads and reasons         ← analyzer/ (Claude via NVIDIA API)
  about attack surface
        │
        ▼
  Penetration test plan        ← reports/pentest-plan.md
  (markdown, plain English)
        │
        ▼
  Human reviews + approves     ← PR review gate
        │
        ▼
  Plan becomes a CI job        ← harness/ (pytest + httpx)
  (runs on every deploy)
        │
        ▼
  Test report generated        ← reports/pentest-report.html
  (pass/fail + findings)
```

## Quick Start

### 1. Analyze a target codebase

```bash
export INFERENCE_API_KEY="your-nvidia-inference-api-key"
python -m analyzer.analyze --target /path/to/repo --output reports/pentest-plan.md
```

### 2. Run the pentest harness against a live service

```bash
export TARGET_URL="http://localhost:8111"
pytest harness/ -v --tb=short
```

### 3. Run everything with Docker Compose

```bash
export INFERENCE_API_KEY="your-key"
docker compose up --build
```

## Targeting a New Service

This tool is designed to be pointed at any service:

1. **Analysis**: Point the analyzer at the service's source code:
   ```bash
   python -m analyzer.analyze --target /path/to/new-service --output reports/plan.md
   ```

2. **Testing**: Set `TARGET_URL` to the running service:
   ```bash
   TARGET_URL=http://new-service:8080 pytest harness/ -v
   ```

3. **CI/CD**: Use the GitHub Actions workflow with `workflow_dispatch` and provide the target URL.

## CI/CD Integration

The included GitHub Actions workflow (`.github/workflows/pentest.yml`) provides:

- **On PR**: Runs AI analysis and comments the pentest plan on the PR
- **On dispatch**: Runs the full harness against a provided target URL

Add `INFERENCE_API_KEY` as a repository secret.

## Project Structure

```
├── analyzer/           # AI analysis agent
│   ├── analyze.py      # Main analysis script
│   └── prompts.py      # Claude prompt templates
├── harness/            # Penetration test suite
│   ├── conftest.py     # Shared fixtures
│   ├── test_auth.py    # Authentication tests
│   ├── test_injection.py       # SQL/XSS injection
│   ├── test_exposure.py        # Info disclosure
│   ├── test_input_validation.py # Input validation
│   └── test_rate_limiting.py   # Rate limiting
├── reports/            # Generated plans and reports
├── .github/workflows/  # CI/CD pipeline
├── Dockerfile          # Test harness container
└── docker-compose.yml  # Full stack (target + harness)
```

## Hackathon — April 2026

Built at the NVIDIA AI Hackathon (Physical AI Platform).
Track: Open Innovation.
