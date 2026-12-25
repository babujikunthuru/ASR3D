// node t_load.mjs  -> how long each loading step takes
import {open} from './t_lib.mjs';
const {b,g,errs}=await open({width:1366,height:768}),l=await g.evaluate(()=>loadTimes);
l.forEach((x,i)=>console.log(String(i+1<l.length?l[i+1][1]-x[1]:0).padStart(6),'ms',x[0]));
console.log('total',l.at(-1)[1],'ms',errs);await b.close();
