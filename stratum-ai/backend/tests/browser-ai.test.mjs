import test from 'node:test';
import assert from 'node:assert/strict';
import {selectTools,validateNarrative,modelEvidence} from '../app/static/analyst-guard.mjs';
import {prebuiltAppConfig} from '@mlc-ai/web-llm';
import {readFileSync} from 'node:fs';
const artifacts=JSON.parse(readFileSync(new URL('../browser-ai/model-artifacts.json',import.meta.url)));
const sources=[{id:'S1',kind:'recorded',title:'Profit',text:'Operating profit INR 500.'},{id:'S2',kind:'document',title:'Supplier policy',text:'Review delivery delays.'}];
test('selected models exist in the pinned WebLLM catalog',()=>{
 for(const n of ['Qwen2.5-0.5B-Instruct-q4f32_1-MLC','Qwen2.5-1.5B-Instruct-q4f32_1-MLC']){
  const m=prebuiltAppConfig.model_list.find(x=>x.model_id===n);assert.ok(m);assert.ok(m.model.startsWith('https://huggingface.co/mlc-ai/'));assert.ok(m.model_lib.startsWith('https://raw.githubusercontent.com/mlc-ai/'));
  assert.match(artifacts[n].model,/resolve\/[0-9a-f]{40}\/$/);assert.match(artifacts[n].model_lib,/\/[0-9a-f]{40}\//);assert.match(artifacts[n].integrity.model_lib,/^sha256-/);assert.equal(artifacts[n].integrity.onFailure,'error');
 }
});
test('model tool output is strictly allowlisted',()=>{
 assert.deepEqual(selectTools('{"tools":["financials","DELETE FROM transactions","knowledge","financials","risk","forecast"]}'),['financials','knowledge','risk']);
 assert.deepEqual(selectTools('invalid output'),[]);
});
test('valid qualitative citation is accepted',()=>{
 assert.deepEqual(validateNarrative('{"insights":[{"source":"S1","text":"Review the recorded profit before adjusting operating costs."}]}',sources),[{source:'S1',text:'Review the recorded profit before adjusting operating costs.'}]);
});
test('unknown citations, duplicate references and raw numerical claims are rejected',()=>{
 for(const insights of [
  [{source:'S99',text:'Invented supporting evidence.'}],
  [{source:'S1',text:'Profit is 999.'}],
  [{source:'S1',text:'Profit is ₹500.'}],
  [{source:'S1',text:'Profit rose by fifty percent.'}],
  [{source:'S1',text:'Review profit first.'},{source:'S1',text:'Review the costs too.'}],
 ])assert.equal(validateNarrative(JSON.stringify({insights}),sources),null);
});
test('document content is bounded before inference',()=>{
 const source={id:'S1',kind:'document',title:'title',text:'abc '.repeat(1000)};
 const out=modelEvidence([source]);assert.equal(out[0].text.length,460);assert.ok(source.text.length>out[0].text.length);
});
