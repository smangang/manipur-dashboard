"""Polite outbound HTTP: robots.txt first, one request per host per interval, no bypassing."""

import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.config import Settings, get_settings
from ingestion.contract import RawDocument
from ingestion.registry import SourceConfig

MAX_REDIRECTS = 5
MAX_ATTACHMENTS = 40
MAX_PAGES = 2000
RETRY_WAITS = (30, 120)  # Seconds to back off when a site is briefly unavailable.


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


def _document(source: SourceConfig, response: httpx.Response) -> RawDocument:
    return RawDocument(
        source_id=source.id,
        url=str(response.url),
        fetched_at=datetime.now(UTC),
        body=response.content,
        content_type=response.headers.get("content-type"),
        http_status=response.status_code,
    )


def require_enabled(source: SourceConfig) -> None:
    if not source.enabled:
        raise FetchNotAllowed(
            f"{source.id} is disabled (robots_status={source.robots_status}, "
            f"tos_status={source.tos_status})"
        )


def fetch_url(source: SourceConfig, url: str, client: PoliteClient) -> RawDocument:
    """Fetch another page of an enabled source. The source's clearance covers only its host."""
    require_enabled(source)
    if urlsplit(url).netloc != urlsplit(str(source.url)).netloc:
        raise FetchNotAllowed(f"{url} is not on the host cleared for {source.id}")
    return _document(source, client.get(url))


def _fetch_page(
    source: SourceConfig, url: str, client: PoliteClient, sleep: Callable[[float], None]
) -> RawDocument:
    """One page of a long table. A brief outage must not waste the pages already read."""
    for wait in (*RETRY_WAITS, None):
        try:
            page = fetch_url(source, url, client)
            if page.http_status == 200:
                return page
            problem = f"HTTP {page.http_status}"
            retry = page.http_status in (429, 500, 502, 503, 504)
        except httpx.TransportError as exc:
            problem, retry = type(exc).__name__, True
        if wait is None or not retry:
            raise httpx.HTTPError(f"{problem} from {url}")
        sleep(wait)
    raise AssertionError("unreachable")


def fetch_paged(
    source: SourceConfig,
    page_url: Callable[[int], str],
    page_count: Callable[[RawDocument], int],
    is_last: Callable[[RawDocument], bool] = lambda _: False,
    client: PoliteClient | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> RawDocument:
    """Fetch a table page by page: the first page, with the others as its attachments."""
    require_enabled(source)
    with client or PoliteClient() as http:
        pages = [_fetch_page(source, page_url(1), http, sleep)]
        count = page_count(pages[0])
        if count > MAX_PAGES:
            raise ValueError(f"{count} pages; expected at most {MAX_PAGES}")
        while len(pages) < count and not is_last(pages[-1]):
            pages.append(_fetch_page(source, page_url(len(pages) + 1), http, sleep))
    return replace(pages[0], attachments=tuple(pages[1:]))


def fetch_source(
    source: SourceConfig,
    client: PoliteClient | None = None,
    find_links: Callable[[RawDocument], list[str]] | None = None,
) -> RawDocument:
    """Fetch a source's registry URL, then any links find_links picks from it."""
    require_enabled(source)
    with client or PoliteClient() as http:
        page = fetch_url(source, str(source.url), http)
        if find_links is None or (page.http_status or 0) >= 400:
            return page
        links = list(dict.fromkeys(find_links(page)))
        if len(links) > MAX_ATTACHMENTS:
            raise ValueError(f"{len(links)} linked documents; expected at most {MAX_ATTACHMENTS}")
        return replace(page, attachments=tuple(fetch_url(source, link, http) for link in links))
