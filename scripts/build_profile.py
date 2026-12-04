"""Build the neofetch-style profile cards (dark_mode.svg, light_mode.svg).

Left column: ASCII rendering of assets/avatar.jpg. Right column: profile info
plus live GitHub stats. Stats come from GITHUB_TOKEN (CI) or the local gh CLI.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
LOGIN = "ErayKulkizaga"
RAMP = " .:-=+*#%@"  # light -> dense
ASCII_COLS = 46
INFO_WIDTH = 60  # characters per info line
CHAR_W, LINE_H, FONT = 9.6, 20, 16

THEMES = {
    "dark": {"bg": "#161b22", "text": "#c9d1d9", "key": "#ffa657", "value": "#a5d6ff", "dots": "#616e7f"},
    "light": {"bg": "#f6f8fa", "text": "#24292f", "key": "#953800", "value": "#0a3069", "dots": "#c2cfde"},
}

INFO: list[tuple[str, str] | str | None] = [
    "eray@github",
    ("OS", "Windows 11"),
    ("Role", "AI Engineer"),
    ("Focus", "Agentic AI, Reliable LLM Systems, Applied ML"),
    ("Education", "B.Sc. Software Engineering, EMU (2026)"),
    ("Award", "Outstanding Graduation Project"),
    ("IDE", "Claude Code, OpenAI Codex"),
    None,
    ("Languages.Programming", "Python, SQL, TypeScript"),
    ("Languages.Real", "Turkish, English"),
    ("Stack", "FastAPI, PostgreSQL, LangGraph, LightGBM"),
    "Projects",
    ("SignTurk", "Turkish Sign Language translator"),
    ("CottonLensAI", "USDA cotton forecast research"),
    ("QueryPilot", "Evidence-first PostgreSQL assistant"),
    ("TriageLedger", "Ledger, fraud/AML and LLM copilot"),
    "Contact",
    ("Website", "eraykulkizaga.com"),
    ("LinkedIn", "in/eraykulkizaga"),
    "GitHub Stats",
    ("Repos", "{repos}"),
    ("Contributions", "{contributions}"),
    ("Pull Requests", "{prs}"),
    ("Lines of Code", "{loc}"),
]


def image_to_ascii(path: Path, cols: int = ASCII_COLS) -> list[str]:
    img = ImageOps.autocontrast(Image.open(path).convert("L"), cutoff=1)
    bbox = ImageOps.invert(img).point([255 if v > 24 else 0 for v in range(256)]).getbbox()
    if bbox:  # crop the white margin so the portrait fills the column
        img = img.crop(bbox)
    rows = max(1, round(img.height / img.width * cols * 0.5))  # glyphs are ~2x taller than wide
    img = img.resize((cols, rows), Image.Resampling.LANCZOS)
    px: list[int] = list(img.tobytes())  # mode "L": one byte per pixel, row-major
    out = []
    for y in range(rows):
        line = "".join(RAMP[(255 - px[y * cols + x]) * (len(RAMP) - 1) // 255] for x in range(cols))
        out.append(line.rstrip())
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return out


YEAR_QUERY = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
contributionsCollection(from:$from,to:$to){contributionCalendar{totalContributions}}}}"""

# Public data only, so local (gh) and CI (GITHUB_TOKEN) runs report the same numbers.
STATIC_QUERY = """query($login:String!,$prs:String!,$merged:String!){
user(login:$login){
  repositories(ownerAffiliations:OWNER,privacy:PUBLIC,first:100){totalCount nodes{nameWithOwner}}
  repositoriesContributedTo(includeUserRepositories:true,privacy:PUBLIC,contributionTypes:[COMMIT,PULL_REQUEST],first:100){
    nodes{nameWithOwner}}}
prs:search(query:$prs,type:ISSUE,first:1){issueCount}
merged:search(query:$merged,type:ISSUE,first:1){issueCount}}"""


def api(path: str, payload: dict | None = None) -> object:
    """GET a REST path, or POST a GraphQL payload when given; returns parsed JSON."""
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req = urllib.request.Request(
            f"https://api.github.com/{path}",
            data=json.dumps(payload).encode() if payload else None,
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
    else:
        args = ["gh", "api", path]
        if payload:
            args += ["-f", f"query={payload['query']}"]
            for k, v in payload["variables"].items():
                args += ["-F", f"{k}={v}"]
        body = subprocess.run(args, check=True, capture_output=True).stdout
    return json.loads(body) if body.strip() else {}


def graphql(query: str, variables: dict[str, str]) -> dict:
    data = api("graphql", {"query": query, "variables": variables})
    assert isinstance(data, dict)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    return data["data"]


def lines_changed(repo: str) -> tuple[int, int]:
    """Lines added/deleted by LOGIN in repo (all file types), from GitHub's contributor stats."""
    for _ in range(10):
        stats = api(f"repos/{repo}/stats/contributors")
        if isinstance(stats, list):  # GitHub answers 202 with an empty body while it computes
            weeks = [w for c in stats if (c.get("author") or {}).get("login") == LOGIN for w in c["weeks"]]
            return sum(w["a"] for w in weeks), sum(w["d"] for w in weeks)
        time.sleep(5)
    raise RuntimeError(f"contributor stats not ready for {repo}")


def fetch_stats() -> dict[str, str]:
    now = datetime.now(UTC)
    contributions = 0  # same total as the public contribution graph
    for year in range(2025, now.year + 1):  # account created 2025; API caps each window at one year
        start = datetime(year, 1, 1, tzinfo=UTC)
        end = min(datetime(year + 1, 1, 1, tzinfo=UTC), now)
        user = graphql(YEAR_QUERY, {"login": LOGIN, "from": start.isoformat(), "to": end.isoformat()})["user"]
        contributions += user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    base = f"author:{LOGIN} is:pr is:public"
    data = graphql(STATIC_QUERY, {"login": LOGIN, "prs": base, "merged": base + " is:merged"})
    user = data["user"]
    repos = {n["nameWithOwner"] for n in user["repositories"]["nodes"] + user["repositoriesContributedTo"]["nodes"]}
    added = deleted = 0
    for repo in sorted(repos):
        a, d = lines_changed(repo)
        added, deleted = added + a, deleted + d
    return {
        "repos": f"{user['repositories']['totalCount']:,}",
        "contributions": f"{contributions:,}",
        "prs": f"{data['prs']['issueCount']:,} ({data['merged']['issueCount']:,} merged)",
        "loc": f"{added - deleted:,} ({added:,}++, {deleted:,}--)",
    }


def info_line(key: str, value: str, t: dict[str, str]) -> str:
    dots = "." * max(2, INFO_WIDTH - len(key) - len(value) - 3)
    return (
        f'<tspan fill="{t["key"]}">{escape(key)}</tspan>:'
        f'<tspan fill="{t["dots"]}"> {dots} </tspan>'
        f'<tspan fill="{t["value"]}">{escape(value)}</tspan>'
    )


def header_line(title: str, t: dict[str, str]) -> str:
    rule = "—" * max(2, INFO_WIDTH - len(title) - 3)
    return f'<tspan fill="{t["dots"]}">— </tspan><tspan fill="{t["key"]}">{escape(title)}</tspan><tspan fill="{t["dots"]}"> {rule}</tspan>'


def render_svg(art: list[str], stats: dict[str, str], theme: str) -> str:
    t = THEMES[theme]
    info_x = 30 + (ASCII_COLS + 3) * CHAR_W
    width = round(info_x + INFO_WIDTH * CHAR_W + 30)
    rows = max(len(art), len(INFO))
    height = 30 + rows * LINE_H + 20
    art_top = 30 + (rows - len(art)) * LINE_H // 2
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" font-family="ui-monospace,SFMono-Regular,Consolas,\'Liberation Mono\',monospace" '
            f'viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-size="{FONT}px" role="img" aria-label="Eray Kulkizaga profile card">'
        ),
        "<style>text, tspan { white-space: pre; }</style>",
        f'<rect width="{width}" height="{height}" fill="{t["bg"]}" rx="15"/>',
        f'<text x="30" y="{art_top}" fill="{t["text"]}">',
    ]
    parts += [f'<tspan x="30" dy="{LINE_H}">{escape(line)}</tspan>' for line in art]
    parts.append(f'</text><text x="{info_x}" y="30" fill="{t["text"]}">')
    for i, item in enumerate(INFO):
        if item is None:
            body = ""
        elif isinstance(item, str):
            body = header_line(item, t) if i else f'<tspan fill="{t["key"]}">{escape(item)}</tspan>'
        else:
            body = info_line(item[0], item[1].format(**stats), t)
        parts.append(f'<tspan x="{info_x}" dy="{LINE_H}">{body}</tspan>')
    parts.append("</text></svg>")
    # no newlines between tspans: with white-space: pre, Firefox renders them as extra line breaks
    return "".join(parts) + "\n"


def main() -> int:
    art = image_to_ascii(ROOT / "assets" / "avatar.jpg")
    stats = fetch_stats()
    for theme in THEMES:
        (ROOT / f"{theme}_mode.svg").write_text(render_svg(art, stats, theme), encoding="utf-8")
    print("built", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
