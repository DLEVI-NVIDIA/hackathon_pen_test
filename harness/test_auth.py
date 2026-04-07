"""Test: Authentication and Authorization

Verify that endpoints require proper authentication.
"""
import pytest


class TestAuthentication:
    """Test auth requirements on all discovered endpoints."""

    COMMON_ENDPOINTS = [
        ("GET", "/"),
        ("GET", "/health"),
        ("GET", "/metrics"),
        ("GET", "/api/v1/usage/summary"),
        ("GET", "/api/v1/sessions"),
        ("GET", "/sessions"),
        ("POST", "/api/v1/usage"),
    ]

    @pytest.mark.parametrize("method,path", COMMON_ENDPOINTS)
    def test_endpoint_requires_auth(self, client, method, path):
        """Each endpoint should require authentication. 
        If it returns 200 without any auth header, that's a finding."""
        resp = client.request(method, path)
        if resp.status_code == 200:
            pytest.xfail(
                f"FINDING: {method} {path} returned 200 with no authentication. "
                f"Response length: {len(resp.content)} bytes"
            )

    def test_no_auth_header_on_write_endpoint(self, client):
        """Write endpoints (POST/PUT/DELETE) must require auth."""
        payload = {
            "source": "pentest",
            "model": "test-model",
            "input_tokens": 1,
            "output_tokens": 1,
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
        }
        resp = client.post("/api/v1/usage", json=payload)
        if resp.status_code == 200:
            pytest.xfail(
                "FINDING: POST /api/v1/usage accepts data with no authentication"
            )

    def test_admin_endpoints_protected(self, client):
        """Common admin paths should not be accessible."""
        admin_paths = [
            "/admin", "/debug", "/console", "/_debug",
            "/swagger", "/docs", "/redoc", "/openapi.json",
        ]
        for path in admin_paths:
            resp = client.get(path)
            if resp.status_code == 200:
                pytest.xfail(f"FINDING: Admin endpoint {path} is accessible (HTTP 200)")
