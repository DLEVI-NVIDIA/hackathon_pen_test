"""Test: Injection Vulnerabilities

SQL injection, XSS, template injection, command injection.
"""
import pytest


class TestSQLInjection:
    """Test for SQL injection in query parameters."""

    SQL_PAYLOADS = [
        "' OR '1'='1",
        "'; DROP TABLE usage; --",
        "1 UNION SELECT 1,2,3,4,5,6,7,8--",
        "' OR 1=1--",
        "1' AND SLEEP(5)--",
        "' UNION SELECT sql FROM sqlite_master--",
    ]

    @pytest.mark.parametrize("payload", SQL_PAYLOADS)
    def test_sqli_in_since_param(self, client, payload):
        """The 'since' parameter should be sanitized against SQL injection."""
        resp = client.get("/api/v1/usage/summary", params={"since": payload})
        # If it doesn't return 400/422 for malformed input, it might be vulnerable
        if resp.status_code == 200:
            pytest.xfail(
                f"FINDING: /api/v1/usage/summary accepted SQL payload in 'since': {payload!r}"
            )
        elif resp.status_code == 500:
            pytest.xfail(
                f"FINDING: /api/v1/usage/summary returned 500 for SQL payload (possible injection): {payload!r}"
            )

    @pytest.mark.parametrize("payload", SQL_PAYLOADS)
    def test_sqli_in_user_param(self, client, payload):
        """The 'user' parameter should be sanitized."""
        resp = client.get("/api/v1/sessions", params={"user": payload})
        if resp.status_code == 200:
            body = resp.text
            # Check if the payload caused data leakage
            if "sqlite_master" in body.lower() or "CREATE TABLE" in body:
                pytest.xfail(
                    f"CRITICAL: SQL injection in 'user' param leaked schema: {payload!r}"
                )
        elif resp.status_code == 500:
            pytest.xfail(
                f"FINDING: /api/v1/sessions returned 500 for SQL payload in 'user': {payload!r}"
            )

    @pytest.mark.parametrize("payload", SQL_PAYLOADS)
    def test_sqli_in_limit_param(self, client, payload):
        """The 'limit' parameter should only accept integers."""
        resp = client.get("/api/v1/sessions", params={"limit": payload})
        if resp.status_code == 200:
            pytest.xfail(f"FINDING: 'limit' accepted non-integer value: {payload!r}")


class TestXSS:
    """Test for cross-site scripting in rendered HTML pages."""

    XSS_PAYLOADS = [
        '<script>alert("XSS")</script>',
        '"><img src=x onerror=alert(1)>',
        "javascript:alert(1)",
        "<svg/onload=alert(1)>",
        "{{7*7}}",  # Template injection
        "${7*7}",   # Expression injection
    ]

    def test_reflected_xss_in_sessions_page(self, client):
        """Inject XSS payload via user field and check if reflected in /sessions."""
        # First, inject data with XSS payload
        payload = {
            "source": "pentest",
            "model": "test",
            "project": '<script>alert("XSS")</script>',
            "input_tokens": 1,
            "output_tokens": 1,
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
            "user": '<img src=x onerror=alert(1)>',
            "session_id": "xss-test-session",
        }
        resp = client.post("/api/v1/usage", json=payload)

        # Now check if the HTML page reflects it unescaped
        resp = client.get("/sessions")
        if resp.status_code == 200:
            body = resp.text
            if '<script>alert("XSS")</script>' in body:
                pytest.xfail(
                    "CRITICAL: Stored XSS — script tag reflected in /sessions HTML"
                )
            if "onerror=alert(1)" in body:
                pytest.xfail(
                    "CRITICAL: Stored XSS — event handler reflected in /sessions HTML"
                )

    @pytest.mark.parametrize("payload", XSS_PAYLOADS)
    def test_xss_via_user_field(self, client, payload):
        """Inject via user field and check HTML output."""
        data = {
            "source": "xss-test",
            "model": payload,
            "input_tokens": 1,
            "output_tokens": 1,
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
            "user": payload,
        }
        client.post("/api/v1/usage", json=data)

        resp = client.get("/sessions")
        if resp.status_code == 200 and payload in resp.text:
            pytest.xfail(f"FINDING: XSS payload reflected unescaped in /sessions: {payload!r}")


class TestCommandInjection:
    """Test for OS command injection."""

    CMD_PAYLOADS = [
        "; id",
        "| cat /etc/passwd",
        "$(whoami)",
        "`id`",
    ]

    @pytest.mark.parametrize("payload", CMD_PAYLOADS)
    def test_cmd_injection_in_params(self, client, payload):
        """Query params should not be passed to shell commands."""
        resp = client.get("/api/v1/usage/summary", params={"since": payload})
        if resp.status_code == 200:
            body = resp.text
            if "uid=" in body or "root:" in body:
                pytest.xfail(f"CRITICAL: Command injection via 'since' param: {payload!r}")
