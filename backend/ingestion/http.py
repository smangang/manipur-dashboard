"""Polite outbound HTTP: robots.txt first, one request per host per interval, no bypassing."""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.config import Settings, get_settings
from ingestion.contract import RawDocument
from ingestion.registry import SourceConfig

MAX_REDIRECTS = 5


class FetchNotAllowed(Exception):
    """The registry or robots.txt does not permit this request."""


class PoliteClient:
    def __init__(
        self,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings or get_settings()
        if "@" not in self._settings.user_agent or "example." in self._settings.user_agent:
            raise FetchNotAllowed("USER_AGENT must carry a real contact email before fetching")
        self._client = httpx.Client(
            headers={"User-Agent": self._settings.user_agent},
            timeout=self._settings.request_timeout_seconds,
            follow_redirects=False,
            transport=transport,
        )
        self._sleep = sleep
        self._clock = clock
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser] = {}

    def __enter__(self) -> "PoliteClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self._client.close()

    def get(self, url: str) -> httpx.Response:
        """GET a URL, checking robots.txt for every hop of a redirect chain."""
        for _ in range(MAX_REDIRECTS + 1):
            robots = self._robots_for(url)
            agent = self._settings.user_agent
            if not robots.can_fetch(agent, url):
                raise FetchNotAllowed(f"robots.txt does not allow {url}")
            response = self._request(url, float(robots.crawl_delay(agent) or 0))
            if not response.has_redirect_location:
                return response
            url = urljoin(url, response.headers["location"])
        raise httpx.TooManyRedirects(f"more than {MAX_REDIRECTS} redirects")

    def _request(self, url: str, crawl_delay: float = 0) -> httpx.Response:
        host = urlsplit(url).netloc
        interval = max(self._settings.rate_limit_per_host_seconds, crawl_delay)
        if host in self._last_request:
            wait = self._last_request[host] + interval - self._clock()
            if wait > 0:
                self._sleep(wait)
        try:
            return self._client.get(url)
        finally:
            self._last_request[host] = self._clock()

    def _robots_for(self, url: str) -> RobotFileParser:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(f"{origin}/robots.txt")
        return self._robots[origin]

    def _load_robots(self, robots_url: str) -> RobotFileParser:
        url = robots_url
        for _ in range(MAX_REDIRECTS + 1):
            response = self._request(url)
            if not response.has_redirect_location:
                break
            url = urljoin(url, response.headers["location"])
        parser = RobotFileParser(robots_url)
        if response.status_code == 200:
            parser.parse(response.text.splitlines())
        elif response.status_code in (404, 410):
            parser.parse([])  # No robots.txt: nothing is disallowed.
        else:
            raise FetchNotAllowed(
                f"{robots_url} answered HTTP {response.status_code}; treating robots as unclear"
            )
        return parser


def fetch_source(source: SourceConfig, client: PoliteClient | None = None) -> RawDocument:
    """Fetch a source's registry URL. Refuses sources that are not enabled."""
    if not source.enabled:
        raise FetchNotAllowed(
            f"{source.id} is disabled (robots_status={source.robots_status}, "
            f"tos_status={source.tos_status})"
        )
    with client or PoliteClient() as http:
        response = http.get(str(source.url))
    return RawDocument(
        source_id=source.id,
        url=str(response.url),
        fetched_at=datetime.now(UTC),
        body=response.content,
        content_type=response.headers.get("content-type"),
        http_status=response.status_code,
    )
