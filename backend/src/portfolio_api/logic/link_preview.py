"""SSRF-safe URL canonicalization, YouTube detection, and OpenGraph thumbnail fetcher."""

from __future__ import annotations

import ipaddress
import json
import logging
import socket
import urllib.request
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse

logger = logging.getLogger(__name__)

_TRACKING_PARAMS = frozenset(
    {
        "si",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "fbclid",
        "gclid",
    }
)
_USER_AGENT = "Mozilla/5.0 (compatible; PortfolioFieldNotesBot/1.0)"
_MAX_HTML_BYTES = 256 * 1024
_MAX_IMAGE_BYTES = 2 * 1024 * 1024
_CONTENT_TYPE_TO_EXT = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


class UnsafeUrlError(ValueError):
    """Raised when a URL uses an invalid scheme or targets a private/internal host."""


@dataclass(frozen=True)
class LinkPreviewData:
    """Extracted metadata and optional thumbnail bytes for a URL."""

    url: str
    title: str
    summary: str
    domain: str
    kind: str  # "video" | "article"
    thumbnail_url: str | None = None
    thumbnail_bytes: bytes | None = None
    thumbnail_ext: str | None = None
    thumbnail_content_type: str | None = None


class _HeadMetaParser(HTMLParser):
    """Minimal HTML head parser extracting title and OpenGraph/meta description & image."""

    def __init__(self) -> None:
        super().__init__()
        self._in_title = False
        self.title_parts: list[str] = []
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower == "title":
            self._in_title = True
            return
        if tag_lower == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            key = (attr_map.get("property") or attr_map.get("name") or "").strip().lower()
            content = attr_map.get("content", "").strip()
            if key and content and key not in self.meta:
                self.meta[key] = unescape(content)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)

    @property
    def page_title(self) -> str:
        return unescape("".join(self.title_parts)).strip()


def assert_public_http_url(raw_url: str) -> str:
    """Validate HTTP(S) URL and reject private, loopback, or link-local targets."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise UnsafeUrlError("URL must start with http:// or https:// and include a valid host.")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("URLs with embedded credentials are not allowed.")

    hostname = parsed.hostname.strip().lower()
    if hostname in ("localhost", "ip6-localhost") or hostname.endswith(".local"):
        raise UnsafeUrlError("Private or local network hosts are not allowed.")

    try:
        addr_infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise UnsafeUrlError(f"Unable to resolve host '{hostname}'.") from exc

    if not addr_infos:
        raise UnsafeUrlError(f"No network addresses resolved for '{hostname}'.")

    for info in addr_infos:
        raw_ip = info[4][0].split("%", 1)[0]
        ip_obj = ipaddress.ip_address(raw_ip)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise UnsafeUrlError("Private or internal IP targets are not allowed.")

    return raw_url.strip()


def extract_youtube_id(url: str) -> str | None:
    """Extract 11-char YouTube video ID from youtu.be or youtube.com URLs."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/", 1)[0]
        return vid if vid else None
    if host in ("youtube.com", "m.youtube.com", "youtube-nocookie.com"):
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [None])[0]
        for prefix in ("/shorts/", "/embed/", "/live/"):
            if parsed.path.startswith(prefix):
                vid = parsed.path.removeprefix(prefix).split("/", 1)[0]
                return vid if vid else None
    return None


def canonicalize_url(raw_url: str) -> str:
    """Normalize URL and strip tracking query parameters such as ?si= and utm_*."""
    trimmed = raw_url.strip()
    yt_id = extract_youtube_id(trimmed)
    if yt_id:
        return f"https://youtu.be/{yt_id}"

    parsed = urlparse(trimmed)
    filtered_qs = [
        (k, v)
        for k, v in parse_qs(parsed.query, keep_blank_values=False).items()
        if k.lower() not in _TRACKING_PARAMS
    ]
    clean_query = urlencode(filtered_qs, doseq=True)
    return urlunparse(parsed._replace(query=clean_query))


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Validate every redirect hop against SSRF rules before following."""

    def redirect_request(  # type: ignore[override]
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        assert_public_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _fetch_bytes(url: str, *, timeout: int, max_bytes: int) -> tuple[bytes, str]:
    assert_public_http_url(url)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with opener.open(request, timeout=timeout) as resp:
        content_type = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        data = resp.read(max_bytes + 1)
        if len(data) > max_bytes:
            data = data[:max_bytes]
        return data, content_type


def _download_thumbnail(image_url: str, *, timeout: int) -> tuple[bytes, str, str] | None:
    try:
        data, content_type = _fetch_bytes(image_url, timeout=timeout, max_bytes=_MAX_IMAGE_BYTES)
    except Exception:
        logger.info("Skipping thumbnail download for %s", image_url, exc_info=True)
        return None
    ext = _CONTENT_TYPE_TO_EXT.get(content_type)
    if not ext or not data:
        return None
    return data, ext, content_type


def fetch_link_preview(raw_url: str, *, timeout: int = 6) -> LinkPreviewData:
    """Fetch clean title, summary, and optional thumbnail bytes for a public URL."""
    safe_raw = assert_public_http_url(raw_url)
    clean_url = canonicalize_url(safe_raw)
    parsed = urlparse(clean_url)
    domain = (parsed.hostname or "").lower().removeprefix("www.")

    yt_id = extract_youtube_id(clean_url)
    if yt_id:
        title = f"YouTube Video ({yt_id})"
        summary = "Watch on YouTube"
        oembed_url = (
            "https://www.youtube.com/oembed?"
            + urlencode({"url": f"https://www.youtube.com/watch?v={yt_id}", "format": "json"})
        )
        try:
            raw_json, _ = _fetch_bytes(oembed_url, timeout=timeout, max_bytes=32 * 1024)
            parsed_oembed = json.loads(raw_json.decode("utf-8", errors="replace"))
            if isinstance(parsed_oembed.get("title"), str) and parsed_oembed["title"].strip():
                title = parsed_oembed["title"].strip()
            if isinstance(parsed_oembed.get("author_name"), str):
                author = parsed_oembed["author_name"].strip()
                if author:
                    summary = f"YouTube · {author}"
        except Exception:
            logger.info("YouTube oEmbed unavailable for %s", yt_id, exc_info=True)

        thumb_url = f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"
        downloaded = _download_thumbnail(thumb_url, timeout=timeout)
        return LinkPreviewData(
            url=clean_url,
            title=title,
            summary=summary,
            domain="youtube.com",
            kind="video",
            thumbnail_url=thumb_url,
            thumbnail_bytes=downloaded[0] if downloaded else None,
            thumbnail_ext=downloaded[1] if downloaded else None,
            thumbnail_content_type=downloaded[2] if downloaded else None,
        )

    title = domain or clean_url
    summary = ""
    thumb_url: str | None = None
    downloaded: tuple[bytes, str, str] | None = None

    try:
        html_bytes, content_type = _fetch_bytes(
            clean_url, timeout=timeout, max_bytes=_MAX_HTML_BYTES
        )
        if "html" in content_type or not content_type:
            parser = _HeadMetaParser()
            parser.feed(html_bytes.decode("utf-8", errors="replace"))
            title = (
                parser.meta.get("og:title")
                or parser.meta.get("twitter:title")
                or parser.page_title
                or title
            )[:240]
            summary = (
                parser.meta.get("og:description")
                or parser.meta.get("description")
                or parser.meta.get("twitter:description")
                or ""
            )[:500]
            raw_img = parser.meta.get("og:image") or parser.meta.get("twitter:image")
            if raw_img:
                resolved_img = urljoin(clean_url, raw_img)
                downloaded = _download_thumbnail(resolved_img, timeout=timeout)
                if downloaded:
                    thumb_url = resolved_img
    except UnsafeUrlError:
        raise
    except Exception:
        logger.info("HTML metadata fetch fell back to domain for %s", clean_url, exc_info=True)

    return LinkPreviewData(
        url=clean_url,
        title=title,
        summary=summary,
        domain=domain,
        kind="article",
        thumbnail_url=thumb_url,
        thumbnail_bytes=downloaded[0] if downloaded else None,
        thumbnail_ext=downloaded[1] if downloaded else None,
        thumbnail_content_type=downloaded[2] if downloaded else None,
    )
