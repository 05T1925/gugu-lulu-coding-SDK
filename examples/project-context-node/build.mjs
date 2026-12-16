import { copyFileSync, mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';

mkdirSync('dist', { recursive: true });
copyFileSync('src/playlist.mjs', 'dist/playlist.mjs');
const { totalDuration } = await import('./dist/playlist.mjs');
assert.equal(totalDuration([{ seconds: 10 }]), 10);
