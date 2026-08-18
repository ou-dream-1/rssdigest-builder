# rssdigest-builder

Collect RSS and Atom items from a list of feeds into one Markdown digest.
Entries are normalized, filtered by age, and deduplicated by link so a story
that several feeds syndicate shows up once.

## Quick start

```
python -m rssdigest.cli feeds.txt --since 24h --out digest.md
```

`feeds.txt` holds one URL or local file path per line. Blank lines and lines
beginning with `#` are skipped, and unreadable sources are reported on stderr
without stopping the run.

## Options

| Flag | Default | Description |
| --- | --- | --- |
| `feeds` | required | Path to the feed list |
| `--since` | `24h` | Age window; accepts `90m`, `24h`, `7d` |
| `--limit` | `40` | Maximum entries written to the digest |
| `--out` | stdout | File to receive the Markdown digest |
| `--webhook-json` | off | Also write a JSON summary for a webhook |

## Sample input

```
# feeds.txt
https://lwn.net/headlines/rss
https://blog.rust-lang.org/feed.xml
fixtures/legacy-atom.xml
```

## Sample output

```
# Feed digest - 2024-06-05 12:00 UTC

2 entries from 2 feeds since 2024-06-04 12:00 UTC.

## 2024-06-05

- [Kernel 6.10 rc2](https://lwn.net/Articles/970000/) - https://lwn.net/headlines/rss
- [Rust 1.79 released](https://blog.rust-lang.org/2024/06/13/Rust-1.79.0.html) - https://blog.rust-lang.org/feed.xml
```

## Webhook payload

`--webhook-json run.json` writes the counters (`entries`, `feeds`,
`considered`, `duplicates`) plus the ten newest entries, shaped for a small
chat or automation webhook.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Digest written |
| `1` | Every source failed, so the digest is empty |
| `2` | Bad arguments, such as an unsupported `--since` window |

## Tests

```
python -m unittest discover -s tests
```
