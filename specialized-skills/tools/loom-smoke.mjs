// Run locally from this repository. Do not import external skill handlers.
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { SkillRegistry } from '../../runtime/src/core/skills.mjs';
import { EventLog } from '../../runtime/src/core/events.mjs';
import { mockProvider } from '../../runtime/src/core/provider.mjs';
const root = new URL('../portable/', import.meta.url);
const registry = new SkillRegistry().loadDirectory(fileURLToPath(root),{recursive:true});
const names = JSON.parse(readFileSync(new URL('../manifest.json', import.meta.url),'utf8')).entries.filter(x=>x.zone==='portable').map(x=>x.name);
assert.deepEqual(registry.index().map(x => x.name).sort(), names.sort());
for (const name of names) assert.match(await registry.body(name), /离线检查/);
function probe(name, data) {
  const program = fileURLToPath(new URL(`sdk/${name}/scripts/example.py`, root));
  const out=spawnSync('python3',['-B',program,'-'],{encoding:'utf8', input:JSON.stringify(data),timeout:5000});
  assert.equal(out.status,0,out.stderr);
  return JSON.parse(out.stdout);
}
const provider = mockProvider([{text:'a',toolCalls:[{id:'lookup1',name:'lookup',arguments:{}}]}]);
const events=[];
for await (const ev of provider.stream({messages:[]})) {
  const value = ev.type==='text_delta'?ev.text:ev.type==='tool_call'?ev.id:ev.type==='end'?ev.reason:null;
  events.push([ev.type,value]);
}
const packet = {required:['tools'],capabilities:{tools:true},events};
assert.equal(probe('provider-contract-probe',packet).ok,true);
assert.equal(probe('provider-contract-probe',{...packet,events:events.slice(0,-1)}).ok,false);
const log = new EventLog('fixture');
for (const [type] of events) log.append(type);
const replay = log.since(1).map(x=>[log.streamId,x.seq,x.type]);
const cursor = list => probe('replay-cursor-audit',{stream:'fixture',after:1,events:list});
assert.equal(cursor([...replay,replay[0]]).safe_after,events.length);
assert.equal(cursor(replay.slice(1)).first_gap,2);
assert.equal(probe('tool-receipt-ledger',{events:[['x','start'],['x','timeout']]}).settled,false);
assert.equal(probe('action-choice-check',{choice:'save',observed:'r',selected_at:'r',options:{save:'write'},receipt:'unknown'}).next,'reconcile');
console.log('registry:',names.length,'bodies loaded; mock stream + replay: 4 checks; receipt + decision: 2 checks');
