from __future__ import annotations

from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import patch

from sherlock_project.notify import QueryNotify
from sherlock_project.result import QueryStatus
from sherlock_project.sherlock import sherlock


def test_list_errortype_with_response_url_disables_redirects():
    """When errorType is a list containing 'response_url', redirects must be disabled
    so redirected missing profiles (302) are classified as AVAILABLE rather than
    following the redirect to a 200 error page and falsely reporting CLAIMED."""
    captured_calls = []

    def fake_request(self, method, url, **kwargs):
        captured_calls.append((method, url, kwargs))
        fut = Future()
        if kwargs.get("allow_redirects"):
            # Following redirect lands on a 200 login/error page
            resp = SimpleNamespace(status_code=200, text="<html>Login</html>", encoding="utf-8", elapsed=0.01)
        else:
            # Disabling redirect captures the 302 redirect for a non-existent user
            resp = SimpleNamespace(status_code=302, text="", encoding="utf-8", elapsed=0.01)
        fut.set_result(resp)
        return fut

    site_data = {
        "ExampleSite": {
            "url": "https://example.com/u/{}",
            "urlMain": "https://example.com/",
            "errorType": ["response_url", "message"],
            "errorMsg": "Account does not exist",
        }
    }

    with patch("sherlock_project.sherlock.SherlockFuturesSession.request", fake_request):
        results = sherlock("nonexistent_user", site_data, QueryNotify())

    assert len(captured_calls) == 1
    assert captured_calls[0][2]["allow_redirects"] is False
    assert results["ExampleSite"]["status"].status == QueryStatus.AVAILABLE


def test_empty_site_data_returns_empty_dict_without_max_workers_crash():
    """Calling sherlock() with an empty site_data mapping must not crash with
    ValueError: max_workers must be greater than 0."""
    results = sherlock("alice", {}, QueryNotify())
    assert results == {}
