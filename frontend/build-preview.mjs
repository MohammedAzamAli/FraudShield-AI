import { build } from 'vite';
import { readFile,writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here=path.dirname(fileURLToPath(import.meta.url));
process.chdir(here);
const report=JSON.parse(await readFile('../backend/models/sandbox_metrics.json','utf8')).review_capacity;
if(!report?.days?.length) throw Error('Train the sandbox model before building the preview.');
const bundle=await build({
  configFile:false, envFile:false, define:{ 'process.env.NODE_ENV':JSON.stringify('production'), __REPORT__:JSON.stringify(report) },
  build:{write:false, cssCodeSplit:false, lib:{entry:'review-preview.jsx',name:'ReviewDemo',formats:['iife']},
    rollupOptions:{output:{inlineDynamicImports:true}}}
});
const output=Array.isArray(bundle)?bundle[0].output:bundle.output;
const js=output.find(x=>x.type==='chunk').code;
const css=output.find(x=>x.fileName.endsWith('.css')).source;
const title='FraudShield AI • Review capacity';
await writeFile('../FraudShield_Review.html',`<!DOCTYPE html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${title}</title>
<style>body{margin:0;background:#081223;color:#f8fbff;font:14px system-ui,sans-serif}main{margin:0 auto;max-width:1110px;padding:clamp(12px,3vw,40px)}header{display:flex;align-items:center;gap:10px;margin:12px 0 26px;font-size:19px;letter-spacing:-.4px}header svg{color:#60e5c1}header span{color:#60e5c1}header small{margin-left:auto;font-size:12px;color:#a1b4d2;letter-spacing:0}footer{font-size:13px;color:#a6b7d0;line-height:1.7}${css}</style>
</head><body><main id="root"></main><script>${js.replaceAll('</script','<\\/script')}</script></body></html>`,'utf8');
