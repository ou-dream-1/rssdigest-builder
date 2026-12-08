"""Unit tests for feed parsing, window parsing and digest rendering."""

import unittest
from datetime import datetime, timedelta, timezone

from rssdigest import digest as digest_mod
from rssdigest.feeds import FeedError, parse_datetime, parse_feed
from rssdigest.model import Entry

RSS = """<?xml version="1.0"?>
<rss version="2.0">
  <channel>
    <title>Sample</title>
    <item>
      <title>First post</title>
      <link>https://news.test/first</link>
      <pubDate>Mon, 03 Jun 2024 09:00:00 GMT</pubDate>
      <description>Intro   text.</description>
    </item>
  </channel>
</rss>"""

ATOM = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Second post</title>
    <link rel="alternate" href="https://news.test/second"/>
    <updated>2024-06-04T10:30:00Z</updated>
    <summary>Atom body.</summary>
  </entry>
</feed>"""


class ParseDatetimeTest(unittest.TestCase):
    def test_rfc822(self):
        stamp = parse_datetime("Mon, 03 Jun 2024 09:00:00 GMT")
        self.assertEqual(stamp, datetime(2024, 6, 3, 9, tzinfo=timezone.utc))

    def test_iso_zulu(self):
        self.assertEqual(parse_datetime("2024-06-04T10:30:00Z").minute, 30)

    def test_garbage(self):
        self.assertIsNone(parse_datetime("not a date"))
        self.assertIsNone(parse_datetime(None))


class ParseFeedTest(unittest.TestCase):
    def test_rss_entry(self):
        entries = parse_feed(RSS, "rss.xml")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].key, "https://news.test/first")
        self.assertEqual(entries[0].summary, "Intro text.")

    def test_atom_entry(self):
        entries = parse_feed(ATOM, "atom.xml")
        self.assertEqual(entries[0].title, "Second post")
        self.assertEqual(entries[0].day, "2024-06-04")

    def test_unsupported_root(self):
        with self.assertRaises(FeedError):
            parse_feed("<html><body/></html>", "page.html")

    def test_broken_xml(self):
        with self.assertRaises(FeedError):
            parse_feed("<rss><channel>", "broken.xml")


class WindowTest(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(digest_mod.parse_window("24h"), timedelta(hours=24))

    def test_days(self):
        self.assertEqual(digest_mod.parse_window("7d"), timedelta(days=7))

    def test_rejects_unknown_unit(self):
        with self.assertRaises(ValueError):
            digest_mod.parse_window("3w")

    def test_rejects_missing_number(self):
        with self.assertRaises(ValueError):
            digest_mod.parse_window("h")


def make_entry(slug: str, hours_ago: int, now: datetime) -> Entry:
    return Entry(
        feed="feed-a",
        title=slug,
        link=f"https://news.test/{slug}",
        published=now - timedelta(hours=hours_ago),
    )


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2024, 6, 5, 12, tzinfo=timezone.utc)

    def test_drops_old_entries(self):
        entries = [make_entry("fresh", 2, self.now), make_entry("stale", 48, self.now)]
        result = digest_mod.build(entries, timedelta(hours=24), now=self.now)
        self.assertEqual([entry.title for entry in result.entries], ["fresh"])
        self.assertEqual(result.considered, 1)

    def test_collapses_duplicate_links(self):
        first = make_entry("story", 1, self.now)
        second = Entry(
            feed="feed-b",
            title="Story again",
            link=first.link,
            published=first.published,
        )
        result = digest_mod.build([first, second], timedelta(hours=24), now=self.now)
        self.assertEqual(len(result.entries), 1)
        self.assertEqual(result.duplicates, 1)
        self.assertEqual(result.feed_count, 1)

    def test_limit_keeps_newest(self):
        entries = [make_entry(f"item-{n}", n, self.now) for n in range(1, 6)]
        result = digest_mod.build(entries, timedelta(hours=24), limit=2, now=self.now)
        self.assertEqual([entry.title for entry in result.entries], ["item-1", "item-2"])

    def test_markdown_grouping(self):
        result = digest_mod.build([make_entry("only", 1, self.now)], timedelta(hours=24), now=self.now)
        text = digest_mod.render_markdown(result)
        self.assertIn("## 2024-06-05", text)
        self.assertIn("[only](https://news.test/only)", text)

    def test_empty_digest_message(self):
        result = digest_mod.build([], timedelta(hours=24), now=self.now)
        self.assertIn("No entries matched", digest_mod.render_markdown(result))

    def test_webhook_payload_counts(self):
        result = digest_mod.build([make_entry("only", 1, self.now)], timedelta(hours=24), now=self.now)
        payload = digest_mod.webhook_payload(result)
        self.assertEqual(payload["kind"], "rss_digest")
        self.assertEqual(payload["counts"]["entries"], 1)
        self.assertEqual(payload["counts"]["duplicates"], 0)
