import { execFileSync } from 'node:child_process';
import test from 'node:test';
import assert from 'node:assert/strict';

test('render a rounded duration from the actual producer', () => {
  const data = JSON.parse(execFileSync('python3', ['minutes.py'], { encoding: 'utf8' }));
  assert.equal(`${data.minutes} min`, '2 min');
});
