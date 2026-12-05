#!/usr/bin/env python3
"""Fetch a web page, print its readable text and save it to the run's pages folder.

Usage: read_page.py <run_dir> <url>

The page reader for Gemini research workers. HTML is reduced to its visible text, one
block per line; other text types print as-is. The saved copy starts with the requested
URL and the final URL after redirects, so check_claims.py can match a claim to the page
it quotes. Exits non-zero, saving nothing, on HTTP errors and non-text responses.
"""

import hashlib
import html.parser
import sys
import urllib.request
from pathlib import Path

SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "head"}
BLOCK_TAGS = {
    "p", "div", "section", "article", "main", "li", "ul", "ol", "tr", "table", "br",
    "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "header", "footer", "nav", "dt", "dd",
}


class TextExtractor(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip_depth += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self):
        lines = (" ".join(line.split()) for line in "".join(self.parts).splitlines())
        return "\n".join(line for line in lines if line)


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: read_page.py <run_dir> <url>")
    run_dir, url = Path(sys.argv[1]), sys.argv[2]
    if not run_dir.is_dir():
        sys.exit(f"read_page: run directory {run_dir} does not exist")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research reader)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        content_type = response.headers.get_content_type()
        body = response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        final_url = response.geturl()
    if not (content_type.startswith("text/") or content_type in {"application/json", "application/xml"}):
        sys.exit(f"read_page: {final_url} is {content_type}, not a text page")
    if content_type == "text/html":
        extractor = TextExtractor()
        extractor.feed(body)
        text = extractor.text()
    else:
        text = body
    page = f"requested: {url}\nurl: {final_url}\n\n{text}\n"
    pages = run_dir / "pages"
    pages.mkdir(exist_ok=True)
    (pages / (hashlib.sha1(url.encode()).hexdigest()[:12] + ".txt")).write_text(page)
    print(page)


if __name__ == "__main__":
    main()
