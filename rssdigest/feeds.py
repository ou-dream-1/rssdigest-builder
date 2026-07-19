"""RSS 2.0 and Atom parsing with nothing but the standard library."""

from __future__ import annotations

import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from rssdigest.model import Entry

ATOM = "{http://www.w3.org/2005/Atom}"


class FeedError(ValueError):
    """Raised when a document is neither usable RSS nor usable Atom."""


def parse_datetime(raw: str | None) -> datetime | None:
    """Return a UTC timestamp for RFC 822 or ISO 8601 input."""
    if not raw:
        return None
    text = raw.strip()
    try:
        return parsedate_to_datetime(text).astimezone(timezone.utc)
    except (TypeError, ValueError):
        pass
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _text(node: ET.Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return " ".join(node.text.split())


def _atom_entries(root: ET.Element, feed_name: str) -> list[Entry]:
    entries: list[Entry] = []
    for item in root.findall(f"{ATOM}entry"):
        link = ""
        for link_node in item.findall(f"{ATOM}link"):
            if link_node.get("rel", "alternate") == "alternate":
                link = link_node.get("href", "")
                break
        published = parse_datetime(_text(item.find(f"{ATOM}updated")))
        if published is None:
            published = parse_datetime(_text(item.find(f"{ATOM}published")))
        if published is None:
            continue
        entries.append(
            Entry(
                feed=feed_name,
                title=_text(item.find(f"{ATOM}title")) or "(untitled)",
                link=link,
                published=published,
                summary=_text(item.find(f"{ATOM}summary")),
            )
        )
    return entries


def _rss_entries(root: ET.Element, feed_name: str) -> list[Entry]:
    channel = root.find("channel")
    if channel is None:
        return []
    entries: list[Entry] = []
    for item in channel.findall("item"):
        published = parse_datetime(_text(item.find("pubDate")))
        if published is None:
            continue
        entries.append(
            Entry(
                feed=feed_name,
                title=_text(item.find("title")) or "(untitled)",
                link=_text(item.find("link")),
                published=published,
                summary=_text(item.find("description")),
            )
        )
    return entries


def parse_feed(text: str, feed_name: str) -> list[Entry]:
    """Parse a feed document, keeping only entries that carry a date."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise FeedError(f"{feed_name}: not well-formed XML") from exc
    if root.tag == f"{ATOM}feed":
        return _atom_entries(root, feed_name)
    if root.tag == "rss":
        return _rss_entries(root, feed_name)
    raise FeedError(f"{feed_name}: unsupported root element {root.tag}")


def read_feed(source: str) -> list[Entry]:
    """Load a feed from a local path or from an http(s) URL."""
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=10) as response:
            body = response.read().decode("utf-8", "replace")
    else:
        body = Path(source).expanduser().read_text(encoding="utf-8")
    return parse_feed(body, source)
