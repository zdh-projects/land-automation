# Land Automation — Brand Guidelines

**Codename:** Plot. (working name; replace later if you brand the product publicly)
**Reference:** Linear (linear.app) — the gold standard for beautifully-designed B2B data tooling.
**Why Linear:** dense data, keyboard-first, single muted accent, generous whitespace, restraint over decoration. Real-estate intelligence has the same shape as software issue tracking — a flat list of high-stakes objects you scan, filter, and act on.

---

## 1. Voice & tone

| Trait | What it means in copy |
|---|---|
| Direct | "8 leads passed your filter." Not "Wow! We found 8 amazing leads for you!" |
| Operator | Talks like a senior person on your team. No emoji. No exclamation points. |
| Plain | No jargon. "Owner doesn't live there", not "absentee_owner=true". |
| Small | Say one thing. Then show the data. |

UI labels are sentence case. Buttons are verbs ("Run", "Save", "Skip-trace selected"). Errors say what failed and what to do.

---

## 2. Color

Linear-style: near-monochrome with a single restrained accent. Light mode primary; dark mode at parity.

### Light mode
| Token | Hex | Use |
|---|---|---|
| `--bg` | `#FFFFFF` | Page background |
| `--bg-subtle` | `#F4F5F8` | Card backgrounds, table hover, sidebar |
| `--bg-muted` | `#FAFBFC` | Inputs at rest |
| `--border` | `#E1E4E8` | Hairlines, table dividers |
| `--border-strong` | `#D0D7DE` | Focused inputs |
| `--text` | `#1A1B1E` | Primary copy, headings |
| `--text-muted` | `#6B7280` | Secondary copy, captions |
| `--text-subtle` | `#9CA3AF` | Placeholders, disabled |
| `--accent` | `#5E6AD2` | Primary action, focus ring, selected row |
| `--accent-hover` | `#4F5AC2` | Primary hover |
| `--accent-soft` | `#EEF0FB` | Accent backgrounds (selected row, badge bg) |
| `--success` | `#1F8B4C` | "Passes filter" badge, all-clear health |
| `--warning` | `#C77700` | Soft warnings, paid-source eligible |
| `--danger` | `#D1242F` | Health failures, destructive actions |

### Dark mode (parity)
| Token | Hex |
|---|---|
| `--bg` | `#0E0F12` |
| `--bg-subtle` | `#16181D` |
| `--bg-muted` | `#1C1F26` |
| `--border` | `#262932` |
| `--border-strong` | `#363A45` |
| `--text` | `#E6E8EB` |
| `--text-muted` | `#9CA3AF` |
| `--text-subtle` | `#6B7280` |
| `--accent` | `#7B86E5` |
| `--accent-hover` | `#8E97EC` |
| `--accent-soft` | `#1F2240` |

**Rules:**
- One accent only. Never introduce a second hue without changing this doc.
- Status colors are reserved for status — don't decorate with them.
- Charts/heatmaps: a single-hue ramp from `--bg-subtle` to `--accent`.

---

## 3. Typography

**Family:** Inter (variable). Fallback: `-apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif`.
**Tabular numbers:** enable `font-feature-settings: "tnum" 1` everywhere a column shows numbers.

### Type scale (compact, table-first)
| Token | Size | Weight | Line | Use |
|---|---|---|---|---|
| `display` | 28px | 600 | 1.2 | Page titles only |
| `h2` | 20px | 600 | 1.3 | Section headers |
| `h3` | 16px | 600 | 1.35 | Card titles, modal titles |
| `body` | 14px | 400 | 1.5 | Default body, table cells |
| `body-strong` | 14px | 500 | 1.5 | Active filters, key cells |
| `small` | 13px | 400 | 1.4 | Captions, secondary cells |
| `micro` | 12px | 500 | 1.3 | Badges, status pills, table headers |
| `mono` | 13px | 400 | 1.4 | Addresses, IDs, raw values |

**Heading max line length:** 70ch. Body: 80ch.

---

## 4. Spacing & radius

4-base scale: `4 / 8 / 12 / 16 / 24 / 32 / 48 / 64`.

| Use | Spacing |
|---|---|
| Tight inline (icon to text) | 4px |
| Cell padding (table) | 8px vertical, 12px horizontal |
| Stack between related elements | 12px |
| Stack between sections | 24px |
| Page gutter | 32px |
| Major section break | 48px |

**Radii:**
- Inputs/buttons: 6px
- Cards/panels: 8px
- Modals: 12px
- Pills/badges: 999px (fully round)

**Borders:** always 1px, always `--border`. Never `2px`. Never colored borders except focus ring.

---

## 5. Components

### Buttons
- **Primary** — `--accent` bg, white text, 6px radius, 8px×16px padding, 500 weight, 14px. Hover: `--accent-hover`.
- **Secondary** — transparent bg, `--text` color, 1px `--border`. Hover: `--bg-subtle`.
- **Tertiary / link** — no bg, `--accent` text. Hover: underline.
- **Destructive** — only via secondary style + `--danger` text.
- **Disabled** — 50% opacity, `cursor: not-allowed`. Never gray out the icon and not the text.
- Buttons are verbs. Always.

### Status pills (micro size, 999px radius)
- **Pass** — `--accent-soft` bg, `--accent` text
- **Fail** — `#FEE2E2` bg, `--danger` text
- **Warn** — `#FEF3C7` bg, `--warning` text
- **Neutral** — `--bg-subtle` bg, `--text-muted` text

### Tables (the centerpiece)
- 14px body, 12px headers in `--text-muted` micro.
- Row height: 40px. No alternating row stripes (Linear doesn't stripe). One hairline between rows.
- Hover: `--bg-subtle`.
- Selected: `--accent-soft` bg, 2px accent left-border.
- Sticky header.
- Column filter chips appear above the table — never inside cells.
- Numeric columns right-aligned with tabular numerals.
- Currency: `$1,234,567` not `1234567.0`. No trailing zeros on whole dollars.
- Long text truncates with ellipsis + tooltip on hover.

### Inputs
- Same height as buttons (32px). 1px `--border`. Focus: 2px `--accent` ring (offset 0).
- Placeholder in `--text-subtle`. Never gray-on-gray.
- Labels above inputs in 13px `--text-muted` 500 weight.

### Cards / panels
- 1px `--border`, 8px radius, `--bg` background. No drop shadows.
- 24px internal padding. 16px between stacked cards.

### Empty states
- Single line of `--text-muted` body copy + a primary CTA. No illustrations. No emoji.

---

## 6. Motion

- Hover/focus transitions: 100ms ease-out
- Modals/expanders: 150ms ease-out
- No bounce, no spring, no parallax.
- Loading: 1.2s linear pulse on skeleton rows. Spinner only when blocking.

---

## 7. Imagery & icons

- **Icon set:** Lucide (https://lucide.dev). 16px in tables, 20px in toolbars. 1.5px stroke.
- **No stock photos.** No 3D illustrations. No emoji in the product surface.
- Maps: Mapbox light-v11 base, single-color pin in `--accent`.

---

## 8. Application to Streamlit

Live tokens:
- `.streamlit/config.toml` — sets `primaryColor`, `backgroundColor`, `secondaryBackgroundColor`, `textColor`, `font`.
- Inline `st.markdown(<style>…</style>, unsafe_allow_html=True)` block at the top of `ui/app.py` — provides the rest (table styling, pills, buttons, focus rings).

When in doubt: open Linear, look at the matching screen, copy the restraint.

---

## 9. The "would Linear ship this?" test

Before shipping any UI change, ask:
- Does it have more than one accent color? → No.
- Does it use emoji as decoration? → No.
- Does it have drop shadows or 3D? → No.
- Does it explain itself with three sentences when one would do? → No.
- Are numeric columns right-aligned with tabular numerals? → Yes.
- Are buttons verbs? → Yes.
- Does the table breathe? → Yes.

If any answer is wrong, fix before shipping.
