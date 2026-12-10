import { test } from 'node:test';
import assert from 'node:assert/strict';
import { totalDuration } from '../src/playlist.mjs';

test('sums track durations', () => {
  assert.equal(totalDuration([{ seconds: 30 }, { seconds: 20 }]), 50);
});

test('empty playlist is zero', () => {
  assert.equal(totalDuration([]), 0);
});

test('future gapless transitions', { skip: '示例：需要人工确认语义' }, () => {
  assert.equal(totalDuration([{ seconds: 1, gapless: true }]), 0);
});
