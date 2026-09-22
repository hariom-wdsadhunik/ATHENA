# ATHENA Monochrome Research Workstation Design System (v2.1)

## 1. Design Philosophy

ATHENA is an institutional quantitative research terminal and scientific analysis workstation. Its visual language communicates:
- **Precision**: Pixel-crisp typography, monospace data fields, structured tables.
- **Clarity**: High-contrast grayscale layout without visual noise or cognitive clutter.
- **Evidence**: Neutral, unbiased presentation of empirical results without decorative praise or alarmist coloring.
- **Control**: Rigorous, deterministic UI components designed for professional researchers.
- **Neutrality**: Complete elimination of chromatic hues (no purple, blue, cyan, green, red, orange, yellow, pink, gradients, or glowing neon accents).
- **Low Distraction**: The visual frame recedes completely behind the quantitative evidence.

---

## 2. Color System — Strict Monochrome

ATHENA enforces a strict 12-tier neutral grayscale color scale. No chromatic hues or saturated accents are permitted.

| Token | Hex Value | Semantic Purpose |
|---|---|---|
| `--bg-root` | `#0A0A0A` / `#000000` | Deep root application canvas |
| `--bg-surface` | `#111111` | Primary workstation panels, header, sidebar |
| `--bg-subtle` | `#1A1A1A` | Secondary containers, table header rows, card backgrounds |
| `--bg-muted` | `#222222` | Hover states, input fields, interactive resting states |
| `--border-dark` | `#262626` | Deep subtle dividers, inactive tab borders |
| `--border-base` | `#333333` | Standard structural borders, table grid lines |
| `--border-strong` | `#555555` | Focused borders, active state boundaries |
| `--text-subtle` | `#777777` | Timestamps, secondary units, structural glyphs |
| `--text-muted` | `#999999` | Labels, column headers, metadata descriptors |
| `--text-base` | `#CCCCCC` | Standard body prose, descriptive text |
| `--text-bright` | `#E5E5E5` | High-contrast values, table data, active labels |
| `--text-pure` | `#FFFFFF` | Primary headings, selected states, bold statistics |

### State Representation Without Color
State is communicated exclusively via typography, standard ASCII/Unicode bracketed glyphs, and border weights:
- **Available / Pass / Active**: `[✓] AVAILABLE`, `[●] ACTIVE` (high contrast white/light gray on dark)
- **Warning / Degraded / Caution**: `[!] WARNING`, `[!] CAUTION` (bracketed exclamation, bold label)
- **Failed / Ineligible / Offline**: `[×] FAILED`, `[×] INELIGIBLE` (bracketed cross, muted border)
- **Running / Validating / In-Progress**: `[●] RUNNING`, `[~] VALIDATING` (monospace status glyph)
- **Queued / Idle**: `[ ] QUEUED`, `[-] IDLE` (neutral bracketed indicator)

---

## 3. Typography & Monospace Hierarchy

The interface employs clean system sans-serif typography for UI framing and dedicated monospace fonts for all quantitative data.

- **UI Sans Font Family**: `Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- **Quantitative Monospace Family**: `"JetBrains Mono", "IBM Plex Mono", Menlo, Consolas, monospace`

### Typography Scale
- **Workspace Titles**: 18px–20px (`font-bold`, uppercase or title case, letter-spacing -0.02em)
- **Section Headers**: 13px–14px (`font-semibold`, uppercase, tracking-wider)
- **Standard Body**: 12px–13px (`font-normal`, text `#CCCCCC`)
- **Metadata & Labels**: 10px–11px (`font-medium`, uppercase, text `#888888`)
- **Quantitative / Terminal Data**: 11px–12px monospace (`font-mono`, text `#E5E5E5`, right-aligned for numbers)

---

## 4. Spacing, Density & Grid

Terminal workspaces prioritize dense, compact information presentation:
- Base spacing unit: `4px`
- Section gap: `12px`–`16px`
- Component inner padding: `8px`–`12px`
- Table row height: `28px`–`32px`
- Maximized viewport utilization: minimum empty margins, zero floating hero banners.

---

## 5. Borders & Corner Radii

- **Corner Radii**: Strictly `0px` to `3px` maximum. No pill buttons, no large rounded cards (avoid `rounded-xl`, `rounded-2xl`, `rounded-full`).
- **Borders**: 1px solid `#2E2E2E` or `#333333`.
- **Shadows**: Complete elimination of drop-shadows and glowing glow-effects (`box-shadow: none; filter: none`).

---

## 6. Buttons & Interactive Controls

- **Primary Action Button**:
  - Background: `#FFFFFF` (solid pure white)
  - Text: `#000000` (solid pure black, `font-bold`, `text-xs`)
  - Hover: `#E5E5E5`
- **Secondary Action Button**:
  - Background: `#1A1A1A`
  - Border: `1px solid #333333`
  - Text: `#CCCCCC`
  - Hover: `#262626`, Text: `#FFFFFF`
- **Destructive / High-Severity Action**:
  - Background: `#1A1A1A`
  - Border: `1px solid #777777`
  - Text: `#FFFFFF`
  - Label prefix: `[!] Action`

---

## 7. Data Tables (Primary Workstation Primitive)

Tables represent the core interaction idiom for catalog, experiments, and metrics:
- **Header**: Sticky top, background `#161616`, text `#888888`, uppercase 10px font, border-bottom 1px solid `#333333`.
- **Rows**: Alternating or single border-bottom 1px solid `#1F1F1F`, row hover background `#1E1E1E`.
- **Alignment**:
  - Text, IDs, Symbols, Status: Left-aligned
  - Timeframes, Counts, Health Scores, Numeric Returns: Right-aligned
- **Numeric Font**: Monospace font with tabular numerals (`font-feature-settings: "tnum"`).

---

## 8. Forms & Inputs

- **Text Inputs & Dropdowns**:
  - Background: `#111111`
  - Border: `1px solid #333333`
  - Text: `#E5E5E5`
  - Focus: Border `1px solid #777777`, outline none
  - Font: 11px–12px sans or monospace depending on input type
- **Checkboxes & Radios**: Monochrome bordered boxes with solid black/white check state.

---

## 9. Navigation Tree Structure

Sidebar navigation is structured into logical institutional tiers:
1. **RESEARCH**:
   - `01` Dashboard Home (`#/`)
   - `02` Research Workspace (`#/research`)
   - `03` Experiment Explorer (`#/experiments`)
   - `04` Campaign Manager (`#/campaigns`)
2. **DATA**:
   - `05` Dataset Management (`#/datasets`)
   - `06` Experiment Timeline (`#/timeline`)
3. **EVIDENCE**:
   - `07` Knowledge Graph (`#/graph`)
   - `08` Evidence Browser (`#/evidence`)
   - `09` Contradiction Explorer (`#/contradictions`)
   - `10` Report Viewer (`#/reports`)
   - `11` Comparison Matrix (`#/comparison`)
4. **SYSTEM**:
   - `12` Scientist Chat (`#/scientist`)
   - `13` Director Dashboard (`#/director`)
   - `14` Research Roadmap (`#/roadmap`)
   - `15` Artifact Inspector (`#/artifacts`)
   - `16` Live Monitoring (`#/progress`)

---

## 10. Status Indicators & Badges

Compact bracketed badges replace rounded colored badges:
- `[✓] AVAILABLE`: Border `1px solid #444444`, text `#FFFFFF`, background `#1A1A1A`
- `[●] ACTIVE`: Border `1px solid #FFFFFF`, text `#FFFFFF`, background `#2A2A2A`
- `[×] INELIGIBLE`: Border `1px dashed #444444`, text `#888888`, background `#141414`
- `[✓] 98.5 EXCELLENT`: Border `1px solid #444444`, text `#E5E5E5`
- `[!] 72.0 WARNING`: Border `1px solid #666666`, text `#CCCCCC`

---

## 11. Scientific Charts & Visualizations

- Background: Transparent or `#111111`
- Grid lines: `#222222` (1px dashed or solid)
- Data Series:
  - Series A: Solid white `#FFFFFF` (stroke-width: 1.5px)
  - Series B: Dashed `#999999`
  - Series C: Dotted `#666666`
  - Baseline: Solid `#444444` (stroke-width: 1px)
- Bar Charts / Histograms: Grayscale fills (`#555555`, `#888888`, `#CCCCCC`) with 1px borders.

---

## 12. Compact Panels & Dividers

- Replaces floating glassmorphism cards with structured grid panels separated by 1px solid dividers.
- Eliminates backdrop blur filters (`backdrop-filter: none`).
- All interactive overlays (modals, dropdowns) use high-opacity solid `#141414` with distinct `1px solid #444444` borders.
