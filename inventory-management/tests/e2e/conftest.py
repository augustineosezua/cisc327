"""Shared setup for the browser-based E2E tests.

These tests drive a real browser against a running copy of the app over HTTP,
so start the app first (``python run.py`` or the Docker container) and then run
``python -m pytest tests/e2e -v --headed``.

The app is expected at http://127.0.0.1:5000. To point the tests somewhere
else (for example a container published on another port), pass
``--base-url http://127.0.0.1:5001`` or set ``E2E_BASE_URL``.
"""

import os
import urllib.error
import urllib.request

import pytest

DEFAULT_BASE_URL = "http://127.0.0.1:5000"


@pytest.fixture(scope="session")
def base_url(pytestconfig):
    """Base URL that Playwright's ``page.goto("/...")`` calls resolve against."""
    return (
        pytestconfig.getoption("base_url", default=None)
        or os.environ.get("E2E_BASE_URL")
        or DEFAULT_BASE_URL
    )


@pytest.fixture(scope="session", autouse=True)
def app_is_running(base_url):
    """Fail fast with a clear message if nothing is serving the app."""
    try:
        with urllib.request.urlopen(f"{base_url}/", timeout=5) as response:
            body = response.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, OSError) as exc:
        pytest.fail(
            f"The app is not reachable at {base_url} ({exc}). Start it with "
            "`python run.py` or `docker run --rm -p 5000:5000 cisc327-a4` "
            "before running the E2E tests. On macOS, AirPlay Receiver also "
            "uses port 5000; see the README.",
            pytrace=False,
        )
    if "Inventory Management System" not in body:
        pytest.fail(
            f"Something is answering at {base_url}, but it is not the "
            "Inventory Management app.",
            pytrace=False,
        )
