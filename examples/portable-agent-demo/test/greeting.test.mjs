import { test } from 'node:test';
import assert from 'node:assert/strict';
import { greeting } from '../src/greeting.mjs';

test('greets a supplied name', () => {
  assert.equal(greeting('Ada'), 'Hello, Ada!');
});

test('uses world for blank input', () => {
  assert.equal(greeting('  '), 'Hello, world!');
});

test('future locale-specific greeting', { skip: '示例：需要人工确认产品语义' }, () => {
  assert.equal(greeting('Ada', 'zh'), '你好，Ada！');
});
