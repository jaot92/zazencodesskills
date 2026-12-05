#!/usr/bin/env python3
"""Check every research worker's claims against the pages the swarm actually read.

Usage: check_claims.py <run_dir>

Reads <run_dir>/claims/*.json (one file per worker) and <run_dir>/pages/*.txt (saved by
read_page.py). A claim is OK only when its URL is a page that was read (requested or
final URL) and its quote appears in that same page's text. Writes the full report, every
claim with its quote, to <run_dir>/CHECKED.md. Prints a short report: each worker's
answer, claim counts, flagged claims and unconfirmed items. Exits 1 when there are no
claim files or a claim file is malformed.
"""

import json
import re
import sys
from pathlib import Path

URL_RE = re.compile(r"https?://[^\s)\]>\"'`]+")
MIN_QUOTE_WORDS = 5


def normalize_text(text):
    return " ".join(re.sub(r"[^0-9a-z]+", " ", text.lower()).split())


def normalize_url(url):
    url = url.split("#", 1)[0].rstrip(".,;:")
    url = re.sub(r"^http://", "https://", url)
    url = re.sub(r"^https://www\.", "https://", url)
    return url.rstrip("/")


def load_pages(run_dir):
    pages = {}
    for path in sorted((run_dir / "pages").glob("*.txt")):
        header, _, text = path.read_text(errors="replace").partition("\n\n")
        fields = dict(line.split(": ", 1) for line in header.splitlines())
        text = normalize_text(text)
        for key in ("requested", "url"):
            pages[normalize_url(fields[key])] = text
    return pages


def load_worker(path):
    data = json.loads(path.read_text())
    for key, kind in (("question", str), ("answer", str), ("claims", list), ("unconfirmed", list)):
        if not isinstance(data.get(key), kind):
            raise ValueError(f'"{key}" must be a {kind.__name__}')
    for claim in data["claims"]:
        if not all(isinstance(claim.get(k), str) for k in ("claim", "url", "quote")):
            raise ValueError('each claim needs string "claim", "url" and "quote"')
    return data


def check_worker(name, data, pages):
    """Return (full report, short report) for one worker."""
    head = [f"## {name}: {data['question']}", "", data["answer"].strip(), ""]
    lines = head + ["### Claims", ""]
    flags = []
    ok = 0
    for number, claim in enumerate(data["claims"], 1):
        page = pages.get(normalize_url(claim["url"]))
        quote = normalize_text(claim["quote"])
        if page is None:
            problem = "URL was never read"
        elif len(quote.split()) < MIN_QUOTE_WORDS:
            problem = "quote is under 5 words"
        elif quote not in page:
            problem = "quote is not on that page"
        else:
            problem = None
        ok += problem is None
        if problem is not None:
            flags.append(f"- [FLAG: {problem}] {claim['claim']} ({claim['url']})")
        lines.append(f"{number}. [{'OK' if problem is None else 'FLAG: ' + problem}] {claim['claim']}")
        lines.append(f"   {claim['url']}")
        lines.append(f"   > {' '.join(claim['quote'].split())}")
    unread = sorted({u for u in URL_RE.findall(data["answer"]) if normalize_url(u) not in pages})
    tail = []
    if unread:
        tail += ["", "### Linked in the answer but never read (FLAG)", ""] + [f"- {u}" for u in unread]
    if data["unconfirmed"]:
        tail += ["", "### Unconfirmed", ""] + [f"- {item}" for item in data["unconfirmed"]]
    verdict = "FAILED: no claim passed the check" if ok == 0 else f"{ok} of {len(data['claims'])} claims OK"
    tail += ["", f"Result: {verdict}.", ""]
    short = head + ([ "### Flagged claims", ""] + flags if flags else []) + tail
    return "\n".join(lines + tail), "\n".join(short)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: check_claims.py <run_dir>")
    run_dir = Path(sys.argv[1])
    claim_files = sorted((run_dir / "claims").glob("*.json"))
    if not claim_files:
        sys.exit(f"check_claims: no claim files in {run_dir / 'claims'}")
    pages = load_pages(run_dir) if (run_dir / "pages").is_dir() else {}
    title = f"# Checked claims\n\nRun: {run_dir} · {len(claim_files)} workers · {len(list((run_dir / 'pages').glob('*.txt')))} pages read\n"
    sections, short_sections = [title], [title]
    malformed = []
    for path in claim_files:
        try:
            data = load_worker(path)
        except (json.JSONDecodeError, ValueError) as error:
            malformed.append(path.name)
            failure = f"## {path.stem}\n\nFAILED: malformed claim file: {error}\n"
            sections.append(failure)
            short_sections.append(failure)
            continue
        full, short = check_worker(path.stem, data, pages)
        sections.append(full)
        short_sections.append(short)
    (run_dir / "CHECKED.md").write_text("\n".join(sections))
    print("\n".join(short_sections))
    print(f"Full report with every claim and quote: {run_dir / 'CHECKED.md'}")
    if malformed:
        sys.exit(f"check_claims: malformed claim files: {', '.join(malformed)}")


if __name__ == "__main__":
    main()
