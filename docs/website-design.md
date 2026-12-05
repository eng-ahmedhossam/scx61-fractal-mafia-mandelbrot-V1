# Website Design Spec — Fractal Mafia (Mandelbrot MPI capstone)

Note: the reference image uses colors close to but not identical to the tokens below (e.g. its orange reads slightly more saturated, its dark background slightly bluer). Where they conflict, **the reference image wins**; the tokens below are the written source of truth for implementation.

## 1. Color tokens
| Token | Hex / value | Use |
|---|---|---|
| `--bg` | #0E0E10 | page background |
| `--surface` | #17171B | cards, top bar |
| `--raised` | #1F1F25 | nested panels (e.g. table header, inputs) |
| `--border` | #2A2A31 | 1px hairlines |
| `--accent` | #FF7A1A | primary buttons, active tab, links |
| `--accent-hover` | #FF9440 | |
| `--accent-pressed` | #E5600A | |
| `--accent-glow` | rgba(255,122,26,0.18) | focus rings, active-tab underline glow |
| `--text` | #F4F4F5 | primary text |
| `--text-secondary` | #A1A1AA | labels, captions |
| `--text-muted` | #71717A | placeholders, disabled |
| `--success` | #22C55E | PASS badge |
| `--error` | #EF4444 | FAIL badge, upload error |
| `--warning` | #F5B301 | cluster degraded |
| `--info` | #38BDF8 | informational chip |

## 2. Type scale
Font: **Inter** (UI text), **JetBrains Mono** (all numeric values — times, speedups, counts).
| Role | Size / weight |
|---|---|
| H1 (page title) | 28px / 700 |
| H2 (section) | 20px / 600 |
| H3 (card title) | 16px / 600 |
| Body | 14px / 400 |
| Caption / label | 12px / 500, `--text-secondary` |
| Mono data (table cells, param values) | 14px JetBrains Mono / 500 |

## 3. Spacing & shape
8px grid (8/16/24/32/48). Card radius 14px. Input/button radius 10px. Card padding 24px, gap between cards 24px, gap between inline elements 8–12px. Focus ring: 2px solid `--accent`, offset 2px, visible on all interactive elements (WCAG AA — min 4.5:1 text contrast against `--bg`/`--surface`; verified for `--text` and `--text-secondary` on both).

## 4. Components
- **Button (primary)**: `--accent` fill, dark text or `--bg` text depending on contrast check, `--accent-hover` on hover, `--accent-pressed` on active, 10px radius, 12px/20px padding.
- **Button (secondary/ghost)**: `--raised` fill, `--border` outline, `--text` label.
- **Input / select**: `--raised` bg, `--border` outline, `--text` value, `--text-muted` placeholder, 10px radius, focus → `--accent` ring + `--accent-glow` box-shadow.
- **Chip (tab selector, e.g. block/cyclic/dynamic)**: pill, `--raised` default, `--accent` bg + dark text when active.
- **Card**: `--surface` bg, `--border` 1px outline, 14px radius, optional top-left eyebrow label (12px, `--text-muted`, uppercase, letter-spacing).
- **Table**: header row `--raised` bg + `--text-secondary` labels; body rows `--surface`, 1px `--border` row dividers; numeric columns right-aligned in JetBrains Mono; highlighted "best" row gets a 1px `--accent` left border.
- **Badge**: PASS → `--success` bg at 15% opacity + `--success` text + check icon. FAIL → same pattern with `--error`. Cluster status dot: solid `--success`/`--warning`/`--error` circle, 8px, next to text.

## 5. Layout — Tab 1 "Official comparison"
**1440px**: Top bar (logo+name left, tab chips center-right, cluster status chip far right) → Hero (H1 + PASS banner right-aligned) → two-column body: left = Parameter card (fixed ~320px), right = flex area with Serial/Cyclic image panels side by side above the Results table → footer full width below.
**1024px**: Parameter card moves above the image panels (stacks), image panels go side by side at reduced width (or stack if <900px effective), table stays full width, scrolls horizontally if needed.
**390px (mobile)**: everything single column; tab chips become a horizontal scroll or segmented control under the top bar; image panels stack vertically; table either stacks as cards per row or scrolls horizontally with sticky first column (Version).

## 6. Layout — Tab 2 "Color Lab"
**1440px**: 3-column step layout (Step 1 "Choose result" / Step 2 "Upload image" / Step 3 "Style + Apply") each in its own card, equal width, connected by step numbers. Note strip below: "Coloring happens after the computation. Not part of any timing."
**1024px**: 3 columns compress or wrap to 2+1.
**390px**: steps stack vertically in order 1→2→3, upload dropzone full width, palette swatches wrap in a 4-per-row grid.

## 7. States
- **Empty** (no run yet): Parameter card shown, image panels show placeholder icon + "Run serial + parallel to see output," table hidden or showing dashed rows.
- **Running**: button shows spinner + "Running…", disabled state on inputs, image panels show a subtle pulsing skeleton.
- **PASS**: green badge + success-tinted banner, as in reference.
- **FAIL**: red badge, banner restates "Parallel output does not match serial," row(s) that mismatch get `--error` left border instead of `--accent`.
- **Cluster offline**: status chip turns `--error` ("Cluster: offline"), Run button disabled with tooltip/caption "Cluster unreachable — start containers first."
- **Cluster degraded** (e.g. 2/3 nodes up): status chip `--warning`, caption shows which node is down.
- **Upload error** (Color Lab): dropzone border turns `--error`, inline caption states the problem (wrong file type / too large), "Apply colours" stays disabled until resolved.

— All numeric values throughout (times, speedups, efficiency, imbalance, worker counts) render in JetBrains Mono for scan-ability and to visually separate data from labels.