import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const read = (path) => readFile(new URL('../' + path, import.meta.url), 'utf8');
const [rules, levels, backtest, chartIndicator, watchlistScanner] = await Promise.all([
  read('RULES.md'),
  read('lib/levels.mjs'),
  read('lib/historical-backtest.mjs'),
  read('bullseye.pine'),
  read('bullseye-watchlist-screener.pine')
]);

const pineSources = [
  ['main chart indicator', chartIndicator],
  ['watchlist scanner', watchlistScanner]
];

test('shared Node reference engine keeps the fixed Bullseye v1.0 parameters', () => {
  for (const expected of [
    ['ATR_PERIOD', /const ATR_PERIOD = 14/],
    ['VOLUME_PERIOD', /const VOLUME_PERIOD = 20/],
    ['LEFT_BARS', /const LEFT_BARS = 3/],
    ['RIGHT_BARS', /const RIGHT_BARS = 3/],
    ['CLUSTER_ATR', /const CLUSTER_ATR = 0\.25/],
    ['VOLUME_MULTIPLE', /const VOLUME_MULTIPLE = 1\.5/],
    ['COOLDOWN_BARS', /const COOLDOWN_BARS = 12/]
  ]) {
    assert.match(backtest, expected[1], expected[0] + ' drifted');
  }
  assert.match(levels, /distance <= k \* Math\.min\(g\.seedAtr, pAtr\)/);
  assert.match(levels, /close > zone\.top \+ 0\.10 \* atr/);
  assert.match(levels, /close < zone\.bottom - 0\.10 \* atr/);
  assert.match(levels, /zone\.bottom - 0\.20 \* atr/);
  assert.match(levels, /zone\.top \+ 0\.20 \* atr/);
  assert.match(levels, /entry \+ 2 \* risk/);
  assert.match(levels, /entry - 2 \* risk/);
});

test('both Pine implementations retain the same fixed parameters and confirmed-bar gate', () => {
  for (const [name, source] of pineSources) {
    for (const expected of [
      /const int leftBars = 3/,
      /const int rightBars = 3/,
      /const int atrLength = 14/,
      /const float clusterAtr = 0\.25/,
      /const int minTouches = 2/,
      /const float breakoutAtr = 0\.10/,
      /const int volumeLength = 20/,
      /const float volumeMultiple = 1\.5/,
      /const float stopAtr = 0\.20/,
      /const float targetRR = 2\.0/,
      /const int cooldownBars = 12/,
      /barstate\.isconfirmed/
    ]) {
      assert.match(source, expected, name + ' does not match Bullseye v1.0');
    }
    assert.match(source, /volume > volumeAverage \* volumeMultiple/);
    assert.match(source, /close > top \+ breakoutAtr \* atrValue/);
    assert.match(source, /close < bottom - breakoutAtr \* atrValue/);
    assert.match(source, /alert\(message, alert\.freq_once_per_bar_close\)/);
  }
});

test('the written rule specification remains the source of truth for the two implementations', () => {
  for (const phrase of [
    '3-left/3-right',
    '0.25',
    'at least **2 distinct pivot touches**',
    '0.10',
    '1.5',
    '0.20',
    '2 × risk',
    '12-bar'
  ]) {
    assert.ok(rules.includes(phrase), 'RULES.md is missing ' + phrase);
  }
});

test('watchlist scanner never requests another symbol or submits broker orders', () => {
  assert.doesNotMatch(watchlistScanner, /request\.security\s*\(/);
  assert.doesNotMatch(watchlistScanner, /strategy\.(entry|order)\s*\(/);
  assert.match(watchlistScanner, /plot\(scannerSignal, "Bullseye Signal"/);
  assert.match(watchlistScanner, /alertcondition\(longSignalNow/);
  assert.match(watchlistScanner, /alertcondition\(shortSignalNow/);
});

test('this CI contract is explicitly not a Pine runtime or numerical parity claim', () => {
  assert.match(rules, /Pine\/Node parity remains mandatory/i);
  assert.match(rules, /Tests use fixed candles and exact expected numeric outputs/i);
});
