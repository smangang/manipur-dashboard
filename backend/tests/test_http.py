import httpx
import pytest

from app.config import Settings
from ingestion.http import FetchNotAllowed, PoliteClient, fetch_source
from ingestion.registry import load_registry


class Clock:
    now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def make_client(routes, clock=None, **settings):
    """routes maps URL -> httpx.Response. Records (time, url) for every request."""
    clock = clock or Clock()
    seen = []

    def handler(request):
        seen.append((clock.now, str(request.url)))
        return routes[str(request.url)]

    client = PoliteClient(
        Settings(**settings), httpx.MockTransport(handler), sleep=clock.sleep, clock=clock
    )
    return client, seen


def test_requests_to_one_host_are_spaced():
    client, seen = make_client(
        {
            "https://a.test/robots.txt": httpx.Response(404),
            "https://a.test/1": httpx.Response(200),
            "https://a.test/2": httpx.Response(200),
        }
    )
    client.get("https://a.test/1")
    client.get("https://a.test/2")
    assert [when for when, _ in seen] == [0, 2, 4]


def test_crawl_delay_longer_than_the_limit_wins():
    robots = httpx.Response(200, text="User-agent: *\nCrawl-delay: 10\n")
    client, seen = make_client(
        {"https://a.test/robots.txt": robots, "https://a.test/1": httpx.Response(200)}
    )
    client.get("https://a.test/1")
    assert seen[-1][0] == 10


def test_disallowed_path_is_never_requested():
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
    client, seen = make_client({"https://a.test/robots.txt": robots})
    with pytest.raises(FetchNotAllowed):
        client.get("https://a.test/private/x")
    assert len(seen) == 1


@pytest.mark.parametrize("status", [401, 403, 500, 503])
def test_unreadable_robots_blocks_the_fetch(status):
    client, _ = make_client({"https://a.test/robots.txt": httpx.Response(status)})
    with pytest.raises(FetchNotAllowed, match="unclear"):
        client.get("https://a.test/1")


def test_redirect_target_robots_are_checked():
    client, _ = make_client(
        {
            "https://a.test/robots.txt": httpx.Response(404),
            "https://a.test/1": httpx.Response(302, headers={"location": "https://b.test/2"}),
            "https://b.test/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /\n"),
        }
    )
    with pytest.raises(FetchNotAllowed, match="b.test"):
        client.get("https://a.test/1")


def test_placeholder_contact_is_refused():
    with pytest.raises(FetchNotAllowed, match="contact email"):
        make_client({}, user_agent="ManipurPublicPortal/1.0 (+contact@example.org)")


def test_disabled_source_is_refused():
    with pytest.raises(FetchNotAllowed, match="disabled"):
        fetch_source(load_registry()["empSc_notices"])
