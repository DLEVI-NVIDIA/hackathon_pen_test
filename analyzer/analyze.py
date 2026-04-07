#!/usr/bin/env python3
"""
AI-Driven Penetration Test Analyzer

Reads a target codebase, sends it to Claude via NVIDIA inference API,
and generates a structured penetration test plan.

Usage:
    python -m analyzer.analyze --target /path/to/repo [--output reports/pentest-plan.md]

Environment:
    INFERENCE_API_KEY - API key for NVIDIA inference API
"""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx

from .prompts import SYSTEM_PROMPT, ANALYSIS_PROMPT

INFERENCE_URL = "https://inference-api.nvidia.com/v1/chat/completions"
MODEL = "aws/anthropic/bedrock-claude-opus-4-6"

# File extensions to analyze
ANALYZABLE_EXTENSIONS = {
    ".py", ".js", ".mjs", ".ts", ".jsx", ".tsx",
    ".go", ".rs", ".java", ".rb", ".php",
    ".yaml", ".yml", ".json", ".toml", ".ini", ".cfg", ".env",
    ".sh", ".bash",
    ".sql",
    ".dockerfile", ".dockerignore",
    ".html", ".htm", ".xml",
}

# Files to always include regardless of extension
ALWAYS_INCLUDE = {
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
    "Makefile", "requirements.txt", "package.json", "package-lock.json",
    "Cargo.toml", "go.mod", "Gemfile", "pyproject.toml",
    ".env.example", ".gitignore",
}

MAX_FILE_SIZE = 100_000  # 100KB per file
MAX_TOTAL_SIZE = 500_000  # 500KB total source content


def collect_source_files(target_path: Path) -> list[dict]:
    """Walk target directory and collect analyzable source files."""
    files = []
    total_size = 0

    for path in sorted(target_path.rglob("*")):
        if not path.is_file():
            continue

        # Skip git, node_modules, venvs, __pycache__
        parts = path.parts
        if any(p in {".git", "node_modules", "__pycache__", ".venv", "venv", ".tox"} for p in parts):
            continue

        rel_path = path.relative_to(target_path)
        should_include = (
            path.suffix.lower() in ANALYZABLE_EXTENSIONS
            or path.name in ALWAYS_INCLUDE
        )

        if not should_include:
            continue

        if path.stat().st_size > MAX_FILE_SIZE:
            files.append({"path": str(rel_path), "content": f"[FILE TOO LARGE: {path.stat().st_size} bytes]"})
            continue

        if total_size >= MAX_TOTAL_SIZE:
            files.append({"path": str(rel_path), "content": "[SKIPPED: total size limit reached]"})
            continue

        try:
            content = path.read_text(errors="replace")
            files.append({"path": str(rel_path), "content": content})
            total_size += len(content)
        except Exception as e:
            files.append({"path": str(rel_path), "content": f"[READ ERROR: {e}]"})

    return files


def format_source_files(files: list[dict]) -> str:
    """Format collected files for the prompt."""
    parts = []
    for f in files:
        parts.append(f"### `{f['path']}`\n```\n{f['content']}\n```\n")
    return "\n".join(parts)


def call_inference_api(system_prompt: str, user_prompt: str, api_key: str) -> str:
    """Call NVIDIA inference API (OpenAI-compatible)."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": MODEL,
        "max_tokens": 8192,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    print(f"  Calling {MODEL} via inference API...", file=sys.stderr)

    with httpx.Client(timeout=120.0) as client:
        resp = client.post(INFERENCE_URL, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    return data["choices"][0]["message"]["content"]


def analyze_target(target_path: str, output_path: str = None, app_description: str = None):
    """Main analysis pipeline."""
    api_key = os.environ.get("INFERENCE_API_KEY")
    if not api_key:
        print("ERROR: INFERENCE_API_KEY environment variable not set", file=sys.stderr)
        sys.exit(1)

    target = Path(target_path).resolve()
    if not target.is_dir():
        print(f"ERROR: {target} is not a directory", file=sys.stderr)
        sys.exit(1)

    print(f"Analyzing: {target}", file=sys.stderr)

    # Collect source files
    files = collect_source_files(target)
    print(f"  Collected {len(files)} files", file=sys.stderr)

    if not files:
        print("ERROR: No analyzable files found", file=sys.stderr)
        sys.exit(1)

    # Auto-detect app description from README if not provided
    if not app_description:
        readme_path = target / "README.md"
        if readme_path.exists():
            readme_content = readme_path.read_text(errors="replace")[:2000]
            app_description = f"Application from README:\n{readme_content}"
        else:
            app_description = f"Application at {target.name}"

    # Format for prompt
    source_text = format_source_files(files)
    user_prompt = ANALYSIS_PROMPT.format(
        app_description=app_description,
        source_files=source_text,
    )

    # Call Claude
    plan = call_inference_api(SYSTEM_PROMPT, user_prompt, api_key)

    # Write output
    if output_path:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(plan)
        print(f"  Plan written to: {out}", file=sys.stderr)
    else:
        print(plan)

    return plan


def main():
    parser = argparse.ArgumentParser(description="AI Penetration Test Analyzer")
    parser.add_argument("--target", required=True, help="Path to target codebase")
    parser.add_argument("--output", default=None, help="Output path for pentest plan (default: stdout)")
    parser.add_argument("--description", default=None, help="Application description")
    args = parser.parse_args()

    analyze_target(args.target, args.output, args.description)


if __name__ == "__main__":
    main()
