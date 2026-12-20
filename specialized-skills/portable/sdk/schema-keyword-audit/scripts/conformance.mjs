// Imports ONLY the explicit local module supplied by the user. Read it before running.
import { readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

if (process.argv.length !== 3) {
  console.error('Usage: node scripts/conformance.mjs <trusted-local-validator-module.mjs>');
  process.exit(2);
}
const modulePath = resolve(process.argv[2]);
if (!statSync(modulePath).isFile()) throw new Error('Validator module must be a local file');
const { validate } = await import(pathToFileURL(modulePath).href);
if (typeof validate !== 'function') throw new Error('Expected export validate(value, schema) returning {ok: boolean}');
const corpus = JSON.parse(readFileSync(new URL('../assets/conformance-corpus.json', import.meta.url), 'utf8'));
if (corpus.schemaVersion !== 1 || corpus.cases.length !== 8) throw new Error('Unexpected corpus');
const results = [];
for (const item of corpus.cases) {
  let observed;
  try {
    const result = await validate(structuredClone(item.value), structuredClone(item.schema));
    observed = typeof result?.ok === 'boolean' ? result.ok : 'invalid_result';
  } catch {
    observed = 'threw';
  }
  results.push({ id: item.id, expected: item.expected, observed, pass: observed === item.expected });
}
const failed = results.filter(x => !x.pass);
console.log(JSON.stringify({ total: results.length, passed: results.length - failed.length,
  failed: failed.length, results }, null, 2));
process.exitCode = failed.length ? 1 : 0;
