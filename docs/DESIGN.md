# Design rule — colour (60 · 30 · 10)

Adopted 7 Dec 2026 (owner's palette), with the "Market Arena" layout.

| Share | Colour | Hex | Used for |
|---|---|---|---|
| **60%** | **Desert Sand** | `#EDC9AF` | The page background and the 3D ground. Cards are a lighter `#F7E8D8`, input boxes and inner tiles `#FBF3EA`. |
| **30%** | **Olive Drab** | `#4B5320` | The bottom tab bar and the top status-bar strip (`#434A1C`), headings, text (`#2B2F14`, softer text `#57532F`), faint olive borders, meters. |
| **10%** | **Signal Yellow** | `#F9A900` | Accents only: the active tab, filled main buttons, the selected chip, today's / traded items in 3D, highlighted facts. **Never text on sand** (1.3:1); text on yellow is dark `#2B2F14` (7.0:1). |

**Functional exceptions (not part of the 60-30-10):** gain / long deep olive-green `#355B23`, loss / short muted rust
`#94392A`, warning ochre `#734B00` (text). Money values always carry a + or − sign, so colour is never the only cue.

**Contrast (WCAG AA ≥ 4.5:1):** text on sand 8.9, on cards 11.5; soft text 5.1 / 6.5; gain 5.1 / 6.5; loss 4.7 / 6.1;
warning 5.0 / 6.4; dark on yellow 7.0; light `#F3EAD8` on olive 6.9 and on the status strip 7.9.

**Layout:** five bottom tabs — Arena (3D board), Log (days and trades), Stocks (Active / Long / Short / All), Treasury
(the order server's money, with a 3D capital tower), Seasons (Record / Tests). Settings and refresh stay top right.

**3D (Three.js r160, `assets/vendor/`):** one shared WebGL canvas, redrawn only when data changes (no animation loop),
rebuilt if iOS drops the context; numbers stay in HTML on top of the scene. Without WebGL or with "reduce motion"
the 3D views fall back to flat lists.

All colours are CSS variables in `assets/styles.css` (`:root`); the app and the Kite page use only those variables.
