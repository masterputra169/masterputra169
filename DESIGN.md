# DESIGN.md

Design direction for the `masterputra169` GitHub profile README and every image `scripts/build.py` draws. Reconstructed using `nextlevelbuilder/ui-ux-pro-max-skill` (Swiss Terminal + Obsidian/Warm Paper parity) and unified with `masterputra.tech`.

See also [design-system/masterputra-github-profile/MASTER.md](design-system/masterputra-github-profile/MASTER.md).

## Read

Reading this as: a developer profile for recruiters, quant/Web3 engineers, and collaborators, in the visual language of a Swiss trading ledger, dial **ENERGY 2 / RHYTHM 2 / MOTION 2**.

- **ENERGY 2**: one clear focal point (`MasterPutra.` plus the live BTC/USD 15m candlestick panel); every other card uses calm, structured Swiss hierarchy.
- **RHYTHM 2**: a unified card language broken purposefully by the Featured `01` system pipeline card (`Polymarket BTC 15m`), the two-column `BLOCK #5` Milestones & Credentials card, and the `Stats` activity card.
- **MOTION 2**: deliberate restraint. Cards, charts, and badges stay static; motion is reserved for two owner-approved elements: (1) the Signal-Orange contribution snake (`Platane/snk`) under Activity, and (2) the footer's `10s` CSS crossfade + subtle `7px` masked vertical glide between `“I used to trade the market. Now I build for it.”` and `“in code we trust, in markets we hunt”` (with `@media (prefers-reduced-motion: reduce)` fallback).

## Identity

- **Focal point:** `MasterPutra.` in crisp `IBM Plex Sans 700` with a Signal Orange period, paired with a live BTC/USD 15m candle panel. It communicates the "market side of crypto to production builder" story immediately.
- **Motif:** market and engineering data rendered honestly: hollow bullish vs solid bearish OHLC candles, EMA 9 line, real WIB time axis, source + timestamp under every live figure, and numbered ledger blocks (`BLOCK #0`, `01..05`, `BLOCK #5`).
- **Voice:** plain, specific, concise. Sentence case for prose and titles; `JetBrains Mono` strictly for machine telemetry, indices, dates, and tags. Zero em-dashes.

## Color

Unified `masterputra.tech` Obsidian & Warm Paper base with a single Signal Orange focal accent, defined in `THEMES`:

| Token | Dark | Light | Why |
|---|---|---|---|
| `bg1` / `panel` | `#07080a` / `#0d0e11` | `#ffffff` / `#ffffff` | Obsidian dark & clean paper base |
| `bg2` / `chip` | `#0d0e11` / `#14161b` | `#f7f6f2` / `#f4f3ee` | Warm subtle surface stepping |
| `accent` / `accent_text` | `#ff6a1f` / `#ff7a36` | `#c2410c` / `#c2410c` | Signal Orange: hero period, index codes, EMA 9, activity bars, primary Connect CTA, footer highlight |
| `amber` | `#f5b83d` | `#b45309` | Second language bar segment only |
| `mint` / `mint_text` | `#22c55e` / `#4ade80` | `#16a34a` / `#146c36` | Semantic only: bullish candles, positive 6h delta, Live status |
| `rose` / `rose_text` | `#ef4444` / `#f87171` | `#dc2626` / `#b91c1c` | Semantic only: bearish candles, negative 6h delta |
| neutrals | `bright`, `text`, `muted`, `line`, `line2`, `n1`, `n2`, `dim` | | Everything else |

- No cyan-to-violet gradients, no radial orbs, no dot-grid textures, no colored left border strips.
- Every text color clears WCAG AA (>= 4.5:1) against panel, chip, `bg1`, `bg2`, and GitHub's `#0d1117` / `#ffffff` page backgrounds in both themes. `dim`, `n1`, and `n2` are non-text bar/rule tones.

## Typography

- **IBM Plex Sans** (`400`, `500`, `600`, `700`) for headings, card titles, descriptions, and KPI counters: crisp readability at 0.6x to 1.5x scale with tabular numerals.
- **JetBrains Mono** (`400`, `500`, `700`) only for ledger metadata (`BLOCK #0`, `01..05`, `BTC/USD · 15m`, `▲ +...%`, WIB timestamps, version pill, dates, language percentages).
- Minimum drawn size is `19` units (`LABEL`), rendering >= `11.5px` on 360px+ screens.

## Layout

- Two layouts per major SVG: `WIDE` (960 units) for viewports >= 1012px, `NARROW` (480 units) below. `README.md` switches with `<source media="(max-width: 1011px)">`.
- Narrow layouts stack: BTC chart stacks under identity, pipeline stages stack under description, `BLOCK #5` stacks Certificates under Experience, KPI tiles arrange 2x2, chips wrap cleanly.
- Every project card and the Experience card are full width and wrapped in their own `<a>` link.
- Section titles remain real Markdown headings (`## About`, `## Selected work`, `## Experience & credentials`, `## Stack`, `## Activity`, `## Connect`) for screen readers and GitHub's outline.
- Radii: `7` for chips, tags, and status badges; `9` for Connect buttons; `10` to `12` for pipeline rows, KPI tiles, and chart frame; `16` to `20` for outer card/hero shells.

## Components and their reasons

- **Accessible Candlesticks:** bullish candles use hollow bodies (`fill=panel`, `stroke=mint`) and bearish candles use solid filled bodies (`fill=rose`), plus explicit `▲` / `▼` arrows on the 6h percentage so direction never depends on color alone.
- **Arrow on each card:** the `38x38` top-right arrow is the visual affordance that the card links to a repository or CV page.
- **"Live" vs Release badge:** `"Live"` (static mint dot) appears only on deployed web surfaces (`Polymarket BTC 15m` study portal and `DollarKilat`). Desktop releases use a neutral mono tag (`v0.7.0` on `MediaVault`).
- **System Pipeline on Polymarket BTC 15m:** three numbered steps (`01 6 WS Feeds`, `02 67-Feat ML`, `03 CLOB V2`) reflecting the real 20 Hz architecture.
- **Connect buttons:** drawn by `scripts/build.py` at `height="48"` with uniform `16x16` geometric stroke SVG icons (no emojis) and an orange border distinguishing the primary `masterputra.tech` link.
- **Demo data:** if live feeds and cache fail, header and stats explicitly display `"Demo data, live feed unavailable"` / `"Demo data, GitHub API unavailable"`.

## Known platform limits

- GitHub strips `style`, `fetchpriority`, and `loading` from README HTML, so images cannot reserve aspect-ratio height prior to download.
- Images inside GitHub Markdown cannot expose custom CSS hover or focus rings beyond GitHub's native link focus indicator.
