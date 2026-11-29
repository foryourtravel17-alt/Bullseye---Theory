# Bullseye India — personal watchlist scanner setup

Updated: 29 November 2026

> The filename is historical. **Pine Screener is not included in SuperCharting Essential (free).** Do not follow older notes that say the 10-symbol Pine Screener or watchlist alerts are available for free.

## Scope and status

The separate Pine v6 script `indicator/bullseye-watchlist-screener.pine` is for the owner's personal use inside SuperCharting. It applies the existing Bullseye Levels v1.0 rules to each symbol's own chart data and exposes titled screener outputs plus LONG/SHORT alert conditions.

- PR #63 was merged into the release-candidate branch on 29 Nov 2026.
- The clean mainline PR #111 was merged on 29 Nov 2026.
- Indicator tests, analyzer checks, launch-page checks and the Cloudflare preflight passed on the PR branch before merge.
- Existing `indicator/bullseye.pine` and original RELIANCE alerts remain unchanged.
- Owner-reported prior check: the separate `Bullseye Scan` pane appeared on RELIANCE 1h. The scanner still needs a fresh 15m chart check, a 10-symbol watchlist check and a same-candle Pine/Node parity test.

## Fixed rules

- Timeframes: 15m and 1h only.
- Strict pivot: 3 bars left / 3 bars right.
- Cluster pivots separately by supply/demand within 0.25 × min(seed ATR, pivot ATR).
- At least 2 pivot touches per zone.
- Breakout: close beyond zone edge by 0.10 × ATR(14), with volume strictly greater than SMA(volume,20) × 1.5.
- Stop: opposite zone edge ± 0.20 × ATR.
- Target: 2R.
- Per-zone cooldown: 12 bars.
- Completed candles only; no broker orders or auto-trading.

## Current SuperCharting plan limits

According to SuperCharting's current plan and help pages:

- **Essential (free):** one watchlist of up to 20 symbols, one chart per tab, up to 3 indicators per chart and 2 active alerts. Your own scripts run in a computer browser; they do not run on the phone on Essential.
- **Pine Screener:** Plus and above only (currently listed from ₹299/month). Essential does not include it.
- **Watchlist alerts:** Premium and above only.
- **Telegram alerts:** Plus and above; Plus allows 3 Telegram alerts. Webhook alerts require Premium and above.

Because the two original RELIANCE alerts were previously reported as active, assume the Essential plan's two alert slots are already occupied. **Do not delete the original alerts just to make room.** On the free plan, use the scanner as a manual chart study on the HP Chromebook only; there is no free 10-symbol Pine Screener workflow and no free watchlist-alert workflow. Do not upgrade or add payment details for this test.

## Manual chart-only use on Essential

1. On the HP Chromebook, open SuperCharting in a desktop browser and sign in.
2. Open the Script Editor and create a new **private** script named `Bullseye India Watchlist Scanner`.
3. Paste the complete contents of `indicator/bullseye-watchlist-screener.pine`, Save, and Add to chart. Do not Publish.
4. Check that it compiles and loads on RELIANCE 15m and 1h. If it errors, capture the exact compiler message; do not use Auto-fix blindly.
5. Manually switch the chart between symbols from your one Essential watchlist (maximum 20 symbols) and review the latest completed candle. The script does not automatically scan the watchlist on Essential.
6. Keep the two original RELIANCE alerts intact. Do not create extra alerts while both Essential slots are occupied.

Starter observation symbols (not investment recommendations):
- `NSE:RELIANCE`
- `NSE:HDFCBANK`
- `NSE:ICICIBANK`
- `NSE:SBIN`
- `NSE:INFY`
- `NSE:TCS`
- `NSE:LT`
- `NSE:AXISBANK`
- `NSE:BHARTIARTL`
- `NSE:ITC`

## Strict data-rights boundary

This workflow is only for the account owner's personal, non-commercial research inside SuperCharting. Do not scrape/export its market data, publish its signals on the Bullseye website, send them to paid members, or use it as the data feed for the ₹9,999 indicator product. No SuperCharting-to-Telegram customer delivery is enabled.

The scanner does not establish Pine/Node parity, live signal quality, or permission to redistribute market data. A separate exchange-authorised data agreement is still required before any customer-facing live feed or paid signal distribution.

## Remaining validation

- [ ] Confirm scanner compiles on RELIANCE 15m and 1h in the Chromebook browser.
- [ ] Confirm the latest-bar plot values are readable on both timeframes.
- [ ] Compare identical completed candles between Pine and the Node reference engine before treating signals as equivalent.
- [ ] Keep this personal scanner separate from any future customer-facing data service.
