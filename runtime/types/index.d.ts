// Type definitions for loom-agent-kit
// Zero runtime dependencies; these types describe the ESM modules in src/.

export type JsonSchema = Record<string, unknown>;

export interface ValidationError { path: string; message: string }
export interface ValidationResult { ok: boolean; errors: ValidationError[] }

export function validate(value: unknown, schema: JsonSchema, opts?: { path?: string }): ValidationResult;
export function assertValid<T = unknown>(value: unknown, schema: JsonSchema, label?: string): T;
export function parseJsonLoose(text: string): unknown;
export function formatSchemaInstruction(name: string, schema: JsonSchema): string;

/* ── events ── */
export interface StoredEvent<P = unknown> {
  seq: number;
  type: string;
  payload: P;
  ts: number;
}
export class EventLog<P = unknown> {
  constructor(streamId?: string);
  readonly streamId: string;
  readonly lastSeq: number;
  readonly size: number;
  append(type: string, payload?: P): StoredEvent<P>;
  since(afterSeq?: number): StoredEvent<P>[];
  subscribe(fn: (event: StoredEvent<P>) => void, opts?: { afterSeq?: number }): () => void;
  iterate(opts?: { afterSeq?: number; signal?: AbortSignal }): AsyncGenerator<StoredEvent<P>>;
  toJSON(): { streamId: string; seq: number; events: StoredEvent<P>[] };
  static fromJSON<P = unknown>(snapshot: { streamId: string; seq: number; events: StoredEvent<P>[] }): EventLog<P>;
}
export function toSseFrame(event: StoredEvent): string;
export function parseSseStream(body: ReadableStream<Uint8Array>): AsyncGenerator<any>;

/* ── portable run result ── */
export const RUN_RESULT_SCHEMA_VERSION: 1;
export interface RunResultCommand { command: string; exitCode: number }
export interface RunResultTests { collected: number; passed: number; skipped: number; failed: number }
export interface RunResult {
  schemaVersion: 1;
  runId: string;
  task: { id: string; title: string };
  status: 'success' | 'failed' | 'partial';
  commands: RunResultCommand[];
  tests: RunResultTests;
  artifacts: Array<{ path: string; note?: string }>;
  verification: {
    status: 'verified' | 'failed' | 'skipped' | 'unknown';
    evidence: Array<{ locator: string; note?: string }>;
  };
  limitations: string[];
}
export function createRunResult(args: { runId: string; task: { id: string; title: string } }): RunResult;
export function finalizeRunResult(result: RunResult, parts?: Partial<Pick<RunResult,
  'commands' | 'tests' | 'artifacts' | 'verification' | 'limitations'>>): RunResult;

export function runAcceptance(context: {
  schemaVersion: 1; projectRoot: string;
  taskContract: { schemaVersion: 1; goal: string | null; scope: string[]; acceptanceCommands: string[];
    forbiddenOperations: string[]; humanApprovals: string[]; unknown?: string[] };
  declared?: { taskContract?: { humanApprovals?: string[] } | null };
}, options?: { root?: string; checks?: Array<{ command: string; kind: 'check' | 'tap' | 'unittest' | 'skip-optional' }>;
  continueOnFailure?: boolean }): {
  steps: Array<{ index: number; command: string; kind: string | null; exitCode: number | null;
    tests: RunResultTests | null; status: 'passed' | 'failed' | 'skipped' | 'not_run' | 'unknown'; reason: string }>;
  verification: RunResult['verification']['status']; tests: RunResultTests; reason: string | null;
};

/* ── tools ── */
export interface ToolContext { signal: AbortSignal; context?: Record<string, unknown> }
export interface ToolResult { ok: boolean; isError: boolean; content: string; result?: unknown; errors?: ValidationError[] }
export interface ToolDefinition<TArgs = any> {
  name: string;
  label?: string;
  description?: string;
  parameters?: JsonSchema;
  execute: (args: TArgs, ctx: ToolContext) => unknown | Promise<unknown>;
  timeoutMs?: number;
  durability?: 'readOnly' | 'idempotent' | 'sideEffecting';
  executionMode?: 'sequential' | 'parallel';
}
export function defineTool<TArgs = any>(def: ToolDefinition<TArgs>): Readonly<ToolDefinition<TArgs>>;
export class ToolRegistry {
  constructor(tools?: ToolDefinition[]);
  register(tool: ToolDefinition): this;
  unregister(name: string): boolean;
  get(name: string): ToolDefinition | undefined;
  has(name: string): boolean;
  list(): ToolDefinition[];
  modelSpecs(): Array<{ type: 'function'; function: { name: string; description: string; parameters: JsonSchema } }>;
  execute(name: string, args: unknown, opts?: { signal?: AbortSignal; context?: Record<string, unknown> }): Promise<ToolResult>;
}

/* ── providers ── */
export type ProviderEvent =
  | { type: 'text_delta'; text: string }
  | { type: 'thinking_delta'; text: string }
  | { type: 'tool_call'; id: string; name: string; arguments: string }
  | { type: 'usage'; input: number; output: number }
  | { type: 'end'; reason: 'stop' | 'tool_calls' | 'length' };

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant' | 'tool';
  content?: string;
  tool_calls?: Array<{ id: string; name: string; arguments: string }>;
  tool_call_id?: string;
  name?: string;
}
export interface Provider {
  name?: string;
  model?: string;
  stream(request: {
    model?: string;
    messages: ChatMessage[];
    tools?: unknown[];
    system?: string;
    signal?: AbortSignal;
    responseSchema?: JsonSchema;
  }): AsyncIterable<ProviderEvent>;
}
export function mockProvider(steps: Array<string | object | ((ctx: { messages: ChatMessage[] }) => any)>): Provider;
export function openaiProvider(opts?: Record<string, unknown>): Provider;
export function anthropicProvider(opts?: Record<string, unknown>): Provider;

/* ── agent ── */
export interface AgentHook {
  transformContext?: (ctx: any) => any | Promise<any>;
  beforeToolCall?: (info: { callId: string; toolName: string; args: any; turn: number }) => boolean | { args: any } | void | Promise<boolean | { args: any } | void>;
  afterToolCall?: (info: { callId: string; toolName: string; args: any; result: ToolResult; turn: number }) => ToolResult | void | Promise<ToolResult | void>;
  shouldStopAfterTurn?: (info: { turn: number; messages: ChatMessage[]; text: string }) => boolean | Promise<boolean>;
  beforeDone?: (info: { messages: ChatMessage[]; text: string; stopReason: string; usage: TokenUsage }) => void;
  wrapModelStream?: (stream: AsyncIterable<ProviderEvent>, info: { turn: number; history: ChatMessage[] }) => AsyncIterable<ProviderEvent>;
}
export interface TokenUsage { input: number; output: number }
export interface AgentResult<T = unknown> {
  messages: ChatMessage[];
  text: string;
  usage: TokenUsage;
  stopReason: 'stop' | 'tool_calls' | 'length' | 'hook_stop' | 'aborted' | 'invalid_structured_output';
  structured: T | null;
  structuredError?: string | null;
}
export function runAgent<T = unknown>(opts: {
  provider: Provider;
  model?: string;
  messages?: ChatMessage[];
  system?: string;
  tools?: ToolRegistry | ToolDefinition[];
  maxTurns?: number;
  hooks?: AgentHook[];
  signal?: AbortSignal;
  retry?: { attempts?: number; backoffMs?: number };
  onEvent?: (type: string, payload: any) => void;
  structured?: { schema: JsonSchema; name?: string } | null;
  context?: Record<string, unknown>;
}): Promise<AgentResult<T>>;

/* ── skills ── */
export interface SkillIndexEntry { name: string; description: string; tags: string[] }
export interface SkillDefinition {
  name: string;
  description?: string;
  tags?: string[];
  handler?: (args: any, ctx?: any) => unknown | Promise<unknown>;
}
export class SkillRegistry {
  loadDirectory(dir: string, opts?: { recursive?: boolean }): this;
  register(skill: SkillDefinition): this;
  index(): SkillIndexEntry[];
  body(name: string): Promise<string | null>;
  execute(name: string, args: unknown, ctx?: unknown): Promise<unknown>;
  has(name: string): boolean;
  list(): SkillDefinition[];
  systemPromptBlock(opts?: { heading?: string }): string;
}
export function parseSkillMd(source: string): { meta: Record<string, any>; body: string };

/* ── flow ── */
export type FlowRunner = (args: { id: string; prompt: string; schema?: JsonSchema; model?: string; phase?: string; signal?: AbortSignal }) => Promise<any>;
export interface Checkpoint { has(key: string): boolean; get(key: string): any; set(key: string, value: any): void; snapshot(): Record<string, any> }
export class FlowError extends Error {}
export function phase(name: string): void;
export function log(message: string): void;
export function agent<T = any>(id: string, opts?: { prompt: string; schema?: JsonSchema; model?: string; retry?: number; timeoutMs?: number; force?: boolean }): Promise<T>;
export function parallel<T = any>(thunks: Array<() => Promise<T>>, opts?: { throwOnError?: boolean }): Promise<Array<T | null>>;
export function subflow<T = any>(id: string, fn: () => Promise<T>): Promise<T>;
export function script<T = any>(id: string, fn: (ctx: { log: typeof log; phase: typeof phase; checkpoint?: Checkpoint; signal?: AbortSignal }) => T | Promise<T>): Promise<T>;
export function map<T, R>(items: T[], fn: (item: T, index: number) => Promise<R>, opts?: { concurrency?: number }): Promise<R[]>;
export function defineFlow<T = any>(name: string, fn: () => Promise<T>): { name: string; run(opts?: RunFlowOptions): Promise<T> };
export interface RunFlowOptions {
  runner?: FlowRunner;
  concurrency?: number;
  checkpoint?: Checkpoint;
  signal?: AbortSignal;
  retry?: number;
  timeoutMs?: number;
  onLog?: (message: string) => void;
  onEvent?: (type: string, payload: any) => void;
}
export function runFlow<T = any>(fn: () => Promise<T>, opts?: RunFlowOptions): Promise<T>;
export function memoryCheckpoint(initial?: Map<string, any>): Checkpoint;
export function fileCheckpoint(path: string): Checkpoint;

/* ── observe ── */
export class EventBus {
  on(event: string, handler: (payload: any) => void): () => void;
  emit(event: string, payload?: any): void;
}
export class Metrics {
  constructor(opts?: { sink?: { emit(record: object): void }; sampleRate?: number; dimensions?: Record<string, string>; reservoirSize?: number });
  setDimension(key: string, value: string): this;
  count(name: string, value?: number, tags?: Record<string, string>): this;
  timing(name: string, ms: number, tags?: Record<string, string>): this;
  startTimer(name: string, tags?: Record<string, string>): (extraTags?: Record<string, string>) => void;
  gauge(name: string, value: number, tags?: Record<string, string>): this;
  funnel(name: string, steps: string[], tags?: Record<string, string>): { step(stepName: string): void };
  snapshot(): Record<string, any>;
  flush(): Record<string, any>;
  readonly bus: EventBus;
}

/* ── research ── */
export interface ResearchAngle { key: string; question: string; hint?: string }
export interface ResearchSource { url: string; title: string; type?: string; year?: string; why?: string; claims?: string[] }
export interface DeepResearchOptions {
  brief: string;
  angles: ResearchAngle[];
  runner: FlowRunner;
  search: (args: { query: string; angle: string; limit: number; hint?: string }) => Promise<ResearchSource[]>;
  read: (args: { url: string; title?: string; angle?: string; index?: number }) => Promise<string>;
  depth?: number;
  sourcesPerAngle?: number;
  readTop?: number;
  maxFindingsVerify?: number;
  lenses?: Array<{ key: string; attack: string }>;
  concurrency?: number;
  checkpoint?: Checkpoint;
  reportPath?: string;
  signal?: AbortSignal;
  onEvent?: (type: string, payload: any) => void;
  onLog?: (message: string) => void;
}
export function deepResearch(opts: DeepResearchOptions): Promise<{
  report: any;
  critique: any;
  stats: { agents: number; sources: number; findings: number; verified: number; survived: number };
  markdown: string;
  reportPath?: string;
}>;
export function makeAgentRunner(provider: Provider, opts?: { model?: string; system?: string }): FlowRunner;
export function renderMarkdown(report?: object, critique?: object, meta?: { brief?: string }): string;
export const DEFAULT_LENSES: Array<{ key: string; attack: string }>;
export const SOURCES_SCHEMA: JsonSchema;
export const FINDINGS_SCHEMA: JsonSchema;
export const VERDICT_SCHEMA: JsonSchema;
export const REPORT_SCHEMA: JsonSchema;
export const CRITIQUE_SCHEMA: JsonSchema;
