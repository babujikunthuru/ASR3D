// node build.mjs  ->  ../Paderu 3D explorer.html (one file, works offline)
import {build} from 'esbuild';import fs from 'fs';
const r=await build({entryPoints:['src/main.js'],bundle:true,minify:true,format:'esm',write:false,target:'es2022',charset:'utf8',legalComments:'none'});
const js=r.outputFiles[0].text.replaceAll('</script','<\\/script'),html=fs.readFileSync('src/page.html','utf8').replace('/*APP*/',()=>js);
fs.writeFileSync('../Paderu 3D explorer.html',html);console.log('built',(html.length/1e6).toFixed(2),'MB');
