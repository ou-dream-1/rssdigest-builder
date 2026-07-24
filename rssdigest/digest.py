"""Filtering, deduplication and rendering for collected feed entries."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from rssdigest.model import Digest, Entry

UNITS = {"m": "minutes", "h": "hours", "d": "days"}


def parse_window(raw: str) -> timedelta:
    """Convert a compact duration such as ``24h`` or ``90m`` into a delta."""
    text = raw.strip().lower()
    if len(text) < 2 or text[-1] not in UNITS or not text[:-1].isdigit():
        raise ValueError(f"unsupported window {raw!r}; use forms like 90m, 24h, 7d")
    return timedelta(**{UNITS[text[-1]]: int(text[:-1])})


def build(
    entries: list[Entry],
    window: timedelta,
    limit: int | None = None,
    now: datetime | None = None,
) -> Digest:
    """Select entries inside the window, newest first, without duplicates."""
    moment = now or datetime.now(timezone.utc)
    digest = Digest(since=moment - window, generated_at=moment)
    fresh = [entry for entry in entries if entry.published >= digest.since]
    digest.considered = len(fresh)
    for entry in sorted(fresh, key=lambda item: item.published, reverse=True):
        digest.add(entry)
    if limit is not None:
        digest.entries = digest.entries[:limit]
    return digest


def render_markdown(digest: Digest) -> str:
    """Render the digest as Markdown grouped by UTC calendar day."""
    lines = [
        f"# Feed digest - {digest.generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        f"{len(digest.entries)} entries from {digest.feed_count} feeds "
        f"since {digest.since.strftime('%Y-%m-%d %H:%M UTC')}.",
        "",
    ]
    current_day = None
    for entry in digest.entries:
        if entry.day != current_day:
            current_day = entry.day
            lines.extend([f"## {current_day}", ""])
        label = f"[{entry.title}]({entry.link})" if entry.link else entry.title
        lines.append(f"- {label} - {entry.feed}")
    if not digest.entries:
        lines.append("No entries matched the requested window.")
    return "\n".join(lines) + "\n"


def webhook_payload(digest: Digest) -> dict:
    """Build a JSON-friendly summary for a chat or automation webhook."""
    return {
        "kind": "rss_digest",
        "generated_at": digest.generated_at.isoformat(),
        "since": digest.since.isoformat(),
        "counts": {
            "entries": len(digest.entries),
            "feeds": digest.feed_count,
            "considered": digest.considered,
            "duplicates": digest.duplicates,
        },
        "entries": [
            {
                "title": entry.title,
                "link": entry.link,
                "feed": entry.feed,
                "published": entry.published.isoformat(),
            }
            for entry in digest.entries[:10]
        ],
    }
