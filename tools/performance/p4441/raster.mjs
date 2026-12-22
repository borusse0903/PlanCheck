import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const root = pathToFileURL(process.argv[2]+'/');
const pdf = await import(new URL('node_modules/pdfjs-dist/legacy/build/pdf.mjs',root));
const {createCanvas} = await import(new URL('node_modules/@napi-rs/canvas/index.js',root));
const task = pdf.getDocument({data:new Uint8Array(fs.readFileSync('test.pdf'))});
const doc = await task.promise;
for(let i=1;i<=doc.numPages;i++){
  const page=await doc.getPage(i);
  const viewport=page.getViewport({scale:2});
  const canvas=createCanvas(viewport.width,viewport.height);
  await page.render({canvasContext:canvas.getContext('2d'),viewport}).promise;
  fs.writeFileSync('out/'+i+'.png',canvas.toBuffer('image/png'));
}
await task.destroy();
