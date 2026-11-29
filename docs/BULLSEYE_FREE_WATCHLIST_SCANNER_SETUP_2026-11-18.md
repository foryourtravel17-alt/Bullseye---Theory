# Bullseye India — personal watchlist scanner setup

Updated: 29 November 2026

## Scope and status

The separate Pine v6 script `indicator/bullseye-watchlist-screener.pine` is for the owner's personal use inside SuperCharting. It applies the existing Bullseye Levels v1.0 rules to each symbol's own chart data and exposes titled screener outputs plus LONG/SHORT alert conditions.

- PR #63 was merged into the release-candidate branch on 29 Nov 2026.
- The dedicated indicator test workflow passed on the merged commit.
- The Cloudflare preview preflight passed on the merged commit; it was a dry-run only and did not deploy production.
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

## Free personal setup

Starter observation watchlist (not investment recommendations):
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

1. In SuperCharting Script Editor, create a new **private** script named `Bullseye India Watchlist Scanner`.
2. Paste the complete contents of `indicator/bullseye-watchlist-screener.pine`, Save, and Add to chart. Do not Publish.
3. Confirm the script loads on RELIANCE 15m and 1h without a compile error.
4. For a single-symbol alert, select `Any alert() function call`, `Once per bar close`, and Toasts only.
5. For a 10-symbol list, create separate LONG and SHORT watchlist alerts on 15m and 1h (four list alerts total). This consumes 40 technical-alert slots at 10 symbols × 4 conditions.
6. Run Pine Screener separately on 15m and 1h. Filter `Bullseye Signal` above 0 for LONG or below 0 for SHORT; inspect Entry, Stop and Target columns.

SuperCharting Essential's free notifications are in-app/toast/sound. Telegram delivery and webhook delivery require paid platform tiers; do not upgrade for this test. Watchlist alerts snapshot the list at creation, so recreate them if symbols change.

## Strict data-rights boundary

This workflow is only for the account owner's personal, non-commercial research inside SuperCharting. Do not scrape/export its market data, publish its signals on the Bullseye website, send them to paid members, or use it as the data feed for the ₹9,999 indicator product. No SuperCharting-to-Telegram customer delivery is enabled.

The scanner does not establish Pine/Node parity, live signal quality, or permission to redistribute market data. A separate exchange-authorised data agreement is still required before any customer-facing live feed or paid signal distribution.

## Remaining validation

- [ ] Confirm scanner compiles on RELIANCE 15m and 1h.
- [ ] Confirm the 10-symbol watchlist scan works on each timeframe.
- [ ] Confirm the LONG and SHORT alert conditions fire on completed candles.
- [ ] Compare identical completed candles between Pine and the Node reference engine before treating signals as equivalent.
- [ ] Keep this personal scanner separate from any future customer-facing data service.
