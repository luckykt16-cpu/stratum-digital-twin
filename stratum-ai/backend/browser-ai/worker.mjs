/* This worker downloads model artifacts only, then performs WebGPU inference locally. */
import { CreateMLCEngine, prebuiltAppConfig } from '@mlc-ai/web-llm';
import artifacts from './model-artifacts.json';
const allowed = new Set(['Qwen2.5-0.5B-Instruct-q4f32_1-MLC','Qwen2.5-1.5B-Instruct-q4f32_1-MLC']);
let engine=null,busy=false;
const post=(id,data)=>self.postMessage({id,...data});
self.onmessage=async ({data})=>{
 const {id,type,model,messages,max_tokens}=data;
 if(busy){post(id,{error:'The browser model is busy.'});return;}
 busy=true;
 try{
  if(type==='load'){
   if(!allowed.has(model))throw Error('Unsupported model.');
   if(!self.navigator.gpu)throw Error('WebGPU is unavailable in this browser worker.');
   const adapter=await self.navigator.gpu.requestAdapter();
   if(!adapter)throw Error('No compatible WebGPU adapter is available.');
   if(engine)await engine.unload();
   engine=null;
   // Restrict the model catalog to the selected, bundled record. The cache stores model artifacts, not chat transcripts.
   const record=prebuiltAppConfig.model_list.find(x=>x.model_id===model);
   if(!record)throw Error('Model configuration unavailable.');
   engine=await CreateMLCEngine(model,{
    appConfig:{model_list:[{...record,...artifacts[model]}],cacheBackend:"cache"},
    initProgressCallback:p=>post(id,{progress:Math.max(0,Math.min(1,p.progress||0)),status:String(p.text||'Loading model…').slice(0,200)})
   });
   post(id,{result:true});
  }else if(type==='generate'){
   if(!engine)throw Error('Load a model first.');
   const r=await engine.chat.completions.create({messages,temperature:0.1,max_tokens:Math.min(400,Math.max(24,max_tokens||200)),response_format:{type:'json_object'},stream:false});
   const content=r.choices?.[0]?.message?.content;
   if(typeof content!=='string'||!content.trim())throw Error('The model returned no text.');
   post(id,{result:content});
  }else throw Error('Unknown browser inference request.');
 }catch(e){post(id,{error:String(e?.message||e).slice(0,240)});}
 finally{busy=false;}
};
