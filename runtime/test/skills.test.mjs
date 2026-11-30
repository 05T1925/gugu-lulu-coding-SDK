import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { SkillRegistry, parseSkillMd } from '../src/core/skills.mjs';

function makeSkillsDir() {
  const root = mkdtempSync(join(tmpdir(), 'loom-skills-'));
  mkdirSync(join(root, 'alpha'));
  writeFileSync(join(root, 'alpha', 'SKILL.md'), `---
name: alpha
description: Does alpha things
version: 1.2
tags:
  - demo
  - test
---
# Alpha

Full instructions for alpha.
`);
  mkdirSync(join(root, 'beta'));
  writeFileSync(join(root, 'beta', 'SKILL.md'), `---
name: beta
description: Does beta things
---
# Beta
`);
  writeFileSync(join(root, 'beta', 'handler.mjs'), `export async function run(args) { return { echo: args.x }; }`);
  return root;
}

test('parseSkillMd splits frontmatter and body', () => {
  const { meta, body } = parseSkillMd('---\nname: x\ndescription: y\n---\n# Body\n\ntext');
  assert.equal(meta.name, 'x');
  assert.equal(meta.description, 'y');
  assert.match(body, /# Body/);
});

test('parseSkillMd handles files without frontmatter', () => {
  const { meta, body } = parseSkillMd('# Just markdown');
  assert.deepEqual(meta, {});
  assert.equal(body, '# Just markdown');
});

test('loadDirectory registers skills and builds an index', () => {
  const dir = makeSkillsDir();
  try {
    const reg = new SkillRegistry().loadDirectory(dir);
    assert.equal(reg.list().length, 2);
    const index = reg.index();
    assert.ok(index.some((s) => s.name === 'alpha' && s.description === 'Does alpha things'));
    const alpha = index.find((s) => s.name === 'alpha');
    assert.deepEqual(alpha.tags, ['demo', 'test']);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('body is loaded lazily with full content', async () => {
  const dir = makeSkillsDir();
  try {
    const reg = new SkillRegistry().loadDirectory(dir);
    const body = await reg.body('alpha');
    assert.match(body, /Full instructions for alpha/);
    assert.equal(await reg.body('missing'), null);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('execute runs a local handler module', async () => {
  const dir = makeSkillsDir();
  try {
    const reg = new SkillRegistry().loadDirectory(dir);
    const result = await reg.execute('beta', { x: 'hello' });
    assert.deepEqual(result, { echo: 'hello' });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('execute throws for unknown skill or missing handler', async () => {
  const dir = makeSkillsDir();
  try {
    const reg = new SkillRegistry().loadDirectory(dir);
    await assert.rejects(() => reg.execute('nope', {}), /not found/);
    await assert.rejects(() => reg.execute('alpha', {}), /no local handler/);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('register adds a programmatic skill', async () => {
  const reg = new SkillRegistry().register({
    name: 'inline',
    description: 'inline skill',
    handler: async (args) => args.n * 2,
  });
  assert.ok(reg.has('inline'));
  assert.equal(await reg.execute('inline', { n: 21 }), 42);
});

test('systemPromptBlock lists index only, not bodies', () => {
  const dir = makeSkillsDir();
  try {
    const reg = new SkillRegistry().loadDirectory(dir);
    const block = reg.systemPromptBlock();
    assert.match(block, /alpha/);
    assert.match(block, /Does alpha things/);
    assert.doesNotMatch(block, /Full instructions for alpha/, 'body must not leak into the index');
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
