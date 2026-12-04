#!/usr/bin/env python3
"""Regenerate the auto-managed sections of README.md from live GitHub data.

- Upstream: live star badge of each upstream repo, merged / open PRs authored by USER,
  and the most recently merged PR.
- Building: own projects; a live star badge appears once a repo reaches MIN_OWN_STARS so
  the profile never displays a row of zeros.

Runs hourly in GitHub Actions; can also be run locally (GITHUB_TOKEN optional).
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
MIN_OWN_STARS = 10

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

# Each entry: title markdown, list of repos whose stars are summed, description.
BUILDING = [
    {
        "title": f"**[subo](https://github.com/{USER}/subo)**",
        "repos": [f"{USER}/subo"],
        "desc": "素帛, a LaTeX editor that works out of the box",
    },
    {
        "title": f"**[docx-eval-public](https://github.com/{USER}/docx-eval-public)**",
        "repos": [f"{USER}/docx-eval-public"],
        "desc": "offline eval suite for DOCX engines & AI document editing, benchmarked against Microsoft Word",
    },
    {
        "title": f"**[bolt](https://github.com/{USER}/bolt)**",
        "repos": [f"{USER}/bolt"],
        "desc": "lightweight agent runtime: tool calling, async tasks, MCP, Feishu / WeCom channels",
    },
    {
        "title": "**MCP servers**",
        "repos": [
            f"{USER}/cnbs-mcp-server",
            f"{USER}/tencent-careers-mcp-server",
            f"{USER}/alibaba-careers-mcp-server",
            f"{USER}/bytedance-careers-mcp-server",
        ],
        "desc": (
            f"[cnbs](https://github.com/{USER}/cnbs-mcp-server) (China NBS + global macro data) · careers: "
            f"[Tencent](https://github.com/{USER}/tencent-careers-mcp-server) / "
            f"[Alibaba](https://github.com/{USER}/alibaba-careers-mcp-server) / "
            f"[ByteDance](https://github.com/{USER}/bytedance-careers-mcp-server)"
        ),
    },
]


def api(path: str, params: dict | None = None) -> dict:
    url = "https://api.github.com/" + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def search(query: str) -> dict:
    return api("search/issues", {"q": query, "per_page": 100})


def stars(repo: str) -> int:
    return api(f"repos/{repo}")["stargazers_count"]


def star_badge(repo: str) -> str:
    """Live shields.io badge: rendered on view, so the count stays current."""
    img = (
        f"https://img.shields.io/github/stars/{repo}"
        "?style=flat-square&logo=github&label=stars&labelColor=24292f&color=24292f"
    )
    return f'<a href="https://github.com/{repo}/stargazers"><img src="{img}" alt="stars" align="absmiddle"></a>'


def md_escape(text: str) -> str:
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)


def pr_link(repo: str, state: str) -> str:
    q = urllib.parse.quote_plus(f"is:pr author:{USER} is:{state}")
    return f"https://github.com/{repo}/pulls?q={q}"


def render_upstream(u: dict) -> str:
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
        f"- **[{u['name']}](https://github.com/{repo})** {star_badge(repo)} — {u['what']} · {' · '.join(stats)}  ",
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


def render_building(b: dict) -> str:
    # Own repos: show a live badge per repo once it reaches MIN_OWN_STARS.
    badge = "".join(f" {star_badge(r)}" for r in b["repos"] if stars(r) >= MIN_OWN_STARS)
    return f"- {b['title']}{badge} — {b['desc']}"


def replace_block(text: str, name: str, block: str) -> str:
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit(f"markers for '{name}' not found in README.md")
    return pattern.sub(lambda _: f"{start}\n{block}\n{end}", text)


def main() -> int:
    text = README.read_text(encoding="utf-8")
    new = replace_block(text, "upstream", "\n".join(render_upstream(u) for u in UPSTREAMS))
    new = replace_block(new, "building", "\n".join(render_building(b) for b in BUILDING))
    if new != text:
        README.write_text(new, encoding="utf-8")
        print("README.md updated")
    else:
        print("README.md unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
