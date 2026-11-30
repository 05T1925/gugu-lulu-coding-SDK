import { test } from 'node:test';
import assert from 'node:assert/strict';
import { validate, assertValid, parseJsonLoose, formatSchemaInstruction } from '../src/core/schema.mjs';

const schema = {
  type: 'object',
  required: ['name', 'score'],
  additionalProperties: false,
  properties: {
    name: { type: 'string', minLength: 1, maxLength: 50 },
    score: { type: 'number', minimum: 0, maximum: 100 },
    tags: { type: 'array', items: { type: 'string' }, uniqueItems: true },
  },
};

test('valid object passes', () => {
  const r = validate({ name: 'alice', score: 42 }, schema);
  assert.ok(r.ok);
  assert.equal(r.errors.length, 0);
});

test('missing required property', () => {
  const r = validate({ name: 'alice' }, schema);
  assert.ok(!r.ok);
  assert.ok(r.errors.some((e) => e.message.includes('"score"')));
});

test('wrong type', () => {
  const r = validate({ name: 'alice', score: 'high' }, schema);
  assert.ok(!r.ok);
  assert.ok(r.errors.some((e) => e.path === '$.score'));
});

test('string length constraints', () => {
  const r1 = validate({ name: '', score: 1 }, schema);
  assert.ok(!r1.ok, 'empty string violates minLength');
  const longName = 'a'.repeat(51);
  const r2 = validate({ name: longName, score: 1 }, schema);
  assert.ok(!r2.ok, 'long string violates maxLength');
});

test('number range constraints', () => {
  const r1 = validate({ name: 'x', score: -1 }, schema);
  assert.ok(!r1.ok, 'below minimum');
  const r2 = validate({ name: 'x', score: 101 }, schema);
  assert.ok(!r2.ok, 'above maximum');
});

test('additionalProperties: false', () => {
  const r = validate({ name: 'x', score: 10, extra: true }, schema);
  assert.ok(!r.ok);
  assert.ok(r.errors.some((e) => e.message.includes('"extra"')));
});

test('uniqueItems', () => {
  const r = validate({ name: 'x', score: 1, tags: ['a', 'a'] }, schema);
  assert.ok(!r.ok);
  assert.ok(r.errors.some((e) => e.message.includes('unique')));
});

test('anyOf passes when one branch matches', () => {
  const s = { anyOf: [{ type: 'string' }, { type: 'number' }] };
  assert.ok(validate('hello', s).ok);
  assert.ok(validate(42, s).ok);
  assert.ok(!validate(true, s).ok);
});

test('assertValid throws SchemaError with errors attached', () => {
  try {
    assertValid({ name: 'x' }, schema, 'thing');
    assert.fail('should have thrown');
  } catch (err) {
    assert.equal(err.name, 'SchemaError');
    assert.ok(Array.isArray(err.errors));
    assert.ok(err.message.includes('thing'));
  }
});

test('parseJsonLoose strips markdown fences', () => {
  const text = '```json\n{"a":1}\n```';
  const val = parseJsonLoose(text);
  assert.deepEqual(val, { a: 1 });
});

test('parseJsonLoose strips trailing commas', () => {
  const val = parseJsonLoose('{"a":1,}');
  assert.deepEqual(val, { a: 1 });
});

test('parseJsonLoose strips leading prose', () => {
  const val = parseJsonLoose('Here is the output:\n{"x":2}');
  assert.deepEqual(val, { x: 2 });
});

test('parseJsonLoose throws when no JSON found', () => {
  assert.throws(() => parseJsonLoose('no json here'));
});

test('formatSchemaInstruction contains both name and schema', () => {
  const instr = formatSchemaInstruction('MyOutput', { type: 'object' });
  assert.match(instr, /MyOutput/);
  assert.match(instr, /JSON Schema/);
  assert.match(instr, /"type"/);
});
