/**
 * Skill system — SKILL.md-driven, loadable on demand.
 *
 * A Skill is a directory with:
 *   SKILL.md        — YAML frontmatter (name, description, tags, …) + markdown body
 *   handler.{mjs,js}? — optional local handler export { run(args, ctx) }
 *
 * Key portability lesson from production: index upfront (name + description only),
 * load body lazily on demand, cache briefly. This keeps the system prompt small.
 */

import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

/** Parse a SKILL.md file, returning { meta, body }. */
export function parseSkillMd(source) {
  const fmMatch = source.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  if (!fmMatch) return { meta: {}, body: source.trim() };
  const meta = parseYamlLike(fmMatch[1]);
  return { meta, body: fmMatch[2].trim() };
}

/** Ultra-minimal YAML subset: scalar values and string arrays. */
function parseYamlLike(text) {
  const result = {};
  const lines = text.split('\n');
  let currentKey = null;
  let currentList = null;
  for (const rawLine of lines) {
    const listItem = rawLine.match(/^\s+-\s+(.*)/);
    if (listItem && currentKey) {
      if (!currentList) {
        currentList = [];
        result[currentKey] = currentList;
      }
      currentList.push(listItem[1].trim().replace(/^['"]|['"]$/g, ''));
      continue;
    }
    currentList = null;
    const kv = rawLine.match(/^(\s*)(\w[\w-]*)\s*:\s*(.*)/);
    if (!kv) continue;
    currentKey = kv[2];
    const val = kv[3].trim().replace(/^['"]|['"]$/g, '');
    result[currentKey] = val === '' ? undefined : val === 'true' ? true : val === 'false' ? false : val;
  }
  return result;
}

export class SkillRegistry {
  constructor() {
    this._skills = new Map();  // name → SkillEntry
    this._bodyCache = new Map(); // name → { body, loadedAt }
    this._ttlMs = 300_000; // 5 min
  }

  /**
   * Scan a directory for SKILL.md files and register all skills found.
   * Non-recursive by default; pass { recursive: true } to scan deeper.
   */
  loadDirectory(skillsDir, { recursive = false } = {}) {
    const scanDir = (dir, depth = 0) => {
      if (!existsSync(dir)) return;
      const entries = readdirSync(dir);
      for (const entry of entries) {
        const entryPath = join(dir, entry);
        const isDir = statSync(entryPath).isDirectory();
        if (isDir) {
          const skillMd = join(entryPath, 'SKILL.md');
          if (existsSync(skillMd)) {
            this._loadSkillFromDir(entryPath, skillMd);
          } else if (recursive && depth < 3) {
            scanDir(entryPath, depth + 1);
          }
        }
      }
    };
    scanDir(skillsDir);
    return this;
  }

  _loadSkillFromDir(skillDir, skillMdPath) {
    const src = readFileSync(skillMdPath, 'utf8');
    const { meta, body } = parseSkillMd(src);
    const name = meta.name ?? skillDir.split('/').pop();
    if (!name) return;
    if (this._skills.has(name)) return; // first one wins
    const tags = Array.isArray(meta.tags) ? meta.tags : meta.tags ? [meta.tags] : [];
    const entry = {
      name,
      description: meta.description ?? '',
      version: meta.version ?? '0',
      tags,
      skillDir,
      skillMdPath,
      _bodyPreloaded: body, // keep for reload; wipe on cache expiry
      handler: null,
    };
    this._skills.set(name, entry);
  }

  /** Register a programmatic skill (no directory). */
  register({ name, description = '', tags = [], handler }) {
    if (!name) throw new TypeError('skill requires a name');
    if (this._skills.has(name)) throw new Error(`duplicate skill "${name}"`);
    this._skills.set(name, { name, description, tags, version: '0', skillDir: null, skillMdPath: null, _bodyPreloaded: null, handler });
    return this;
  }

  /** Summary index (name + description + tags only — keep system prompt small). */
  index() {
    return [...this._skills.values()].map(({ name, description, tags }) => ({ name, description, tags }));
  }

  /** Full body for a named skill (lazy, cached). */
  async body(name) {
    const entry = this._skills.get(name);
    if (!entry) return null;
    if (entry._bodyPreloaded) return entry._bodyPreloaded;
    const cached = this._bodyCache.get(name);
    if (cached && Date.now() - cached.loadedAt < this._ttlMs) return cached.body;
    if (!entry.skillMdPath) return null;
    const src = readFileSync(entry.skillMdPath, 'utf8');
    const { body } = parseSkillMd(src);
    this._bodyCache.set(name, { body, loadedAt: Date.now() });
    return body;
  }

  /** Execute a skill's local handler, if one exists. */
  async execute(name, args, ctx) {
    const entry = this._skills.get(name);
    if (!entry) throw new Error(`skill "${name}" not found`);
    let handler = entry.handler;
    if (!handler && entry.skillDir) {
      for (const f of ['handler.mjs', 'handler.js']) {
        const p = join(entry.skillDir, f);
        if (existsSync(p)) {
          const mod = await import(p);
          handler = mod.run ?? mod.default;
          entry.handler = handler;
          break;
        }
      }
    }
    if (!handler) throw new Error(`skill "${name}" has no local handler`);
    return handler(args, ctx);
  }

  has(name) { return this._skills.has(name); }
  list() { return [...this._skills.values()]; }

  /**
   * Build the "skill index" block for a system prompt.
   * Usage: append to your system prompt, then give the model a `load_skill` tool
   * and a `run_skill` tool (see examples).
   */
  systemPromptBlock({ heading = '## Available Skills' } = {}) {
    const lines = [heading, ''];
    for (const { name, description, tags } of this.index()) {
      lines.push(`- **${name}**: ${description}${tags.length ? ` [${tags.join(', ')}]` : ''}`);
    }
    lines.push('', 'Use the `load_skill` tool to read a skill\'s full instructions before using it.');
    return lines.join('\n');
  }
}
