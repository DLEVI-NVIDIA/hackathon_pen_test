"""Shared pytest fixtures for pentest harness."""
import os
import pytest
import httpx


@pytest.fixture(scope="session")
def target_url():
    """Base URL of the target service."""
    url = os.environ.get("TARGET_URL", "http://localhost:8111")
    return url.rstrip("/")


@pytest.fixture(scope="session")
def client(target_url):
    """HTTP client for the target service."""
    with httpx.Client(base_url=target_url, timeout=30.0, follow_redirects=True) as c:
        yield c


@pytest.fixture(scope="session")
def async_client(target_url):
    """Async HTTP client for the target service."""
    return httpx.AsyncClient(base_url=target_url, timeout=30.0, follow_redirects=True)
