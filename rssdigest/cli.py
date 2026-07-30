"""Command line front end for the RSS digest builder."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rssdigest import digest as digest_mod
from rssdigest.feeds import FeedError, read_feed


def load_sources(path: Path) -> list[str]:
    """Read the feed list, skipping blank lines and ``#`` comments."""
    sources: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        sources.append(text)
    return sources


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rssdigest",
        description="Collect RSS and Atom items into one Markdown digest.",
    )
    parser.add_argument("feeds", type=Path, help="file listing one feed per line")
    parser.add_argument("--since", default="24h", help="age window, e.g. 90m, 24h, 7d")
    parser.add_argument("--limit", type=int, default=40, help="maximum entries to keep")
    parser.add_argument("--out", type=Path, help="write the digest here instead of stdout")
    parser.add_argument("--webhook-json", type=Path, help="also write a JSON run summary")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        window = digest_mod.parse_window(args.since)
    except ValueError as exc:
        print(f"rssdigest: {exc}", file=sys.stderr)
        return 2
    if args.limit < 1:
        print("rssdigest: --limit must be at least 1", file=sys.stderr)
        return 2

    entries = []
    failures = 0
    for source in load_sources(args.feeds):
        try:
            entries.extend(read_feed(source))
        except (OSError, FeedError) as exc:
            failures += 1
            print(f"rssdigest: skipped {source}: {exc}", file=sys.stderr)

    result = digest_mod.build(entries, window, limit=args.limit)
    markdown = digest_mod.render_markdown(result)
    if args.out:
        args.out.write_text(markdown, encoding="utf-8")
    else:
        sys.stdout.write(markdown)

    if args.webhook_json:
        payload = digest_mod.webhook_payload(result)
        args.webhook_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return 1 if failures and not result.entries else 0


if __name__ == "__main__":
    raise SystemExit(main())
