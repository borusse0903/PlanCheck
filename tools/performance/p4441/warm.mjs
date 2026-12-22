import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const root = pathToFileURL(process.argv[2]+'/');
const pdf = await import(new URL('node_modules/pdfjs-dist/legacy/build/pdf.mjs',root));
const {createCanvas} = await import(new URL('node_modules/@napi-rs/canvas/index.js',root));
const task = pdf.getDocument({data:new Uint8Array(fs.readFileSync('test.pdf'))});
const page=await (await task.promise).getPage(1);
const viewport=page.getViewport({scale:2});
for(let i=0;i<6;i++){
  const start=performance.now();
  const canvas=createCanvas(viewport.width,viewport.height);
  await page.render({canvasContext:canvas.getContext('2d'),viewport}).promise;
  console.log('PDF.js,'+i+','+(performance.now()-start).toFixed(2));
}
await task.destroy();
