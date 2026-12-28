import importlib.util
from pathlib import Path
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_source_links", ROOT / "scripts/check_source_links.py")
links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(links)


def test_adversarial_link_policy_rejects_unsafe_redirects_and_unknown_ids():
    for url in ("http://example.org", "https://user:pass@example.org", "file:///etc/passwd", "https://example.org:80"):
        assert not links.safe_url(url)
        assert links.check_link(url)["state"] == "invalid-url"
    with pytest.raises(ValueError):
        links.Redirect().redirect_request(None, None, 302, "redirect", {}, "http://example.org")
    with pytest.raises(ValueError):
        links.report(["not-a-source"])


def test_head_rejection_uses_range_get_without_claiming_identity(monkeypatch):
    calls = []
    class Reply:
        status = 206
        url = "https://example.org/file"
        def __enter__(self): return self
        def __exit__(self, *args): pass
    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            if request.method == "HEAD":
                raise HTTPError(request.full_url, 405, "method", {}, None)
            return Reply()
    monkeypatch.setattr(links, "build_opener", lambda *args: Opener())
    result = links.check_link(Reply.url)
    assert [r.method for r in calls] == ["HEAD", "GET"]
    assert calls[1].get_header("Range") == "bytes=0-0"
    assert result["state"] == "reachable" and result["byte_identity_verified"] is False
