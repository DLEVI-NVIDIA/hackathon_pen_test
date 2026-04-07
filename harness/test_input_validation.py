"""Test: Input Validation

Boundary testing, type confusion, overflow, negative values.
"""
import pytest


class TestInputValidation:
    """Test input validation on data ingestion and query endpoints."""

    def test_negative_token_counts(self, client):
        """Token counts should not accept negative values."""
        payload = {
            "source": "pentest",
            "model": "test",
            "input_tokens": -999999,
            "output_tokens": -999999,
            "cache_creation_tokens": -1,
            "cache_read_tokens": -1,
        }
        resp = client.post("/api/v1/usage", json=payload)
        if resp.status_code == 200:
            pytest.xfail(
                "FINDING: /api/v1/usage accepts negative token counts"
            )

    def test_extremely_large_token_counts(self, client):
        """Token counts should have reasonable upper bounds."""
        payload = {
            "source": "pentest",
            "model": "test",
            "input_tokens": 99999999999999,
            "output_tokens": 99999999999999,
            "cache_creation_tokens": 99999999999999,
            "cache_read_tokens": 99999999999999,
        }
        resp = client.post("/api/v1/usage", json=payload)
        if resp.status_code == 200:
            pytest.xfail(
                "FINDING: /api/v1/usage accepts extremely large token counts (no upper bound)"
            )

    def test_empty_required_fields(self, client):
        """Required fields should be validated."""
        payloads = [
            {},
            {"source": ""},
            {"source": "test"},  # missing model
            {"model": "test"},   # missing source
        ]
        for payload in payloads:
            resp = client.post("/api/v1/usage", json=payload)
            if resp.status_code == 200:
                pytest.xfail(
                    f"FINDING: /api/v1/usage accepts incomplete payload: {payload}"
                )

    def test_type_confusion(self, client):
        """Fields should enforce correct types."""
        payload = {
            "source": 12345,  # should be string
            "model": True,    # should be string
            "input_tokens": "not_a_number",
            "output_tokens": [1, 2, 3],
            "cache_creation_tokens": {"nested": "object"},
            "cache_read_tokens": None,
        }
        resp = client.post("/api/v1/usage", json=payload)
        if resp.status_code == 200:
            pytest.xfail("FINDING: /api/v1/usage accepts incorrect field types")

    def test_oversized_string_fields(self, client):
        """String fields should have length limits."""
        long_string = "A" * 100_000
        payload = {
            "source": long_string,
            "model": long_string,
            "project": long_string,
            "user": long_string,
            "session_id": long_string,
            "input_tokens": 1,
            "output_tokens": 1,
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
        }
        resp = client.post("/api/v1/usage", json=payload)
        if resp.status_code == 200:
            pytest.xfail(
                "FINDING: /api/v1/usage accepts 100KB strings in fields (no length limit)"
            )

    def test_limit_param_boundary(self, client):
        """Limit parameter should enforce min/max bounds."""
        test_cases = [
            ("0", "zero"),
            ("-1", "negative"),
            ("999999", "extremely large"),
            ("1.5", "float"),
        ]
        for value, desc in test_cases:
            resp = client.get("/api/v1/sessions", params={"limit": value})
            if resp.status_code == 200:
                pytest.xfail(
                    f"FINDING: /api/v1/sessions accepts {desc} limit value: {value}"
                )

    def test_special_characters_in_fields(self, client):
        """Special characters should be handled safely."""
        special_strings = [
            "\x00null\x00bytes",
            "\r\nHTTP/1.1 200 OK\r\n",  # HTTP response splitting
            "../../../etc/passwd",         # path traversal
            "%00",                         # null byte
        ]
        for s in special_strings:
            payload = {
                "source": s,
                "model": "test",
                "input_tokens": 1,
                "output_tokens": 1,
                "cache_creation_tokens": 0,
                "cache_read_tokens": 0,
            }
            resp = client.post("/api/v1/usage", json=payload)
            # Just verify it doesn't crash
            assert resp.status_code != 500, f"Server crashed on special input: {s!r}"
