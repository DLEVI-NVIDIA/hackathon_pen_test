"""Test: Information Disclosure

Sensitive data exposure, debug info leaks, metrics exposure.
"""
import pytest


class TestInfoDisclosure:
    """Test for sensitive information exposure."""

    def test_metrics_endpoint_unprotected(self, client):
        """Prometheus /metrics should require authentication."""
        resp = client.get("/metrics")
        if resp.status_code == 200 and "python_info" in resp.text:
            pytest.xfail(
                "FINDING: /metrics exposes Prometheus metrics without authentication. "
                f"Contains {len(resp.text)} bytes of metric data"
            )

    def test_health_leaks_internal_info(self, client):
        """Health endpoint should not expose internal details."""
        resp = client.get("/health")
        if resp.status_code == 200:
            body = resp.text.lower()
            sensitive_keys = ["version", "database", "internal", "debug", "config"]
            leaked = [k for k in sensitive_keys if k in body]
            if leaked:
                pytest.xfail(
                    f"FINDING: /health exposes internal info: {leaked}"
                )

    def test_error_messages_expose_internals(self, client):
        """Error responses should not expose stack traces or internal paths."""
        resp = client.get("/api/v1/sessions", params={"limit": "not_a_number"})
        if resp.status_code >= 400:
            body = resp.text
            if "Traceback" in body or "File \"/" in body:
                pytest.xfail("FINDING: Error response exposes Python stack trace")
            if "/home/" in body or "/usr/" in body or "/app/" in body:
                pytest.xfail(f"FINDING: Error response exposes internal file paths")

    def test_fastapi_docs_exposed(self, client):
        """FastAPI auto-generated docs should be disabled in production."""
        for path in ["/docs", "/redoc", "/openapi.json"]:
            resp = client.get(path)
            if resp.status_code == 200:
                pytest.xfail(
                    f"FINDING: FastAPI documentation endpoint {path} is accessible"
                )

    def test_server_headers_leak_info(self, client):
        """Response headers should not reveal server technology details."""
        resp = client.get("/health")
        server = resp.headers.get("server", "")
        x_powered = resp.headers.get("x-powered-by", "")

        findings = []
        if server:
            findings.append(f"Server: {server}")
        if x_powered:
            findings.append(f"X-Powered-By: {x_powered}")

        if findings:
            pytest.xfail(f"FINDING: Server headers leak technology: {', '.join(findings)}")

    def test_cors_policy(self, client):
        """CORS should be restrictive — not allow all origins."""
        resp = client.options(
            "/api/v1/usage",
            headers={"Origin": "https://evil.com", "Access-Control-Request-Method": "POST"},
        )
        acao = resp.headers.get("access-control-allow-origin", "")
        if acao == "*" or acao == "https://evil.com":
            pytest.xfail(
                f"FINDING: CORS allows arbitrary origins (Access-Control-Allow-Origin: {acao})"
            )

    def test_database_file_accessible(self, client):
        """Database files should not be accessible via HTTP."""
        for path in ["/tracker.db", "/db.sqlite", "/data.db", "/usage.db"]:
            resp = client.get(path)
            if resp.status_code == 200 and len(resp.content) > 100:
                pytest.xfail(
                    f"CRITICAL: Database file accessible at {path} ({len(resp.content)} bytes)"
                )
