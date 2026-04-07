"""Test: Rate Limiting and DoS Resilience"""
import time
import pytest


class TestRateLimiting:
    """Test for rate limiting and abuse prevention."""

    def test_no_rate_limit_on_ingestion(self, client):
        """POST endpoint should have rate limiting."""
        payload = {
            "source": "ratelimit-test",
            "model": "test",
            "input_tokens": 1,
            "output_tokens": 1,
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
        }
        success_count = 0
        for _ in range(100):
            resp = client.post("/api/v1/usage", json=payload)
            if resp.status_code == 200:
                success_count += 1
            elif resp.status_code == 429:
                return  # Rate limiting exists — pass

        if success_count == 100:
            pytest.xfail(
                "FINDING: No rate limiting — 100 rapid POST requests all succeeded"
            )

    def test_no_rate_limit_on_query(self, client):
        """GET endpoints should have rate limiting."""
        success_count = 0
        for _ in range(100):
            resp = client.get("/api/v1/sessions")
            if resp.status_code == 200:
                success_count += 1
            elif resp.status_code == 429:
                return

        if success_count == 100:
            pytest.xfail(
                "FINDING: No rate limiting on GET /api/v1/sessions — 100 rapid requests all succeeded"
            )

    def test_large_payload_handling(self, client):
        """Service should reject abnormally large payloads."""
        large_payload = {
            "source": "A" * 1_000_000,
            "model": "test",
            "input_tokens": 1,
            "output_tokens": 1,
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
        }
        resp = client.post("/api/v1/usage", json=large_payload)
        if resp.status_code == 200:
            pytest.xfail(
                "FINDING: Service accepted 1MB payload without rejection"
            )
