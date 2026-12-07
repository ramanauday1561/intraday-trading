# Design rule — colour (60 · 30 · 10)

Adopted 7 Dec 2026 (owner's palette), with the "Market Arena" layout.

| Share | Colour | Hex | Used for |
|---|---|---|---|
| **60%** | **Desert Sand** | `#EDC9AF` | The page background. Cards are a lighter `#F7E8D8`, input boxes and inner tiles `#FBF3EA`. |
| **30%** | **Olive Drab** | `#4B5320` | The bottom tab bar and the top status-bar strip (`#434A1C`), headings, text (`#2B2F14`, softer text `#57532F`), faint olive borders, meters. |
| **10%** | **Signal Yellow** | `#F9A900` | Accents only: the active tab, filled main buttons, the selected chip, traded items on the board, highlighted facts. **Never text on sand** (1.3:1); text on yellow is dark `#2B2F14` (7.0:1). |

**Functional exceptions (not part of the 60-30-10):** gain / long deep olive-green `#355B23`, loss / short muted rust
`#94392A`, warning ochre `#734B00` (text). Money values always carry a + or − sign, so colour is never the only cue.

**Contrast (WCAG AA ≥ 4.5:1):** text on sand 8.9, on cards 11.5; soft text 5.1 / 6.5; gain 5.1 / 6.5; loss 4.7 / 6.1;
warning 5.0 / 6.4; dark on yellow 7.0; light `#F3EAD8` on olive 6.9 and on the status strip 7.9.

**Bottom bar:** a floating rounded pill (`#3A4018`, 76px tall, 12px in from each side, 10px above the bottom plus the phone's safe area, max 560px wide, soft shadow). It stays fixed while the page scrolls; pages leave room under their last item. Inactive icons and labels are cream (9.1:1); the active tab is a 20% yellow pill with a `#FFC23D` icon and label (4.65:1). The stock sheet covers the bar while open. Grids use `minmax(0,1fr)` so nothing pushes the page wider than a 320px screen.

**Layout:** five bottom tabs — Arena (NIFTY chart, checkpoints, board, trades), Log (days and trades), Stocks (Active / Long / Short / All), Treasury
(the order server's money, with the capital chart), Seasons (Record / Tests). Settings and refresh stay top right.

**Charts (TradingView Lightweight Charts 4.2.3, `assets/vendor/`, Apache-2.0):** NIFTY's day on Arena, each stock's
5-minute candles with the trade's levels in its sheet, the capital since the start in Treasury. Loaded on first use;
charts are removed before a view redraws. The licence's required link to tradingview.com is the small logo on each chart
(see `assets/vendor/LIGHTWEIGHT-CHARTS-NOTICE.txt`). Marker text on charts is ochre `#734B00`, never yellow.

**Motion:** new content rises in gently, numbers that change roll to their new value, skeletons show while loading, and
the stock sheet closes with a downward swipe. All of it is off with the phone's "reduce motion" setting.

All colours are CSS variables in `assets/styles.css` (`:root`); the app and the Kite page use only those variables.
