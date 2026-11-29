import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const source = await readFile(new URL('../bullseye.pine', import.meta.url), 'utf8');

test('main indicator bounds historical zone state for constrained runtime plans', () => {
  assert.match(source, /maxTrackedZones = input\.int\(120, "Maximum tracked zones \(performance\)", minval=60, maxval=200\)/);
  assert.match(source, /f_pruneOldestZone\(\) =>/);
  assert.match(source, /if array\.size\(seedPrices\) >= maxTrackedZones/);
  for (const name of [
    'seedPrices', 'seedAtr', 'zoneTypes', 'zoneBottoms', 'zoneTops',
    'zoneTouches', 'seedBars', 'lastSignalBars', 'zoneBoxes'
  ]) {
    assert.match(source, new RegExp('array\\.remove\\(' + name + ', 0\\)'));
  }
  assert.match(source, /f_pruneOldestZone\(\)\s+array\.push\(seedPrices, price\)/);
});

test('zone eviction keeps visible box indexes synchronized', () => {
  assert.match(source, /if trackedIndex == 0[\s\S]*?array\.remove\(visibleBoxes, visibleIndex\)[\s\S]*?array\.remove\(visibleZoneIndices, visibleIndex\)/);
  assert.match(source, /array\.set\(visibleZoneIndices, visibleIndex, trackedIndex - 1\)/);
});

test('Bullseye core signal parameters remain unchanged by runtime optimization', () => {
  for (const [name, pattern] of [
    ['left pivot', /const int leftBars = 3/],
    ['right pivot', /const int rightBars = 3/],
    ['ATR', /const int atrLength = 14/],
    ['zone clustering', /const float clusterAtr = 0\.25/],
    ['minimum touches', /const int minTouches = 2/],
    ['breakout buffer', /const float breakoutAtr = 0\.10/],
    ['volume filter', /const float volumeMultiple = 1\.5/],
    ['stop buffer', /const float stopAtr = 0\.20/],
    ['risk reward', /const float targetRR = 2\.0/],
    ['cooldown', /const int cooldownBars = 12/]
  ]) assert.match(source, pattern, name + ' changed');
});
