#!/usr/bin/env python3
"""Recursive (same-domain) website scraper that emits a single Markdown report.

It performs a breadth-first crawl starting from a seed URL, following only
links that stay on the same registered domain, and writes every visited page
(title, URL, and extracted text) into one Markdown file.

Three fetch engines are available via ``--engine``:

* ``stealth``  – ``StealthyFetcher``, a stealth Chromium that passes most bot
  protections (default; best for sites that return 403 to plain HTTP clients).
* ``dynamic``  – ``DynamicFetcher``, a plain Playwright Chromium (renders JS).
* ``http``     – ``Fetcher``, a fast HTTP client with no browser (no JS).

Usage:
    python examples/recursive_scraper.py https://ie.com.br
    python examples/recursive_scraper.py https://ie.com.br --engine stealth --max-pages 50 --max-depth 3 -o ie.md
    python examples/recursive_scraper.py https://ie.com.br --engine http

The crawler is polite by default: it honours a delay between requests, skips
binary/asset URLs, and de-duplicates already-visited pages.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import deque
from datetime import datetime, timezone
from urllib.parse import urldefrag, urlparse

# URL suffixes we never want to crawl (assets, downloads, media).
_SKIP_SUFFIXES = (
    ".pdf", ".zip", ".gz", ".tar", ".rar", ".7z",
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico",
    ".mp4", ".mp3", ".avi", ".mov", ".webm", ".wav",
    ".css", ".js", ".json", ".xml", ".rss",
    ".woff", ".woff2", ".ttf", ".eot",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
)


def _registered_domain(host: str) -> str:
    """Return a best-effort registered domain (last two labels) for `host`.

    Treats `www.ie.com.br` and `ie.com.br` as the same site. This is a simple
    heuristic (no public-suffix list) but is good enough for same-site crawling.
    """
    host = host.lower().lstrip(".")
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    # Handle common two-level TLDs (e.g. com.br, co.uk).
    if labels[-2] in {"com", "co", "org", "net", "gov", "edu", "ac"} and len(labels) >= 3:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def _normalize(url: str) -> str:
    """Drop fragments and trailing slashes so URLs de-duplicate cleanly."""
    url, _ = urldefrag(url)
    if url.endswith("/") and url.count("/") > 3:
        url = url.rstrip("/")
    return url


def make_fetch(engine: str, timeout: int):
    """Return a ``fetch(url) -> Response`` callable for the chosen engine.

    ``timeout`` is given in seconds; browser engines expect milliseconds, so it
    is converted here. Browser engines are imported lazily so the ``http``
    engine works without Playwright installed.
    """
    if engine == "http":
        from scrapling.fetchers import Fetcher

        def fetch(url: str):
            return Fetcher.get(url, timeout=timeout, stealthy_headers=True)

    elif engine == "dynamic":
        from scrapling.fetchers import DynamicFetcher

        def fetch(url: str):
            return DynamicFetcher.fetch(
                url, timeout=timeout * 1000, network_idle=True, disable_resources=True
            )

    elif engine == "stealth":
        from scrapling.fetchers import StealthyFetcher

        def fetch(url: str):
            return StealthyFetcher.fetch(
                url,
                timeout=timeout * 1000,
                network_idle=True,
                disable_resources=True,
                solve_cloudflare=True,
                google_search=True,
            )

    else:  # pragma: no cover - argparse restricts choices
        raise ValueError(f"Unknown engine: {engine}")

    return fetch


def _is_crawlable(url: str, root_domain: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    if _registered_domain(parsed.netloc) != root_domain:
        return False
    if parsed.path.lower().endswith(_SKIP_SUFFIXES):
        return False
    return True


def crawl(seed: str, max_pages: int, max_depth: int, delay: float, timeout: int, engine: str = "stealth"):
    """Breadth-first crawl. Yields dicts with page data as each page is fetched."""
    fetch = make_fetch(engine, timeout)
    root_domain = _registered_domain(urlparse(seed).netloc)
    seen: set[str] = set()
    queue: deque[tuple[str, int]] = deque([(_normalize(seed), 0)])
    seen.add(_normalize(seed))

    while queue and len(seen) <= max_pages:
        url, depth = queue.popleft()
        try:
            resp = fetch(url)
        except Exception as exc:  # noqa: BLE001 - report and keep crawling
            yield {"url": url, "depth": depth, "error": str(exc)}
            continue

        title = resp.css_first("title::text")
        title = title.clean() if title else "(no title)"
        text = resp.get_all_text(separator="\n", strip=True, valid_values=True)

        links: list[str] = []
        if depth < max_depth:
            for href in resp.css("a::attr(href)"):
                absolute = _normalize(resp.urljoin(str(href)))
                if absolute in seen or not _is_crawlable(absolute, root_domain):
                    continue
                if len(seen) + len(queue) >= max_pages:
                    break
                seen.add(absolute)
                queue.append((absolute, depth + 1))
                links.append(absolute)

        yield {
            "url": url,
            "depth": depth,
            "status": resp.status,
            "title": title,
            "text": str(text),
            "links": links,
        }
        if delay:
            time.sleep(delay)


def to_markdown(seed: str, pages: list[dict]) -> str:
    ok = [p for p in pages if "error" not in p]
    errored = [p for p in pages if "error" in p]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    out: list[str] = []
    out.append(f"# Recursive scrape of {seed}\n")
    out.append(f"- Generated: {now}")
    out.append(f"- Pages crawled: {len(ok)}")
    if errored:
        out.append(f"- Pages with errors: {len(errored)}")
    out.append("")

    out.append("## Table of contents\n")
    for i, p in enumerate(ok, 1):
        anchor = f"page-{i}"
        out.append(f"{i}. [{p['title']}](#{anchor}) — `{p['url']}`")
    out.append("")

    for i, p in enumerate(ok, 1):
        out.append(f"<a id='page-{i}'></a>")
        out.append(f"## {i}. {p['title']}\n")
        out.append(f"- URL: <{p['url']}>")
        out.append(f"- Depth: {p['depth']} · HTTP {p['status']}")
        out.append("")
        body = p["text"].strip()
        out.append(body if body else "_(no extractable text)_")
        out.append("\n---\n")

    if errored:
        out.append("## Errors\n")
        for p in errored:
            out.append(f"- `{p['url']}` — {p['error']}")
        out.append("")

    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", help="Seed URL to start crawling from")
    parser.add_argument(
        "--engine",
        choices=("stealth", "dynamic", "http"),
        default="stealth",
        help="Fetch engine: stealth browser (default), dynamic browser, or plain http",
    )
    parser.add_argument("--max-pages", type=int, default=25, help="Max pages to fetch (default: 25)")
    parser.add_argument("--max-depth", type=int, default=2, help="Max link depth from the seed (default: 2)")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds to wait between requests (default: 1.0)")
    parser.add_argument("--timeout", type=int, default=30, help="Per-request timeout in seconds (default: 30)")
    parser.add_argument("-o", "--output", default=None, help="Output Markdown file (default: <domain>.md)")
    args = parser.parse_args(argv)

    if not urlparse(args.seed).scheme:
        args.seed = "https://" + args.seed

    out_path = args.output or (_registered_domain(urlparse(args.seed).netloc) + ".md")

    pages: list[dict] = []
    print(
        f"Crawling {args.seed} via '{args.engine}' engine "
        f"(max {args.max_pages} pages, depth {args.max_depth})...",
        file=sys.stderr,
    )
    for page in crawl(args.seed, args.max_pages, args.max_depth, args.delay, args.timeout, args.engine):
        if "error" in page:
            print(f"  ! {page['url']} -> {page['error']}", file=sys.stderr)
        else:
            print(f"  + [{page['status']}] d{page['depth']} {page['url']}", file=sys.stderr)
        pages.append(page)

    markdown = to_markdown(args.seed, pages)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(markdown)
    print(f"\nWrote {out_path} ({len(markdown)} chars, {len(pages)} pages).", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
