# Design System: MasterPutra GitHub Profile

> Source of truth synthesized using `nextlevelbuilder/ui-ux-pro-max-skill` (Minimalism & Swiss Style + OLED/Obsidian Dark & Warm Paper Light Parity) harmonized with `masterputra.tech/DESIGN.md`.

## 1. Design Dials & Strategy

- **Pattern:** Trust & Authority + Modular Portfolio Showcase
  - Flow: `Hero + Live BTC/USD Terminal` -> `About` -> `Selected Work (5 Flagships)` -> `Experience & Credentials` -> `Stack` -> `GitHub Activity` -> `Connect` -> `Footer`
- **Style:** Minimalism & Swiss Style + Obsidian Dark / Warm Paper Light Parity
- **Dials:** `ENERGY 2 / RHYTHM 2 / MOTION 2`
  - **ENERGY 2:** One clear focal point (`MasterPutra.` + live BTC/USD 15m candle terminal), calm Swiss surfaces everywhere else.
  - **RHYTHM 2:** Consistent card grammar differentiated by hierarchy (Featured 2-column pipeline card `01 Polymarket BTC 15m`, 4 numbered project cards `02..05`, 2-column `BLOCK #5` Milestones & Credentials card, `52-week` Activity + Top 4 Languages card).
  - **MOTION 2:** Cards, charts, and badges stay static; motion is limited to two intentional elements: the Signal-Orange contribution snake (`Platane/snk`) under Activity and the footer's `35s` CSS crossfade + `7px` masked vertical glide cycling through all 7 signature quotes (`5s` each, with `@media (prefers-reduced-motion: reduce)` fallback).

## 2. Color Tokens (WCAG AA >= 4.5:1 Verified)

| Role | Dark Hex | Light Hex | Purpose |
|---|---|---|---|
| `bg1` | `#07080a` | `#ffffff` | Primary canvas / hero start |
| `bg2` | `#0d0e11` | `#f7f6f2` | Secondary canvas / warm paper tint |
| `panel` | `#0d0e11` | `#ffffff` | Card surface fill |
| `chip` | `#14161b` | `#f4f3ee` | Chip, KPI tile, and row surface |
| `line` | `#24252a` | `#e2e0d8` | Primary hairline borders and grids |
| `line2` | `#33343a` | `#cfccc2` | Secondary borders and dividers |
| `bright` | `#ecebe3` | `#111215` | Headings, KPI figures, titles |
| `text` | `#c9c7bf` | `#34363d` | Body copy, chip labels |
| `muted` | `#96948c` | `#595b63` | Metadata, timestamps, axis labels |
| `dim` | `#3f4048` | `#a1a1aa` | Non-text bars / 5th overflow slice only |
| `accent` | `#ff6a1f` | `#c2410c` | Signal Orange: hero period, index numbers, EMA line, activity bars, primary CTA border, footer highlight |
| `accent_text` | `#ff7a36` | `#c2410c` | Accessible Signal Orange text on `chip` / `panel` (>= 4.5:1) |
| `amber` | `#f5b83d` | `#b45309` | Second language bar segment only |
| `mint` | `#22c55e` | `#16a34a` | Live status dot, bullish candlestick stroke |
| `mint_text` | `#4ade80` | `#146c36` | Bullish change text, `"Live"` badge text |
| `rose` | `#ef4444` | `#dc2626` | Bearish candlestick fill |
| `rose_text` | `#f87171` | `#b91c1c` | Bearish change text |
| `n1` | `#71717a` | `#71717a` | Third language bar segment (non-text) |
| `n2` | `#3f3f46` | `#d4d4d8` | Fourth language bar segment (non-text) |

## 3. Typography (`Developer Mono` Pairing)

- **UI / Headings / Body:** `IBM Plex Sans` (`400`, `500`, `600`, `700`): tabular figures for KPI counters and prices; crisp legibility when scaled across GitHub README widths (`0.6x` to `1.5x`).
- **Ledger / Telemetry / Code Indices:** `JetBrains Mono` (`400`, `500`, `700`): used strictly for block indices (`BLOCK #0`, `01`..`05`), market pairs, price delta %, timestamps, version badges, and dates.
- **Scale & Bounds:**
  - Canvas widths: `WIDE = 960` (>= 1012px viewports), `NARROW = 480` (< 1012px viewports).
  - Minimum font size: `LABEL = 19` units (`>= 11.5px` even on `360px` viewports), `BODY = 22` units.
  - Max font weight: `700` (matching IBM Plex Sans 400..700 variable range).

## 4. Accessibility & Chart Rules

- **No Color-Only Encoding:**
  - Bullish 15m candlesticks render as **hollow bodies** (`fill=panel`, `stroke=mint`); bearish candles render as **solid filled bodies** (`fill=rose`).
  - 6h delta always prints explicit directional arrow + sign (`▲ +X.XX%` or `▼ -X.XX%`).
- **Icons & Badges:**
  - Zero emojis as icons; Connect buttons use uniform `16x16` geometric stroke SVG icons (`stroke-width="1.8"`).
  - `48px` height maintained on all Connect buttons across desktop and mobile.
  - `"Live"` badge reserved strictly for deployed web products (`Polymarket BTC 15m`, `DollarKilat`); desktop release builds use a neutral mono version pill (`v0.7.0` on `MediaVault`).
- **Honest Fallbacks:** Live API failures fall back to `output/data/{btc,stats}.json`, and if unavailable, display explicit `Demo data, live feed unavailable` labels.

## 5. Anti-Patterns Explicitly Avoided

- No cyan-to-violet / purple AI gradients (`#22d3ee` / `#c084fc` removed).
- No radial orbs, dot-grid patterns, or colored border strips.
- No gratuitous UI jitter on project cards, metrics, or charts.
- No em-dashes (`\u2014`) in README or SVGs.
