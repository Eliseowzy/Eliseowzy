#!/usr/bin/env python3
"""Regenerate the "Upstream" section of README.md from live GitHub data.

Counts merged / open PRs authored by USER in each upstream repo and shows the
most recently merged one, so the profile never carries stale numbers.
Runs daily in GitHub Actions; can also be run locally (GITHUB_TOKEN optional).
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

USER = "Eliseowzy"
README = Path(__file__).resolve().parent.parent / "README.md"
START, END = "<!-- upstream:start -->", "<!-- upstream:end -->"

UPSTREAMS = [
    {
        "repo": "hermeshai/hermesh",
        "name": "hermesh",
        "what": "E2E-encrypted messaging & task delegation between AI agents",
        "focus": "agent runtime / ACP, remote browser control, desktop & iOS",
    },
    {
        "repo": "openooxml/betteroffice",
        "name": "betteroffice",
        "what": "native OOXML engines in Rust (DOCX / XLSX / PPTX → WASM)",
        "focus": "OMML math layout, CJK typography, DOCX layout fidelity",
    },
    {
        "repo": "ironcalc/IronCalc",
        "name": "IronCalc",
        "what": "spreadsheet engine in Rust",
        "focus": "formula functions",
    },
]


def search(query: str) -> dict:
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": query, "per_page": 100}
    )
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def md_escape(text: str) -> str:
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)


def pr_link(repo: str, state: str) -> str:
    q = urllib.parse.quote_plus(f"is:pr author:{USER} is:{state}")
    return f"https://github.com/{repo}/pulls?q={q}"


def render_entry(u: dict) -> str:
    repo = u["repo"]
    merged = search(f"is:pr author:{USER} repo:{repo} is:merged")
    opened = search(f"is:pr author:{USER} repo:{repo} is:open")
    n_merged, n_open = merged["total_count"], opened["total_count"]

    stats = []
    if n_merged:
        stats.append(f"[{n_merged} merged PR{'s' if n_merged != 1 else ''}]({pr_link(repo, 'merged')})")
    if n_open:
        stats.append(f"[{n_open} open]({pr_link(repo, 'open')})")

    lines = [
        f"- **[{u['name']}](https://github.com/{repo})** — {u['what']} · {' · '.join(stats)}  ",
        f"  {u['focus']}",
    ]
    items = [i for i in merged["items"] if i.get("pull_request", {}).get("merged_at")]
    if items:
        latest = max(items, key=lambda i: i["pull_request"]["merged_at"])
        day = latest["pull_request"]["merged_at"][:10]
        lines[-1] += "  "
        lines.append(
            f"  <sub>Latest: [#{latest['number']} {md_escape(latest['title'])}]({latest['html_url']}) · {day}</sub>"
        )
    return "\n".join(lines)


def main() -> int:
    block = "\n".join(render_entry(u) for u in UPSTREAMS)
    text = README.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        print("markers not found in README.md", file=sys.stderr)
        return 1
    new = pattern.sub(lambda _: f"{START}\n{block}\n{END}", text)
    if new != text:
        README.write_text(new, encoding="utf-8")
        print("README.md updated")
    else:
        print("README.md unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
