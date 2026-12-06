#!/usr/bin/env python3
"""Builds every image on the masterputra169 profile README.

Runs every 15 minutes in GitHub Actions (.github/workflows/build.yml) and writes into --out:
  header-{dark,light}[-narrow].svg       live BTC/USD 15m panel (Coinbase -> Kraken -> cache)
  stats-{dark,light}[-narrow].svg        GitHub activity card (GraphQL -> cache)
  card-*-{dark,light}[-narrow].svg       5 flagship project cards
  experience-{dark,light}[-narrow].svg   Milestones, hackathons & certificates
  stack-, footer-                        static sections
  connect-*-{dark,light}.svg             48px-tall link buttons
  badge-forks.svg                        20px flat-square total forks badge

Every section image comes in two layouts: WIDE (960 units) for viewports >=1012px and
NARROW (480 units) for anything smaller; README.md picks one with <source media>.
Design direction and rationale live in DESIGN.md and design-system/masterputra-github-profile/MASTER.md.
  data/btc.json, data/stats.json         last good data, reused when an API fails

Fonts (IBM Plex Sans + JetBrains Mono) are pulled from Google Fonts, subset to the exact
characters each SVG uses, and embedded as base64 WOFF2, so text renders identically on
every OS. Without network the SVGs fall back to the system font stack.

Local preview:  python3 scripts/build.py --out dist --mock
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import io
import json
import logging
import os
import random
import re
import sys
import urllib.request
from pathlib import Path

USER = "masterputra169"
REPO = f"{USER}/{USER}"
CACHE_BASE = f"https://raw.githubusercontent.com/{REPO}/output/data"
WIB = dt.timezone(dt.timedelta(hours=7))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# Repos to leave out of the language breakdown (comma-separated names), e.g. copies of other people's code.
EXCLUDE_REPOS = {r.strip() for r in os.environ.get("EXCLUDE_REPOS", "").split(",") if r.strip()}

# ── themes ───────────────────────────────────────────────────────────────────
logging.getLogger("fontTools").setLevel(logging.ERROR)

THEMES = {
    # Unified masterputra.tech Obsidian & Warm Paper base with a single Signal Orange focal accent.
    # Every text color clears WCAG AA (>=4.5:1) against bg1, bg2, panel, chip, and GitHub page backgrounds.
    "dark": dict(
        bg1="#07080a", bg2="#0d0e11", panel="#0d0e11", chip="#14161b",
        line="#24252a", line2="#33343a",
        muted="#96948c", dim="#3f4048", text="#c9c7bf", bright="#ecebe3",
        accent="#ff6a1f", accent_text="#ff7a36", amber="#f5b83d",
        mint="#22c55e", mint_text="#4ade80", rose="#ef4444", rose_text="#f87171",
        n1="#71717a", n2="#3f3f46", panel_op=0.96,
    ),
    "light": dict(
        bg1="#ffffff", bg2="#f7f6f2", panel="#ffffff", chip="#f4f3ee",
        line="#e2e0d8", line2="#cfccc2",
        muted="#595b63", dim="#a1a1aa", text="#34363d", bright="#111215",
        accent="#c2410c", accent_text="#c2410c", amber="#b45309",
        mint="#16a34a", mint_text="#146c36", rose="#dc2626", rose_text="#b91c1c",
        n1="#71717a", n2="#d4d4d8", panel_op=1.0,
    ),
}
SANS = "MPSans,'IBM Plex Sans','Inter','Segoe UI',-apple-system,BlinkMacSystemFont,'Helvetica Neue',Arial,sans-serif"
MONO = "MPMono,'JetBrains Mono','SFMono-Regular',ui-monospace,Menlo,Consolas,monospace"


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def log(*a):
    print("[build]", *a, file=sys.stderr)


def http(url: str, headers: dict | None = None, data: bytes | None = None, timeout=20) -> bytes:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ── fonts ────────────────────────────────────────────────────────────────────
class Fonts:
    """Downloads IBM Plex Sans + JetBrains Mono once, subsets per SVG, measures text."""

    GOOGLE = (
        "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700"
        "&family=JetBrains+Mono:wght@400;500;700&display=swap"
    )
    LOCAL = {  # fallback metrics (and optional embedding) when Google Fonts is unreachable
        "sans": [
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
        ],
    }

    def __init__(self, offline: bool, local: bool = False):
        self.faces: list[dict] = []  # {family, weights:(lo,hi), variable:bool, data:bytes}
        self.metric_font = None
        try:
            import brotli  # noqa: F401  (needed for woff2)
            self.flavor = "woff2"
        except ImportError:
            self.flavor = "woff"
        if not offline:
            try:
                self._google()
            except Exception as e:  # noqa: BLE001
                log("google fonts unavailable:", e)
        if local and not self.faces:
            self._local()
        self._init_metrics()
        log(f"fonts: {len(self.faces)} faces, flavor={self.flavor}")

    def _google(self):
        css = http(self.GOOGLE).decode()
        blocks = re.findall(r"/\*\s*latin\s*\*/\s*@font-face\s*{([^}]*)}", css)
        by_url: dict[tuple[str, str], list[int]] = {}
        for b in blocks:
            fam = re.search(r"font-family:\s*'([^']+)'", b).group(1)
            w_raw = re.search(r"font-weight:\s*([^;]+)", b).group(1).strip()
            ws = [int(x) for x in re.findall(r"\d+", w_raw)]
            url = re.search(r"url\(([^)]+)\)", b).group(1)
            by_url.setdefault((fam, url), []).extend(ws)
        for (fam, url), ws in by_url.items():
            self.faces.append(
                dict(
                    family="MPSans" if fam == "IBM Plex Sans" else "MPMono",
                    weights=(min(ws), max(ws) if len(set(ws)) > 1 else min(ws)),
                    variable=len(set(ws)) > 1,
                    data=http(url),
                )
            )

    def _local(self):
        """Test path: embed locally installed fonts (Liberation/DejaVu stand-in)."""
        candidates = [
            ("MPSans", 400, "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
            ("MPSans", 700, "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            ("MPMono", 400, "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
            ("MPMono", 700, "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        ]
        for fam, w, p in candidates:
            fp = Path(p)
            if fp.exists():
                self.faces.append(dict(family=fam, weights=(w, w), variable=False, data=fp.read_bytes()))

    def _init_metrics(self):
        from fontTools.ttLib import TTFont

        for f in self.faces:
            if f["family"] == "MPSans":
                try:
                    self.metric_font = TTFont(io.BytesIO(f["data"]))
                    return
                except Exception as e:  # noqa: BLE001
                    log("metric font from google failed:", e)
        for p in self.LOCAL["sans"]:
            if os.path.exists(p):
                self.metric_font = TTFont(p)
                return

    def width(self, text: str, size: float, mono=False, weight=500) -> float:
        if mono:
            return len(text) * 0.6 * size
        f = self.metric_font
        if f is None:
            return len(text) * 0.56 * size
        cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
        w = sum(hmtx[cmap.get(ord(ch), cmap.get(32))][0] if cmap.get(ord(ch)) else upm * 0.52 for ch in text)
        bold = 1 + max(0, weight - 500) / 2600
        return w / upm * size * bold

    def css(self, chars: str) -> str:
        if not self.faces:
            return ""
        from fontTools import subset

        out = []
        text = "".join(sorted(set(chars + " ")))
        for f in self.faces:
            opts = subset.Options()
            opts.flavor = self.flavor
            opts.layout_features = ["kern", "liga", "calt", "tnum", "case"]
            opts.name_IDs = []
            opts.notdef_outline = False
            fnt = subset.load_font(io.BytesIO(f["data"]), opts)
            sub = subset.Subsetter(opts)
            sub.populate(text=text)
            sub.subset(fnt)
            buf = io.BytesIO()
            subset.save_font(fnt, buf, opts)
            b64 = base64.b64encode(buf.getvalue()).decode()
            lo, hi = f["weights"]
            weight = f"{lo} {hi}" if f["variable"] else str(lo)
            out.append(
                f"@font-face{{font-family:{f['family']};font-weight:{weight};"
                f"src:url(data:font/{self.flavor};base64,{b64}) format('{self.flavor}')}}"
            )
        return "".join(out)


FONTS: Fonts  # set in main()


def svg_doc(w: float, h: float, label: str, body: str, style: str = "", defs: str = "") -> str:
    """Wraps body in an <svg>, embedding only the glyphs that appear in its text."""
    w, h = round(w), round(h)
    texts = re.findall(r">([^<>]+)<", body)
    chars = html.unescape("".join(texts))
    font_css = FONTS.css(chars)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{esc(label)}"><title>{esc(label)}</title>'
        f"<defs>{defs}</defs><style>{font_css}.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{style}"
        f"</style>{body}</svg>\n"
    )


# ── layout primitives ────────────────────────────────────────────────────────
WIDE, NARROW = 960, 480
LABEL, BODY = 19, 22


def pad_of(W):
    return 28 if W == NARROW else 40


def tw(text, size, weight=500, mono=False):
    return FONTS.width(text, size, mono, weight)


def wrap(text, size, maxw, weight=400, sep=" ", mono=False):
    """Greedy word wrap using real font metrics."""
    lines, cur = [], ""
    for word in text.split(sep):
        cand = f"{cur}{sep}{word}" if cur else word
        if cur and tw(cand, size, weight, mono=mono) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    return lines + ([cur] if cur else [])


def lines_svg(lines, x, y, size, lh, fill, cls="s", weight=None, anchor=None):
    spans = "".join(f'<tspan x="{x:.0f}" dy="{0 if i == 0 else lh}">{esc(s)}</tspan>' for i, s in enumerate(lines))
    fw = f' font-weight="{weight}"' if weight else ""
    an = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:.0f}" y="{y:.0f}" class="{cls}" font-size="{size}"{fw}{an} fill="{fill}">{spans}</text>'


def chips(t, items, x0, y0, maxw, size=LABEL, h=38, gap=10):
    """Flows chips left to right and wraps them inside maxw. Returns (svg, bottom_y)."""
    out, x, y = [], x0, y0
    for s in items:
        w = round(tw(s, size, 500) + 28)
        if x > x0 and x + w > x0 + maxw:
            x, y = x0, y + h + gap
        out.append(
            f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="7" fill="{t["chip"]}" stroke="{t["line"]}"/>'
            f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + size * .36:.1f}" text-anchor="middle" class="s" font-size="{size}" '
            f'font-weight="500" fill="{t["text"]}">{esc(s)}</text>'
        )
        x += w + gap
    return "".join(out), y + h


def live_badge(t, right_x, y):
    """Marks a project whose site is deployed. Static dot: the state is real, so it needs no animation."""
    w = round(tw("Live", LABEL, 600) + 46)
    x = right_x - w
    return (
        f'<g transform="translate({x} {y})"><rect width="{w}" height="38" rx="7" fill="{t["mint"]}" fill-opacity=".1" '
        f'stroke="{t["mint"]}" stroke-opacity=".45"/><circle cx="17" cy="19" r="4.5" fill="{t["mint"]}"/>'
        f'<text x="30" y="{19 + LABEL * .36:.1f}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["mint_text"]}">Live</text></g>',
        x,
    )


def release_badge(t, right_x, y, text):
    """Neutral mono version badge for native desktop releases (not deployed web portals)."""
    w = round(tw(text, LABEL, 500, mono=True) + 26)
    x = right_x - w
    return (
        f'<g transform="translate({x} {y})"><rect width="{w}" height="38" rx="7" fill="{t["chip"]}" stroke="{t["line2"]}"/>'
        f'<text x="{w / 2:.1f}" y="{19 + LABEL * .36:.1f}" text-anchor="middle" class="m" font-size="{LABEL}" font-weight="500" fill="{t["text"]}">{esc(text)}</text></g>',
        x,
    )


def arrow(t, x, y):
    """Every project/CV card is a link; the arrow is the visual affordance that the image is clickable."""
    return (
        f'<g transform="translate({x:.0f} {y:.0f})"><rect width="38" height="38" rx="8" fill="{t["chip"]}" stroke="{t["line2"]}"/>'
        f'<path d="M14 24 L24 14 M15.5 14 H24 V22.5" fill="none" stroke="{t["text"]}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round"/></g>'
    )


def shell(t, W, H, rx=16):
    return f'<rect x=".75" y=".75" width="{W - 1.5:.1f}" height="{H - 1.5:.1f}" rx="{rx}" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>'


# ── data: BTC ────────────────────────────────────────────────────────────────
def fetch_btc() -> dict | None:
    """Last 24 x 15m BTC/USD candles as [t, o, h, l, c]."""
    try:
        rows = json.loads(http("https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=900"))
        rows = sorted(rows, key=lambda r: r[0])[-25:]  # [time, low, high, open, close, vol]
        return {"source": "COINBASE", "fetched": int(dt.datetime.now(dt.timezone.utc).timestamp()), "candles": [[r[0], r[3], r[2], r[1], r[4]] for r in rows]}
    except Exception as e:  # noqa: BLE001
        log("coinbase failed:", e)
    try:
        j = json.loads(http("https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=15"))
        key = next(k for k in j["result"] if k != "last")
        rows = j["result"][key][-25:]
        return {"source": "KRAKEN", "fetched": int(dt.datetime.now(dt.timezone.utc).timestamp()), "candles": [[int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])] for r in rows]}
    except Exception as e:  # noqa: BLE001
        log("kraken failed:", e)
    return None


def demo_btc() -> dict:
    rnd = random.Random(169)
    t0 = int(dt.datetime(2026, 12, 5, 8, tzinfo=dt.timezone.utc).timestamp())
    p, rows = 88500.0, []
    for i in range(25):
        o = p
        c = o + rnd.gauss(35, 130)
        rows.append([t0 + i * 900, o, max(o, c) + abs(rnd.gauss(0, 60)), min(o, c) - abs(rnd.gauss(0, 60)), c])
        p = c
    return {"source": "DEMO", "candles": rows}


# ── data: GitHub stats ───────────────────────────────────────────────────────
def gql(query: str, variables: dict) -> dict:
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok:
        raise RuntimeError("no GH_TOKEN")
    raw = http(
        "https://api.github.com/graphql",
        {"Authorization": f"bearer {tok}", "Content-Type": "application/json"},
        json.dumps({"query": query, "variables": variables}).encode(),
        timeout=40,
    )
    j = json.loads(raw)
    if j.get("errors"):
        raise RuntimeError(j["errors"])
    return j["data"]


def fetch_stats() -> dict | None:
    try:
        u = gql(
            """query($l:String!){user(login:$l){createdAt followers{totalCount}
          repositories(ownerAffiliations:OWNER,isFork:false,first:100,privacy:PUBLIC){totalCount nodes{name stargazerCount forkCount
            languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}""",
            {"l": USER},
        )["user"]
        created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
        now = dt.datetime.now(dt.timezone.utc)
        parts = []
        for y in range(created.year, now.year + 1):
            frm = max(created, dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc))
            to = min(now, dt.datetime(y, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
            parts.append(
                f'y{y}:contributionsCollection(from:"{frm.isoformat()}",to:"{to.isoformat()}")'
                "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}"
            )
        cal = gql("query($l:String!){user(login:$l){" + " ".join(parts) + "}}", {"l": USER})["user"]
        days = {}
        for v in cal.values():
            for w in v["contributionCalendar"]["weeks"]:
                for d in w["contributionDays"]:
                    days[d["date"]] = d["contributionCount"]
        langs: dict[str, int] = {}
        stars = 0
        forks = 0
        forked_repos = 0
        for r in u["repositories"]["nodes"]:
            stars += r["stargazerCount"]
            fc = r.get("forkCount", 0)
            forks += fc
            if fc > 0:
                forked_repos += 1
            if r["name"] in EXCLUDE_REPOS:
                continue
            for e in r["languages"]["edges"]:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        return {
            "created": u["createdAt"],
            "followers": u["followers"]["totalCount"],
            "repos": u["repositories"]["totalCount"],
            "stars": stars,
            "forks": forks,
            "forked_repos": forked_repos,
            "langs": langs,
            "days": dict(sorted(days.items())),
            "fetched": now.isoformat(),
        }
    except Exception as e:  # noqa: BLE001
        log("github stats failed:", e)
        return None


def mock_stats() -> dict:
    rnd = random.Random(7)
    start = dt.date(2025, 12, 6)
    days = {}
    for i in range(365):
        d = start + dt.timedelta(days=i)
        days[d.isoformat()] = 0 if rnd.random() < 0.4 else int(rnd.expovariate(0.22))
    for i in range(5):
        days[(dt.date(2026, 12, 5) - dt.timedelta(days=i)).isoformat()] = 4 + i
    return {
        "demo": True,
        "created": "2023-05-16T07:03:42Z",
        "followers": 6,
        "repos": 16,
        "stars": 8,
        "forks": 8,
        "forked_repos": 4,
        "langs": {"TypeScript": 5091556, "JavaScript": 3874090, "Rust": 1704094, "Python": 961245, "CSS": 159036},
        "days": days,
        "fetched": "2026-12-06T04:00:00+00:00",
    }


def cached(name: str) -> dict | None:
    try:
        return json.loads(http(f"{CACHE_BASE}/{name}"))
    except Exception as e:  # noqa: BLE001
        log(f"no cache for {name}:", e)
        return None


def streaks(days: dict[str, int]):
    ds = sorted(days)
    best = (0, None, None)
    run, run_start = 0, None
    for d in ds:
        if days[d] > 0:
            run_start = run_start or d
            run += 1
            if run > best[0]:
                best = (run, run_start, d)
        else:
            run, run_start = 0, None
    cur, end = 0, None
    idx = len(ds) - 1
    if idx >= 0 and days[ds[idx]] == 0:
        idx -= 1
    while idx >= 0 and days[ds[idx]] > 0:
        cur += 1
        end = end or ds[idx]
        idx -= 1
    cur_start = ds[idx + 1] if cur else None
    return (cur, cur_start, end), best


def fmt_day(s):
    return dt.date.fromisoformat(s).strftime("%b %-d") if s else "n/a"


# ── header ───────────────────────────────────────────────────────────────────
def header(t, btc, W):
    narrow = W == NARROW
    pad = pad_of(W) if narrow else 44
    col = W - 2 * pad if narrow else 448

    # Ledger eyebrow
    y = pad + 18
    left = [
        f'<rect x="{pad}" y="{y - 11}" width="8" height="8" rx="2" fill="{t["accent"]}"/>',
        f'<text x="{pad + 16}" y="{y}" class="m" font-size="{LABEL}" font-weight="500" fill="{t["muted"]}">BLOCK #0 · INDONESIA · BUILDER ARC</text>',
    ]

    # Display name with single Signal Orange period
    name_fs = 58 if narrow else 68
    while tw("MasterPutra.", name_fs, 700) - 10 * name_fs * 0.035 > col:
        name_fs -= 2
    y += 28 + name_fs * 0.78
    left.append(
        f'<text x="{pad - 2}" y="{y:.0f}" class="s" font-size="{name_fs}" font-weight="700" '
        f'letter-spacing="{-name_fs * 0.035:.1f}" fill="{t["bright"]}">MasterPutra<tspan fill="{t["accent"]}">.</tspan></text>'
    )

    # Full name & role line
    y += 38
    full_name = wrap("Timotius Kusuma Wardana Putra", 20, col, 500)
    left.append(lines_svg(full_name, pad, y, 20, 27, t["muted"], weight=500))
    y += 27 * (len(full_name) - 1) + 32

    roles = wrap("Web3 · Quant ML · Pure Rust", 24, col, 600, sep=" · ")
    left.append(lines_svg(roles, pad, y, 24, 32, t["bright"], weight=600))
    y += 32 * (len(roles) - 1) + 34

    tagline = wrap("I used to trade the market. Now I build for it.", BODY, col)
    left.append(lines_svg(tagline, pad, y, BODY, 30, t["text"]))
    y += 30 * (len(tagline) - 1) + 24

    ch, left_bottom = chips(t, ["Polymarket ML", "Solana · EVM", "Pure Rust", "AI & MCP"], pad, y, col)
    left.append(ch)

    # Current status footer inside left column
    sy = left_bottom + 26
    status_lines = wrap("Indonesia · Open-source Web3, Quant & Rust", LABEL, col - 18, 500)
    left.append(f'<circle cx="{pad + 5}" cy="{sy - 6}" r="4.5" fill="{t["mint"]}"/>')
    left.append(lines_svg(status_lines, pad + 18, sy, LABEL, 25, t["muted"], weight=500))
    left_bottom = sy + 25 * (len(status_lines) - 1) + 6

    # BTC/USD 15m terminal panel
    ph = 344
    if narrow:
        px, py, pw = pad, left_bottom + 28, W - 2 * pad
        H = py + ph + pad
    else:
        px, py, pw = 520, 44, W - 44 - 520
        H = max(py + ph + 44, left_bottom + 44)
        py = (H - ph) / 2
    ix, iw = px + 24, pw - 48
    c = btc["candles"][-24:]
    lo_all, hi_all = min(r[3] for r in c), max(r[2] for r in c)
    rng = (hi_all - lo_all) * 0.06 or 1
    lo_all, hi_all = lo_all - rng, hi_all + rng
    top, bot = py + 114, py + 252
    yv = lambda v: bot - (v - lo_all) / (hi_all - lo_all) * (bot - top)  # noqa: E731
    step = iw / len(c)
    bw = step * 0.56
    cds, pts, ema = [], [], c[0][4]
    for i, (_, o, h, l, cl) in enumerate(c):
        cx = ix + i * step + step / 2
        bullish = cl >= o
        col_ = t["mint"] if bullish else t["rose"]
        bt, bb = yv(max(o, cl)), yv(min(o, cl))
        rect_h = max(bb - bt, 2.0)
        # Accessible candlesticks: hollow bullish body + solid filled bearish body (charts.csv)
        body_fill = t["panel"] if bullish else col_
        cds.append(
            f'<line x1="{cx:.1f}" y1="{yv(h):.1f}" x2="{cx:.1f}" y2="{yv(l):.1f}" stroke="{col_}" stroke-width="1.5"/>'
            f'<rect x="{cx - bw / 2:.1f}" y="{bt:.1f}" width="{bw:.1f}" height="{rect_h:.1f}" rx="1.5" '
            f'fill="{body_fill}" stroke="{col_}" stroke-width="1.5"/>'
        )
        ema += (cl - ema) * (2 / 10)
        pts.append((cx, yv(ema)))
    path = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in pts)
    ex, ey = pts[-1]
    last, first = c[-1][4], c[0][1]
    chg = (last / first - 1) * 100
    chg_col = t["mint_text"] if chg >= 0 else t["rose_text"]
    chg_arrow = "▲" if chg >= 0 else "▼"
    ts = dt.datetime.fromtimestamp(btc.get("fetched", c[-1][0] + 900), dt.timezone.utc).astimezone(WIB)
    live = btc["source"] != "DEMO"
    status = f"{btc['source'].title()} · {ts:%H:%M} WIB" if live else "Demo data, live feed unavailable"

    axis = []
    for k, anchor in ((0, "start"), (8, "middle"), (16, "middle"), (len(c) - 1, "end")):
        lbl = dt.datetime.fromtimestamp(c[k][0], dt.timezone.utc).astimezone(WIB).strftime("%H:%M")
        ax = ix if anchor == "start" else ix + iw if anchor == "end" else ix + k * step + step / 2
        axis.append(f'<text x="{ax:.1f}" y="{bot + 30:.0f}" text-anchor="{anchor}" class="m" font-size="{LABEL}" fill="{t["muted"]}">{lbl}</text>')

    price = f"${last:,.0f}"
    grid = "".join(f'<line x1="{ix:.0f}" y1="{gy:.0f}" x2="{ix + iw:.0f}" y2="{gy:.0f}"/>' for gy in (top, (top + bot) / 2, bot))
    panel = f"""
<rect x="{px}" y="{py:.0f}" width="{pw}" height="{ph}" rx="12" fill="{t['bg2'] if t['panel'] == '#ffffff' else t['panel']}" fill-opacity="{t['panel_op']}" stroke="{t['line2']}"/>
<text x="{ix}" y="{py + 38:.0f}" class="m" font-size="{LABEL}" fill="{t['muted']}"><tspan fill="{t['bright']}" font-weight="700">BTC/USD</tspan> · 15m</text>
<text x="{ix + iw}" y="{py + 38:.0f}" text-anchor="end" class="m" font-size="{LABEL}" fill="{t['muted']}"><tspan fill="{t['accent']}">━</tspan> EMA 9</text>
<text x="{ix - 1}" y="{py + 86:.0f}" class="s" font-size="34" font-weight="700" letter-spacing="-.6" fill="{t['bright']}" style="font-variant-numeric:tabular-nums">{price}</text>
<text x="{ix + tw(price, 34, 700) + 12:.1f}" y="{py + 85:.0f}" class="m" font-size="{LABEL}" font-weight="700" fill="{chg_col}">{chg_arrow} {'+' if chg >= 0 else ''}{chg:.2f}%<tspan fill="{t['muted']}" font-weight="400"> 6h</tspan></text>
<g stroke="{t['line']}" stroke-dasharray="3 6">{grid}</g>
<path d="{path} L{ex:.1f} {bot:.0f} L{pts[0][0]:.1f} {bot:.0f} Z" fill="url(#ef)"/>
{''.join(cds)}
<path d="{path}" fill="none" stroke="{t['accent']}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="{ex:.1f}" cy="{ey:.1f}" r="4.5" fill="{t['accent']}"/>
{''.join(axis)}
<circle cx="{ix + 5}" cy="{py + ph - 28:.0f}" r="4.5" fill="{t['mint'] if live else t['muted']}"/>
<text x="{ix + 18}" y="{py + ph - 21:.0f}" class="m" font-size="{LABEL}" fill="{t['muted']}">{esc(status)}</text>"""
    defs = (
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["bg1"]}"/>'
        f'<stop offset="1" stop-color="{t["bg2"]}"/></linearGradient>'
        f'<linearGradient id="ef" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["accent"]}" stop-opacity=".16"/>'
        f'<stop offset="1" stop-color="{t["accent"]}" stop-opacity="0"/></linearGradient>'
    )
    body = (
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5:.1f}" rx="20" fill="url(#bg)" stroke="{t["line"]}" stroke-width="1.5"/>'
        + "".join(left)
        + panel
    )
    label = f"MasterPutra: Timotius Kusuma Wardana Putra, Web3, Quant ML & Pure Rust developer. BTC/USD {price} ({chg:+.2f}% over 6h)"
    return svg_doc(W, H, label, body, defs=defs)


# ── project cards ────────────────────────────────────────────────────────────
PIPELINE = [
    ("01", "6 WS Feeds", "20 Hz · 3-4 ms/poll"),
    ("02", "67-Feat ML", "XGB+LGBM · JEV v5"),
    ("03", "CLOB V2", "postOnly · 1M SIMD MC"),
]


def card_top(t, W, pad, index, kind, status=None, release=None):
    """Mono index + category on the left, optional Live/release badge + clickable arrow on the right."""
    ax = W - pad - 38
    if status:
        badge, right_bound = live_badge(t, ax - 10, pad - 4)
    elif release:
        badge, right_bound = release_badge(t, ax - 10, pad - 4, release)
    else:
        badge, right_bound = "", ax
    max_meta_w = right_bound - 14 - pad
    idx_w = tw(f"{index} · ", LABEL, 700, mono=True)
    kind_show = kind
    if idx_w + tw(kind_show, LABEL, 500) > max_meta_w and " · " in kind_show:
        kind_show = kind_show.split(" · ")[0]
    meta = (
        f'<text x="{pad}" y="{pad + 22}" class="m" font-size="{LABEL}" font-weight="700" fill="{t["accent_text"]}">{esc(index)}'
        f'<tspan class="s" font-weight="500" fill="{t["muted"]}"> · {esc(kind_show)}</tspan></text>'
    )
    return meta + badge + arrow(t, ax, pad - 4), pad + 22


def featured(t, p, W):
    """Polymarket BTC 15m: full-width flagship card with 3-stage system pipeline."""
    narrow = W == NARROW
    pad = pad_of(W)
    col = W - 2 * pad if narrow else 440
    top, y = card_top(t, W, pad, p["index"], p["kind"], p.get("status"), p.get("release"))

    tfs = 42
    while tw(p["title"], tfs, 700) - len(p["title"]) * tfs * 0.025 > col:
        tfs -= 2
    y += 58
    out = [
        top,
        f'<text x="{pad - 1}" y="{y}" class="s" font-size="{tfs}" font-weight="700" letter-spacing="-1.1" fill="{t["bright"]}">{esc(p["title"])}</text>',
    ]
    desc = wrap(p["desc"], BODY, col)
    y += 42
    out.append(lines_svg(desc, pad, y, BODY, 31, t["text"]))
    y += 31 * (len(desc) - 1) + 24
    tags, left_bottom = chips(t, p["tags"], pad, y, col)
    out.append(tags)

    if narrow:
        fx, fy, fw = pad, left_bottom + 34, col
    else:
        fx, fy, fw = 510, pad + 68, W - pad - 510
    rows = [f'<text x="{fx}" y="{fy}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["muted"]}">System pipeline</text>']
    ry = fy + 16
    for i, (num, name, sub) in enumerate(PIPELINE):
        rows.append(
            f'<g><rect x="{fx}" y="{ry}" width="{fw}" height="54" rx="10" fill="{t["chip"]}" stroke="{t["line"]}"/>'
            f'<text x="{fx + 16}" y="{ry + 33}" class="m" font-size="{LABEL}" font-weight="700" fill="{t["accent_text"]}">{esc(num)}</text>'
            f'<text x="{fx + 48}" y="{ry + 33}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["bright"]}">{esc(name)}</text>'
            f'<text x="{fx + fw - 16}" y="{ry + 33}" text-anchor="end" class="m" font-size="{LABEL}" fill="{t["muted"]}">{esc(sub)}</text></g>'
        )
        ry += 54
        if i < len(PIPELINE) - 1:
            cx, gy = fx + 24, ry + 12
            rows.append(
                f'<path d="M{cx - 6} {gy - 3} L{cx} {gy + 3} L{cx + 6} {gy - 3}" fill="none" stroke="{t["muted"]}" '
                f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            ry += 24
    out += rows
    H = max(left_bottom, ry) + pad
    return svg_doc(W, H, f'{p["title"]}: {p["desc"]}', shell(t, W, H) + "".join(out))


def card(t, p, W):
    pad = pad_of(W)
    inner = W - 2 * pad
    top, y = card_top(t, W, pad, p["index"], p["kind"], p.get("status"), p.get("release"))
    tfs = 34
    while tw(p["title"], tfs, 700) - len(p["title"]) * tfs * 0.02 > inner:
        tfs -= 2
    y += 50
    out = [
        top,
        f'<text x="{pad - 1}" y="{y}" class="s" font-size="{tfs}" font-weight="700" letter-spacing="-.8" fill="{t["bright"]}">{esc(p["title"])}</text>',
    ]
    desc = wrap(p["desc"], BODY, min(inner, 780))
    y += 38
    out.append(lines_svg(desc, pad, y, BODY, 31, t["text"]))
    y += 31 * (len(desc) - 1) + 24
    tags, bottom = chips(t, p["tags"], pad, y, inner)
    out.append(tags)
    H = bottom + pad
    return svg_doc(W, H, f'{p["title"]}: {p["desc"]}', shell(t, W, H) + "".join(out))


# ── experience & credentials ─────────────────────────────────────────────────
EXPERIENCE = [
    ("2025–Present", "Independent Quant & Rust Builder", "Polymarket ML bots, pure-Rust desktop apps & MCP", True),
    ("Jul–Aug 2026", "Indonesia Web3 Hackathon 2026", "Online workshops: Solidity, Web3, AI x Web3", False),
    ("Apr–May 2026", "Colosseum Frontier & Superteam ID", "Hackathon builder · DollarKilat Solana PWA", False),
    ("2022–Present", "Crypto Market & On-Chain Builder Arc", "Trader, alpha hunter & Solana/EVM LP", False),
]

CERTIFICATES = [
    ("Indonesia Web3 Hackathon 2026", "Binance Academy · BNB Chain · Coinvestasi · Jul–Aug 2026"),
    ("ASEAN Data Science Explorers 2026", "SAP Analytics Cloud · SAP & ASEAN Foundation · 2026"),
    ("Introduction to Cloud Computing", "IBM via Coursera · Apr 2026"),
    ("Supervised ML: Classification", "IBM via Coursera · Apr 2026"),
]


def experience_card(t, W):
    """BLOCK #5: two-column Milestones & Hackathons + Certificates card on WIDE; stacked on NARROW."""
    narrow = W == NARROW
    pad = pad_of(W)
    inner = W - 2 * pad
    top, y = card_top(t, W, pad, "BLOCK #5", "Experience & credentials")
    out = [top]
    col_start = y + 36

    # Left column: Milestones & Hackathons timeline
    lx = pad
    lw = inner if narrow else 420
    out.append(f'<text x="{lx}" y="{col_start}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["bright"]}">Milestones &amp; Hackathons</text>')
    ey = col_start + 30
    rail_x = lx + 7
    rail_top = ey - 10
    last_dot_y = rail_top

    item_nodes = []
    for period, org, note, is_now in EXPERIENCE:
        dot_y = ey - 6
        last_dot_y = dot_y
        dot_col = t["accent"] if is_now else t["line2"]
        per_col = t["accent_text"] if is_now else t["muted"]
        item_nodes.append(f'<circle cx="{rail_x}" cy="{dot_y}" r="5" fill="{dot_col}" stroke="{t["panel"]}" stroke-width="2"/>')
        item_nodes.append(f'<text x="{lx + 24}" y="{ey}" class="m" font-size="{LABEL}" font-weight="500" fill="{per_col}">{esc(period)}</text>')
        ey += 27
        org_lines = wrap(org, 21, lw - 24, 600)
        item_nodes.append(lines_svg(org_lines, lx + 24, ey, 21, 27, t["bright"], weight=600))
        ey += 27 * (len(org_lines) - 1) + 25
        note_lines = wrap(note, LABEL, lw - 24, 400)
        item_nodes.append(lines_svg(note_lines, lx + 24, ey, LABEL, 24, t["text"]))
        ey += 24 * (len(note_lines) - 1) + 24

    out.append(f'<line x1="{rail_x}" y1="{rail_top}" x2="{rail_x}" y2="{last_dot_y}" stroke="{t["line2"]}" stroke-width="1.5"/>')
    out.extend(item_nodes)
    left_bottom = ey - 12

    # Right column: Certificates
    if narrow:
        div_y = left_bottom + 14
        out.append(f'<line x1="{pad}" y1="{div_y}" x2="{W - pad}" y2="{div_y}" stroke="{t["line"]}" stroke-width="1.5"/>')
        rx_, cy, rw = pad, div_y + 38, inner
    else:
        rx_, cy, rw = 504, col_start, W - pad - 504
        out.append(f'<text x="{rx_}" y="{cy}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["bright"]}">Certificates</text>')
    if narrow:
        out.append(f'<text x="{rx_}" y="{cy}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["bright"]}">Certificates</text>')

    ry = cy + 16
    for title, meta in CERTIFICATES:
        t_lines = wrap(title, 20, rw - 32, 600)
        m_lines = wrap(meta, LABEL, rw - 32, 400)
        box_h = 16 + 26 * len(t_lines) + 24 * len(m_lines) + 12
        out.append(f'<rect x="{rx_}" y="{ry}" width="{rw}" height="{box_h}" rx="10" fill="{t["chip"]}" stroke="{t["line"]}"/>')
        ty = ry + 30
        out.append(lines_svg(t_lines, rx_ + 16, ty, 20, 26, t["bright"], weight=600))
        my = ty + 26 * (len(t_lines) - 1) + 25
        out.append(lines_svg(m_lines, rx_ + 16, my, LABEL, 24, t["muted"]))
        ry += box_h + 12
    right_bottom = ry - 12

    if not narrow:
        v_bot = max(left_bottom, right_bottom)
        out.append(f'<line x1="482" y1="{col_start - 14}" x2="482" y2="{v_bot}" stroke="{t["line"]}" stroke-width="1.5"/>')

    H = max(left_bottom, right_bottom) + pad
    alt = "Milestones and hackathons: Independent Quant and Rust Builder, Indonesia Web3 Hackathon 2026, Colosseum Frontier and Superteam ID, Crypto Market and On-Chain Builder Arc. Certificates: Indonesia Web3 Hackathon 2026, ASEAN Data Science Explorers 2026, IBM Cloud Computing, IBM Supervised ML Classification."
    return svg_doc(W, H, alt, shell(t, W, H) + "".join(out))


# ── stack ────────────────────────────────────────────────────────────────────
STACK = [
    ("Languages", ["TypeScript", "JavaScript", "Rust", "Python", "Solidity", "C", "SQL"]),
    ("Web · Native", ["React 19", "Next.js", "Node.js", "egui / eframe", "Tailwind", "Laravel", "Chrome Ext"]),
    ("Web3 · Markets", ["Solana", "EVM / Base", "Polymarket CLOB", "Chainlink", "Privy", "Kelly Sizing", "Monte Carlo"]),
    ("AI · ML", ["XGBoost", "LightGBM", "LSTM", "Platt Calibration", "MCP Servers", "RAG / Agents", "OpenRouter"]),
    ("Data · Infra", ["PostgreSQL", "SQLite", "Redis", "Supabase", "Docker", "Cloudflare", "Vercel", "VPS"]),
]


def stack(t, W):
    narrow = W == NARROW
    pad = pad_of(W)
    label_w = 0 if narrow else 176
    out, y = [], pad
    for label, items in STACK:
        lab = f'<text x="{pad}" y="{y + (LABEL if narrow else 19 + LABEL * .36):.0f}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["muted"]}">{esc(label)}</text>'
        if narrow:
            y += 32
        ch, bottom = chips(t, items, pad + label_w, y, W - 2 * pad - label_w)
        out.append(lab + ch)
        y = bottom + (26 if narrow else 14)
    H = y - (26 if narrow else 14) + pad
    alt = ". ".join(f"{l}: {', '.join(i)}" for l, i in STACK)
    return svg_doc(W, H, alt, shell(t, W, H) + "".join(out))


# ── stats ────────────────────────────────────────────────────────────────────
NON_CODE = {
    "HTML", "CSS", "SCSS", "Less", "Jupyter Notebook", "Batchfile", "PowerShell",
    "Shell", "Dockerfile", "Makefile", "Procfile", "Hack", "EJS", "Handlebars", "NSIS",
}


def stats_card(t, s, W):
    narrow = W == NARROW
    pad = pad_of(W)
    (cur, cs, ce), (best, bs, be) = streaks(s["days"])
    total = sum(s["days"].values())
    since = dt.datetime.fromisoformat(s["created"].replace("Z", "+00:00")).strftime("%b %Y")
    fetched = dt.datetime.fromisoformat(s["fetched"]).astimezone(WIB)
    updated = "Demo data, GitHub API unavailable" if s.get("demo") else f"Updated {fetched:%d %b %H:%M} WIB"
    out = []
    y = pad + 22
    out.append(
        f'<text x="{pad}" y="{y}" class="s" font-size="{LABEL}" fill="{t["muted"]}"><tspan class="m" font-weight="700" fill="{t["bright"]}">@{USER}</tspan>'
        f'<tspan dx="12">GitHub activity</tspan></text>'
    )
    if narrow:
        y += 30
        out.append(f'<text x="{pad}" y="{y}" class="s" font-size="{LABEL}" fill="{t["muted"]}">{esc(updated)}</text>')
    else:
        out.append(f'<text x="{W - pad}" y="{y}" text-anchor="end" class="s" font-size="{LABEL}" fill="{t["muted"]}">{esc(updated)}</text>')

    forks = s.get("forks", 0)
    forked_repos = s.get("forked_repos", 0)
    kpis = [
        ("Contributions", f"{total:,}", "", f"since {since}"),
        ("Longest streak", f"{best}", " days", f"current {cur}d" if cur else (f"{fmt_day(bs)} – {fmt_day(be)}" if best else "none yet")),
        ("Stars earned", f"{s['stars']}", "", f"{s['repos']} public repos"),
        ("Forks earned", f"{forks:,}", "", f"across {forked_repos} repos" if forked_repos else "across public repos"),
    ]
    cols, gap, th = (2 if narrow else 4), 12, 128
    tile_w = (W - 2 * pad - gap * (cols - 1)) / cols
    ty0 = y + 26
    for i, (lab, val, unit, sub) in enumerate(kpis):
        r, c_ = divmod(i, cols)
        x, ty = pad + c_ * (tile_w + gap), ty0 + r * (th + gap)
        out.append(
            f'<g><rect x="{x:.1f}" y="{ty:.0f}" width="{tile_w:.1f}" height="{th}" rx="12" fill="{t["chip"]}" stroke="{t["line"]}"/>'
            f'<text x="{x + 20:.1f}" y="{ty + 34:.0f}" class="s" font-size="{LABEL}" font-weight="500" fill="{t["muted"]}">{lab}</text>'
            f'<text x="{x + 18:.1f}" y="{ty + 84:.0f}" class="s" font-size="44" font-weight="700" letter-spacing="-1.2" fill="{t["bright"]}" style="font-variant-numeric:tabular-nums">{val}'
            f'<tspan font-size="{LABEL}" font-weight="500" letter-spacing="0" fill="{t["muted"]}">{unit}</tspan></text>'
            f'<text x="{x + 20:.1f}" y="{ty + 113:.0f}" class="s" font-size="{LABEL}" fill="{t["muted"]}">{esc(sub)}</text></g>'
        )
    y = ty0 + (len(kpis) // cols) * (th + gap) - gap + 44

    # 52-week activity
    aw = W - 2 * pad if narrow else 492
    ds = sorted(s["days"])[-364:]
    weeks = [sum(s["days"][d] for d in ds[i:i + 7]) for i in range(0, len(ds), 7)]
    mx = max(weeks) or 1
    step = aw / len(weeks)
    bh, by = 104, y + 126
    bars = []
    for i, v in enumerate(weeks):
        h = max(3, v / mx * bh)
        bars.append(
            f'<rect x="{pad + i * step:.1f}" y="{by - h:.1f}" '
            f'width="{step * .68:.1f}" height="{h:.1f}" rx="2" fill="{t["accent"] if v else t["line"]}"/>'
        )
    out.append(
        f'<text x="{pad}" y="{y}" class="s" font-size="{LABEL}" font-weight="500" fill="{t["muted"]}">52-week activity</text>'
        f'<text x="{pad + aw:.0f}" y="{y}" text-anchor="end" class="s" font-size="{LABEL}" fill="{t["muted"]}">peak {mx}/wk</text>' + "".join(bars)
    )

    # Top 4 languages by bytes (+ Other if >= 1%)
    langs = sorted(((k, v) for k, v in s["langs"].items() if k not in NON_CODE), key=lambda kv: -kv[1])
    tot = sum(v for _, v in langs) or 1
    top = [(k, v) for k, v in langs[:4] if v / tot >= 0.01]
    other = tot - sum(v for _, v in top)
    if other / tot >= 0.01:
        top.append(("Other", other))
    pal = [t["accent"], t["amber"], t["n1"], t["n2"], t["dim"]]
    if narrow:
        lx, ly, lw = pad, by + 44, W - 2 * pad
    else:
        lx, ly, lw = pad + aw + 56, y, W - pad - (pad + aw + 56)
    seg, x = [], lx
    for i, (k, v) in enumerate(top):
        w = v / tot * lw
        seg.append(f'<rect x="{x:.1f}" y="{ly + 20}" width="{max(w - 2, 1):.1f}" height="12" fill="{pal[i]}"/>')
        x += w
    legend = []
    for i, (k, v) in enumerate(top):
        cy = ly + 66 + i * 30
        legend.append(
            f'<circle cx="{lx + 6}" cy="{cy - 6}" r="5.5" fill="{pal[i]}"/>'
            f'<text x="{lx + 22}" y="{cy}" class="s" font-size="{LABEL}" font-weight="500" fill="{t["text"]}">{esc(k)}</text>'
            f'<text x="{lx + lw}" y="{cy}" text-anchor="end" class="m" font-size="{LABEL}" fill="{t["muted"]}">{v / tot * 100:.1f}%</text>'
        )
    out.append(
        f'<text x="{lx}" y="{ly}" class="s" font-size="{LABEL}" font-weight="500" fill="{t["muted"]}">Top languages</text>'
        f'<clipPath id="lc"><rect x="{lx}" y="{ly + 20}" width="{lw}" height="12" rx="6"/></clipPath><g clip-path="url(#lc)">{"".join(seg)}</g>' + "".join(legend)
    )
    H = max(by, ly + 66 + (len(top) - 1) * 30 + 6) + pad
    label = f"GitHub activity: {total:,} contributions, current streak {cur} days, longest {best} days, {s['stars']} stars, {forks} forks"
    if s.get("demo"):
        label += " (demo data)"
    return svg_doc(W, H, label, shell(t, W, H, 20) + "".join(out))


# ── footer ───────────────────────────────────────────────────────────────────
FOOTER_QUOTES = [
    ("“I used to trade the market.", "Now I build for it.”"),
    ("“in code we trust,", "in markets we hunt”"),
    ("“Narratives move prices.", "Math survives the tape.”"),
    ("“Anyone can chase alpha.", "I engineer the edge.”"),
    ("“Zero bloat, zero servers.", "Just compiled craft.”"),
    ("“Built to run local.", "Shipped to outlast hype.”"),
    ("“Four years reading charts.", "Now shipping the rails.”"),
]


def footer(t, W):
    narrow = W == NARROW
    pad = pad_of(W)
    mid = W / 2
    body = [
        f'<line x1="{pad}" y1="20" x2="{mid - 22}" y2="20" stroke="{t["line"]}" stroke-width="1.5"/>',
        f'<line x1="{mid + 22}" y1="20" x2="{W - pad}" y2="20" stroke="{t["line"]}" stroke-width="1.5"/>',
        f'<rect x="-8" y="-8" width="16" height="16" rx="3" transform="translate({mid} 20) rotate(45)" fill="none" stroke="{t["accent"]}" stroke-width="2"/>',
    ]
    clip_h = 80 if narrow else 48
    y = 144 if narrow else 112
    slot = 5.0
    dur = len(FOOTER_QUOTES) * slot
    hold_end = 4.0 / dur * 100
    out_end = 4.7 / dur * 100
    in_start = (dur - 0.7) / dur * 100

    groups, delays = [], []
    for i, (qa, qb) in enumerate(FOOTER_QUOTES):
        if narrow:
            q_svg = (
                f'<text x="{mid}" y="72" text-anchor="middle" class="s" font-size="24" fill="{t["text"]}">{esc(qa)}</text>'
                f'<text x="{mid}" y="104" text-anchor="middle" class="s" font-size="24" font-weight="700" fill="{t["accent_text"]}">{esc(qb)}</text>'
            )
        else:
            q_svg = (
                f'<text x="{mid}" y="74" text-anchor="middle" class="s" font-size="24" fill="{t["text"]}">{esc(qa)} '
                f'<tspan font-weight="700" fill="{t["accent_text"]}">{esc(qb)}</tspan></text>'
            )
        groups.append(f'<g class="q q{i}">{q_svg}</g>')
        d = 0 if i == 0 else -(dur - i * slot)
        delays.append(f".q{i}{{animation-delay:{d:.0f}s}}")

    defs = f'<clipPath id="qclip"><rect x="0" y="42" width="{W}" height="{clip_h}"/></clipPath>'
    style = (
        f".q{{opacity:0;will-change:transform,opacity;animation:qf {dur:.0f}s cubic-bezier(.4,0,.2,1) infinite}}"
        + "".join(delays)
        + f"@keyframes qf{{0%,{hold_end:.2f}%{{opacity:1;transform:translateY(0)}}"
        + f"{out_end:.2f}%{{opacity:0;transform:translateY(-7px)}}"
        + f"{out_end + 0.5:.2f}%,{in_start:.2f}%{{opacity:0;transform:translateY(7px)}}"
        + "100%{opacity:1;transform:translateY(0)}}"
        + "@media (prefers-reduced-motion:reduce){.q{animation:none;opacity:0}.q0{opacity:1;transform:none}}"
    )
    body.append(f'<g clip-path="url(#qclip)">{"".join(groups)}</g>')
    body.append(f'<text x="{mid}" y="{y}" text-anchor="middle" class="s" font-size="{LABEL}" fill="{t["muted"]}">Built in Indonesia · masterputra.tech · Shipped on-chain</text>')
    label = " / ".join(f"{qa} {qb}".strip("“”") for qa, qb in FOOTER_QUOTES) + ". Built in Indonesia."
    return svg_doc(W, y + 20, label, "".join(body), style=style, defs=defs)


def badge_forks(forks: int) -> str:
    """20px flat-square badge matching shields.io metric strip in README.md."""
    lbl = "FORKS"
    val = f"{forks:,}"
    lw = round(tw(lbl, 11, 500) + 18)
    rw = round(tw(val, 11, 700) + 16)
    w = lw + rw
    body = (
        f'<rect width="{lw}" height="20" fill="#0d0e11"/>'
        f'<rect x="{lw}" width="{rw}" height="20" fill="#33343a"/>'
        f'<text x="{lw / 2:.1f}" y="14" text-anchor="middle" class="s" font-size="11" font-weight="500" letter-spacing=".4" fill="#ffffff">{lbl}</text>'
        f'<text x="{lw + rw / 2:.1f}" y="14" text-anchor="middle" class="s" font-size="11" font-weight="700" fill="#ffffff">{esc(val)}</text>'
    )
    return svg_doc(w, 20, f"Forks: {val}", body)


# ── connect buttons ──────────────────────────────────────────────────────────
ICONS = {
    "website": (
        '<circle cx="8" cy="8" r="6.2"/>'
        '<path d="M1.8 8h12.4M8 1.8c1.9 1.8 2.8 3.9 2.8 6.2S9.9 12.4 8 14.2C6.1 12.4 5.2 10.3 5.2 8S6.1 3.6 8 1.8Z"/>'
    ),
    "linkedin": (
        '<rect x="1.8" y="4.2" width="12.4" height="9.4" rx="1.6"/>'
        '<path d="M5.4 4.2V2.6a1 1 0 0 1 1-1h3.2a1 1 0 0 1 1 1v1.6M1.8 8h12.4"/>'
    ),
    "x": '<path d="M2.6 2.6L13.4 13.4M13.4 2.6L2.6 13.4"/>',
    "instagram": (
        '<rect x="2" y="2" width="12" height="12" rx="3.2"/>'
        '<circle cx="8" cy="8" r="2.7"/>'
        '<circle cx="11.6" cy="4.4" r=".7" fill="currentColor" stroke="none"/>'
    ),
    "email": (
        '<rect x="1.8" y="3.2" width="12.4" height="9.6" rx="1.6"/>'
        '<path d="M2.2 4.2L8 8.6l5.8-4.4"/>'
    ),
}

CONNECT = [
    ("website", "masterputra.tech", True),
    ("linkedin", "LinkedIn", False),
    ("x", "X @masterputra6969", False),
    ("instagram", "Instagram", False),
    ("email", "Email", False),
]


def button(t, slug, label, primary=False):
    """README shows these at height=48, keeping a >=48px tap target across all viewports."""
    text_w = tw(label, LABEL, 600)
    w = round(18 + 16 + 10 + text_w + 20)
    border = t["accent"] if primary else t["line2"]
    icon_col = t["accent_text"] if primary else t["muted"]
    icon_svg = ICONS[slug].replace('fill="currentColor"', f'fill="{icon_col}"')
    body = (
        f'<rect x=".75" y=".75" width="{w - 1.5}" height="46.5" rx="9" fill="{t["panel"]}" stroke="{border}" stroke-width="1.5"/>'
        f'<g transform="translate(18 16)" fill="none" stroke="{icon_col}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{icon_svg}</g>'
        f'<text x="44" y="{24 + LABEL * .36:.1f}" class="s" font-size="{LABEL}" font-weight="600" fill="{t["bright"]}">{esc(label)}</text>'
    )
    return svg_doc(w, 48, label, body)


# ── content ──────────────────────────────────────────────────────────────────
FEATURED = dict(
    slug="polymarket-btc",
    index="01",
    kind="Featured · Quant ML · Web3",
    title="Polymarket BTC 15m",
    status="Live",
    tags=["TypeScript", "XGBoost", "LightGBM", "React 19", "C11 SIMD"],
    desc="20 Hz TypeScript bot for Polymarket 15-minute Bitcoin markets: 67-feature XGBoost + LightGBM and Chainlink v4 ML, Online Platt, JEV v5 Risk Desk, maker-first CLOB V2 and 1M-trial SIMD Monte Carlo study portal.",
)

CARDS = [
    dict(
        slug="dollarkilat",
        index="02",
        kind="Solana · PWA",
        title="DollarKilat",
        status="Live",
        desc="Open-source Solana payment PWA for Indonesian freelancers: embedded Privy wallet, USDC in, sponsored gas and QRIS out. Built for Colosseum Frontier 2026 and Superteam Indonesia.",
        tags=["Solana", "Next.js", "TypeScript", "Privy", "QRIS"],
    ),
    dict(
        slug="bookmarkmaster",
        index="03",
        kind="Pure Rust · AI & MCP",
        title="BookmarkMaster",
        desc="Local-first pure-Rust Windows desktop app and MCP server turning TikTok, Instagram, X and WhatsApp bookmarks into a multimodal AI Second Brain with anti-hoax fact-checking, K-Means++ clustering and Obsidian sync.",
        tags=["Rust", "egui", "SQLite", "MCP Server", "Obsidian"],
    ),
    dict(
        slug="mediavault",
        index="04",
        kind="Pure Rust · Desktop",
        title="MediaVault",
        release="v0.7.0",
        desc="100% Pure-Rust desktop downloader and GPU previewer for 7 platforms (YouTube, TikTok, Instagram, Facebook, X, Threads, Pinterest) with zero yt-dlp/FFmpeg/Node dependencies and a built-in ISO-BMFF MP4 muxer (~6.29 MiB).",
        tags=["Rust", "eframe / egui", "ISO-BMFF", "SQLite", "Zero Deps"],
    ),
    dict(
        slug="sapux",
        index="05",
        kind="Chrome Ext · Privacy",
        title="SapuX",
        desc="Free, local-only Chrome extension that unfollows inactive X accounts (6-12 months silent) with follower filters, rolling 24-hour safety limits, simulation mode and resumable queues. Zero third-party servers.",
        tags=["Chrome Extension", "JavaScript", "Local-First", "EN / ID"],
    ),
]


def main():
    global FONTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist")
    ap.add_argument("--mock", action="store_true", help="offline: demo data, no font download")
    ap.add_argument("--local-fonts", action="store_true", help="embed locally installed fonts (testing)")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    FONTS = Fonts(offline=a.mock, local=a.local_fonts)

    btc = None if a.mock else fetch_btc()
    btc = btc or (None if a.mock else cached("btc.json")) or demo_btc()
    stats = mock_stats() if a.mock else (fetch_stats() or cached("stats.json") or mock_stats())
    log("btc source:", btc["source"], "| stats fetched:", stats.get("fetched"), "| demo stats:", bool(stats.get("demo")))
    (out / "data/btc.json").write_text(json.dumps(btc))
    (out / "data/stats.json").write_text(json.dumps(stats))

    files = {"badge-forks.svg": badge_forks(stats.get("forks", 0))}
    for name, t in THEMES.items():
        for suffix, W in (("", WIDE), ("-narrow", NARROW)):
            files[f"header-{name}{suffix}.svg"] = header(t, btc, W)
            files[f"stats-{name}{suffix}.svg"] = stats_card(t, stats, W)
            files[f"stack-{name}{suffix}.svg"] = stack(t, W)
            files[f"experience-{name}{suffix}.svg"] = experience_card(t, W)
            files[f"footer-{name}{suffix}.svg"] = footer(t, W)
            files[f"card-{FEATURED['slug']}-{name}{suffix}.svg"] = featured(t, FEATURED, W)
            for p in CARDS:
                files[f"card-{p['slug']}-{name}{suffix}.svg"] = card(t, p, W)
        for slug, label, primary in CONNECT:
            files[f"connect-{slug}-{name}.svg"] = button(t, slug, label, primary=primary)
    for fn, svg in files.items():
        (out / fn).write_text(svg, encoding="utf-8")
    log(f"wrote {len(files)} svgs, {sum(len(v) for v in files.values()) / 1024:.0f} KB total")


if __name__ == "__main__":
    main()
