# Raahi Design System (`docs/DESIGN_SYSTEM.md`)

> Defined in Milestone 1 and applied consistently across all views through Phases A–D.

---

## 1. Brand Voice & Identity
- **Name:** Raahi
- **Tagline:** *"Welcome. Your trip, sorted."*
- **Greeting:** `"Padharo!"` on first launch.
- **Tone:** Warm, hospitable, concise, plainspoken, never salesy. Clearly separates verified facts from planning estimates.

---

## 2. Color Palette (Jaipur-Inspired)

| Token | Light Mode ("Morning Sandstone") | Dark Mode ("Twilight Indigo") | Role |
|---|---|---|---|
| `--bg-canvas` | `#FAF5EC` | `#111629` | Page canvas background |
| `--bg-surface` | `#FFFDF9` | `#182038` | Cards, panels, dialogs |
| `--bg-muted` | `#F1E6D2` | `#222B47` | Chips, subtle wells, table headers |
| `--border-subtle` | `#E2D3B8` | `#2F3A5C` | Card hairlines & dividers |
| `--text-primary` | `#1B2440` | `#F7F1E5` | Headings & primary body copy |
| `--text-muted` | `#5C5549` | `#B8B2A6` | Secondary metadata & captions |
| `--accent-terracotta` | `#C4512D` | `#E06C46` | Primary CTAs, active route highlights |
| `--accent-terracotta-hover` | `#A93F1E` | `#C85936` | Hover state for primary actions |
| `--accent-indigo` | `#1B2440` | `#93A8E8` | Structural anchors, active navigation |
| `--accent-gold` | `#C88D23` | `#E6B34C` | Heritage badges, highlights, stars |
| `--status-verified` | `#1F6E43` | `#4ADE80` | Verified facts badge |
| `--status-estimate` | `#9A5B0A` | `#FBBF24` | Unverified / estimated field warning |
| `--status-danger` | `#B42318` | `#F87171` | Validation errors & safety alerts |

---

## 3. Typography & Spacing Scale

- **Display / Headings:** `Fraunces` (warm editorial serif evoking heritage signage) loaded via `next/font/google`.
- **Body / UI:** `Plus Jakarta Sans` (clean, legible humanist sans-serif for numbers, cards, and mobile screens).
- **Mono:** System monospace for `place_id`, coordinates, and timings.

### Type Scale
- `text-display`: `2.25rem / 1.15` (mobile) to `3rem / 1.1` (desktop) — `"Padharo!"` hero
- `text-h2`: `1.5rem / 1.25`, semibold
- `text-h3`: `1.125rem / 1.35`, semibold
- `text-body`: `1rem / 1.6`
- `text-caption`: `0.8125rem / 1.4`

### Spacing Scale
4px base grid (`4px`, `8px`, `12px`, `16px`, `24px`, `32px`, `48px`, `64px`). Cards use `16px–24px` padding and `16px` (`rounded-2xl`) corners.

---

## 4. Motion Rules (Purposeful, 200–400ms)
- Standard transitions: `220ms–320ms`, easing `[0.22, 1, 0.36, 1]`.
- Micro-interactions (chip press, card hover): `180ms`.
- Respect `prefers-reduced-motion` everywhere using Framer Motion's `useReducedMotion()`.
- Never animate decorative background elements at the expense of readability or battery on mobile.

---

## 5. Single Place Card & Place Detail Pattern
Every view (`stay`, `food`, `attraction`, `tip`) renders the **same** `PlaceCard` and opens the **same** `PlaceDetailDialog`:
- **Card header:** Category badge (`attraction` / `stay` / `food` / `tip`), Match `%` pill, and optional **`Must-See`** badge (verification provenance metadata is audited in the backend/CSVs without exposing technical `Verified` / `Unverified` badges to travelers).
- **Card body:** Name, neighborhood (`area`), one-line description / *"Why this"* slot, key pills (hours `OSM` or `EST`, visitor-tier fee/price `EST` or `Free`, optional `safety_note`), and vibe tags.
- **Detail dialog:** Full weekday schedule (`opening_hours_by_day` / closed-day badges) + verbatim `opening_hours_osm`, cost breakdown (`entry_fee_indian_inr` / `student` / `foreign`, `price_is_estimate`), coordinates & OSM link, accessibility/indoor flags, and list of `estimated_fields`.

---

## 6. Accessibility Standards
- Minimum WCAG AA text contrast across both Light and Dark themes.
- Explicit `focus-visible` outlines (`2px` terracotta ring with `2px` offset) on every button, link, chip, input, and card trigger.
- Keyboard navigation (`Tab`, `Enter`/`Space`, `Esc` to close detail dialogs).
- Descriptive `aria-label` attributes on icon-only buttons (dark mode toggle, day steppers, dialog close).
