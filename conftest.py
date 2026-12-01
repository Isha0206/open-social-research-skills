import json
import sys
from pathlib import Path

import pytest

from socialfetch.net import Response

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def fixture_json(name: str):
    return json.loads(fixture_text(name))


class FakeHttp:
    """Stands in for HttpClient. Give it responses in call order, or a function of (url, params)."""

    def __init__(self, responses=None, handler=None):
        self.responses = list(responses or [])
        self.handler = handler
        self.calls = []
        self.delay = None
        self.paced = []
        self.limiter = self  # libraries book rate-limit slots through http.limiter.wait(host, interval)

    def wait(self, host, interval):
        self.paced.append(host)

    def get(self, url, *, params=None, headers=None, cookies=None, impersonate=False):
        self.calls.append({"url": url, "params": params, "headers": headers, "impersonate": impersonate})
        if self.handler:
            return self.handler(url, params)
        return self.responses.pop(0)


def resp(status=200, body="", url="https://example.test/"):
    text = body if isinstance(body, str) else json.dumps(body)
    return Response(status=status, text=text, url=url)


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("SOCIALFETCH_CACHE_DIR", str(tmp_path / "cache"))
    for var in (
        "SOCIALFETCH_IG_SESSION_USER",
        "META_ACCESS_TOKEN",
        "SOCIALFETCH_DELAY",
        "SOCIALFETCH_COOKIES_FROM_BROWSER",
        "META_GRAPH_VERSION",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def no_instaloader(monkeypatch):
    """Make `import instaloader` fail even if it is installed."""
    monkeypatch.setitem(sys.modules, "instaloader", None)


@pytest.fixture
def ig_bundle():
    from socialfetch.backends.instagram import parse_web_profile_info

    return parse_web_profile_info(fixture_json("instagram_web_profile_info.json"))
