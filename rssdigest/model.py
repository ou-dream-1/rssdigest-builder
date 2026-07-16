"""Dataclasses describing normalized entries and the finished digest."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class Entry:
    """A single dated item taken from an RSS or Atom document."""

    feed: str
    title: str
    link: str
    published: datetime
    summary: str = ""

    @property
    def key(self) -> str:
        """Identity used to collapse the same story syndicated twice."""
        return (self.link or self.title).strip().lower()

    @property
    def day(self) -> str:
        """UTC calendar day, used to group entries in the digest body."""
        return self.published.astimezone(timezone.utc).strftime("%Y-%m-%d")


@dataclass
class Digest:
    """Entries selected for one run plus the counters behind that selection."""

    since: datetime
    generated_at: datetime
    entries: list[Entry] = field(default_factory=list)
    considered: int = 0
    duplicates: int = 0

    def add(self, entry: Entry) -> bool:
        """Append an entry unless its key was already collected."""
        if any(existing.key == entry.key for existing in self.entries):
            self.duplicates += 1
            return False
        self.entries.append(entry)
        return True

    @property
    def feed_count(self) -> int:
        """Number of distinct sources represented in the digest."""
        return len({entry.feed for entry in self.entries})
