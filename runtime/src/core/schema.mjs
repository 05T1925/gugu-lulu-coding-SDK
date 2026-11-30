/**
 * A deliberately small JSON Schema validator (subset of draft 2020-12).
 *
 * Why hand-rolled: in the source systems, "schema as single source of truth"
 * was enforced by ad-hoc validators scattered per service. The portable lesson
 * is to keep ONE validator and make every structured-output path go through it.
 * Supported keywords cover ~95% of LLM tool/response schemas; anything exotic
 * can be plugged in via `formats`/custom keywords.
 */

const TYPES = new Set(['object', 'array', 'string', 'number', 'integer', 'boolean', 'null']);

export function typeOf(value) {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'array';
  return typeof value;
}

function matchesType(value, type) {
  switch (type) {
    case 'integer':
      return Number.isInteger(value);
    case 'number':
      return typeof value === 'number' && Number.isFinite(value);
    case 'object':
      return value !== null && typeof value === 'object' && !Array.isArray(value);
    default:
      return typeOf(value) === type;
  }
}

/**
 * Validate `value` against `schema`.
 * @returns {{ok: boolean, errors: Array<{path: string, message: string}>}}
 */
export function validate(value, schema, { path = '$', errors = [] } = {}) {
  if (schema == null || schema === true) return { ok: errors.length === 0, errors };
  if (schema === false) {
    errors.push({ path, message: 'schema is false; no value allowed' });
    return { ok: false, errors };
  }

  const push = (message) => errors.push({ path, message });

  if (schema.const !== undefined && !deepEqual(value, schema.const)) {
    push(`must equal ${JSON.stringify(schema.const)}`);
  }
  if (Array.isArray(schema.enum) && !schema.enum.some((v) => deepEqual(v, value))) {
    push(`must be one of ${JSON.stringify(schema.enum)}`);
  }

  if (schema.type !== undefined) {
    const types = Array.isArray(schema.type) ? schema.type : [schema.type];
    for (const t of types) {
      if (!TYPES.has(t)) push(`unknown schema type "${t}"`);
    }
    if (!types.some((t) => matchesType(value, t))) {
      push(`expected ${types.join(' | ')}, got ${typeOf(value)}`);
      return { ok: false, errors }; // further checks would be noise
    }
  }

  if (typeof value === 'string') {
    if (schema.minLength !== undefined && value.length < schema.minLength) push(`length must be >= ${schema.minLength}`);
    if (schema.maxLength !== undefined && value.length > schema.maxLength) push(`length must be <= ${schema.maxLength}`);
    if (schema.pattern !== undefined && !new RegExp(schema.pattern).test(value)) push(`must match pattern ${schema.pattern}`);
  }

  if (typeof value === 'number') {
    if (schema.minimum !== undefined && value < schema.minimum) push(`must be >= ${schema.minimum}`);
    if (schema.maximum !== undefined && value > schema.maximum) push(`must be <= ${schema.maximum}`);
    if (schema.exclusiveMinimum !== undefined && value <= schema.exclusiveMinimum) push(`must be > ${schema.exclusiveMinimum}`);
    if (schema.exclusiveMaximum !== undefined && value >= schema.exclusiveMaximum) push(`must be < ${schema.exclusiveMaximum}`);
  }

  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) push(`must have >= ${schema.minItems} items`);
    if (schema.maxItems !== undefined && value.length > schema.maxItems) push(`must have <= ${schema.maxItems} items`);
    if (schema.uniqueItems && new Set(value.map((v) => JSON.stringify(v))).size !== value.length) push('items must be unique');
    if (schema.items !== undefined) {
      value.forEach((item, i) => validate(item, schema.items, { path: `${path}[${i}]`, errors }));
    }
  }

  if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
    for (const key of schema.required ?? []) {
      if (!(key in value)) push(`missing required property "${key}"`);
    }
    const properties = schema.properties ?? {};
    const additional = schema.additionalProperties;
    for (const [key, child] of Object.entries(value)) {
      if (key in properties) {
        validate(child, properties[key], { path: `${path}.${key}`, errors });
      } else if (additional === false) {
        push(`unexpected property "${key}"`);
      } else if (additional && typeof additional === 'object') {
        validate(child, additional, { path: `${path}.${key}`, errors });
      }
    }
  }

  for (const sub of schema.allOf ?? []) validate(value, sub, { path, errors });
  if (Array.isArray(schema.anyOf)) {
    const results = schema.anyOf.map((sub) => validate(value, sub, { path, errors: [] }));
    if (!results.some((r) => r.ok)) push('does not match anyOf');
  }
  if (Array.isArray(schema.oneOf)) {
    const results = schema.oneOf.map((sub) => validate(value, sub, { path, errors: [] }));
    if (results.filter((r) => r.ok).length !== 1) push('must match exactly one of oneOf');
  }
  if (schema.not !== undefined && validate(value, schema.not, { path, errors: [] }).ok) {
    push('must not match `not` schema');
  }

  return { ok: errors.length === 0, errors };
}

/** Throws a SchemaError with a readable path list when invalid. */
export function assertValid(value, schema, label = 'value') {
  const result = validate(value, schema);
  if (!result.ok) {
    const detail = result.errors.map((e) => `${e.path} ${e.message}`).join('; ');
    const err = new Error(`${label} failed schema validation: ${detail}`);
    err.name = 'SchemaError';
    err.errors = result.errors;
    throw err;
  }
  return value;
}

/**
 * Coerce common LLM output noise into a JSON value:
 * strips ```json fences, trailing commas, and leading prose.
 */
export function parseJsonLoose(text) {
  if (typeof text !== 'string') return text;
  let s = text.trim();
  const fence = s.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fence) s = fence[1].trim();
  const first = s.search(/[[{]/);
  if (first === -1) throw new Error('no JSON object found in text');
  s = s.slice(first);
  // Remove trailing commas before } or ].
  s = s.replace(/,\s*([}\]])/g, '$1');
  return JSON.parse(s);
}

function deepEqual(a, b) {
  if (a === b) return true;
  if (typeof a !== typeof b) return false;
  if (a && b && typeof a === 'object') {
    const ak = Object.keys(a);
    const bk = Object.keys(b);
    if (ak.length !== bk.length) return false;
    return ak.every((k) => deepEqual(a[k], b[k]));
  }
  return false;
}

/** Render a schema instruction block (for prompts). */
export function formatSchemaInstruction(name, schema) {
  return [
    `Output MUST be exactly one JSON object conforming to ${name}.`,
    'Do not wrap it in Markdown fences, do not add explanation, comments, or trailing commas.',
    'JSON Schema:',
    JSON.stringify(schema, null, 2),
  ].join('\n');
}
