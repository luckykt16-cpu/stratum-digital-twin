import { build } from 'esbuild';
import { copyFile, writeFile, mkdir } from 'node:fs/promises';
import { dirname } from 'node:path';
const out='app/static/webllm-worker.js';
await build({entryPoints:['browser-ai/worker.mjs'],bundle:true,platform:'browser',format:'esm',target:['es2022'],minify:true,legalComments:'linked',outfile:out});
const packages=['web-llm','web-runtime','web-tokenizers','web-xgrammar'];
await mkdir('app/static/licenses',{recursive:true});
for(const name of packages){
 try{await copyFile('node_modules/@mlc-ai/'+name+'/LICENSE','app/static/licenses/'+name+'.txt');}
 catch(e){if(e.code!=='ENOENT')throw e;}
}
