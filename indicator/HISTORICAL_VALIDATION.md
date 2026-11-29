# Historical OHLCV CSV validation

Run from the indicator directory with Node.js 20 or newer:

~~~bash
node scripts/validate-tradingview-export.mjs /path/to/export.csv --timeframe 15m --json report.json
~~~

Use --timeframe 1h for hourly candles. The file must contain time/date, open, high, low, close and preferably volume columns. Timestamps must be strictly chronological; malformed OHLC, duplicate/out-of-order timestamps and negative volume are rejected. The tool does not silently sort or repair the data.

The final CSV row is excluded by default because it may be an unfinished live candle. Use --include-last only when you know the file contains completed candles only.

The report runs the deterministic Node reference engine. It does NOT execute TradingView Pine runtime and cannot alone prove Pine parity, live non-repainting or profitability. It is a reproducible reference-engine cross-check, not a trading recommendation.

The validator includes no paid data dependency and requires no API key.

## Current release boundary — 29 November 2026

- The historical analyzer is deployed on the separate Render preview service: https://bullseye-india-analyzer-preview.onrender.com
- The service uses the public Supabase project URL and publishable key to call the authenticated `get-indicator-access` Edge Function. It must never receive a Supabase service-role key.
- CSV analysis requires a signed-in user with an active, manually verified 365-day indicator entitlement. Public chart refreshes do not publish Telegram messages.
- The analyzer accepts only user-supplied OHLCV CSV files. It does not fetch live NSE/BSE data, does not scan the full Indian market automatically, and does not persist uploaded CSV files.
- The Render service remains a preview, not the commercial production signal service. Enrollment remains manual/closed until the data-source, legal, runtime-parity and customer acceptance gates are complete.
- Cloudflare Workers Static Assets explicitly exclude the entire `indicator/` directory. The production deployment smoke test verifies that the server, engine, Pine source and analyzer HTML paths return 404 on the public Worker.
- Pine Script compilation in TradingView and same-candle runtime parity against the Node reference engine are still not certified by the CSV validator.
