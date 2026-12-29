import {compile,execute} from "./engine.mjs";
const ready=fetch("transactions.bf").then(r=>{if(!r.ok)throw Error("Fixed native program unavailable");return r.text()}).then(compile);
self.onmessage=async e=>{try{const result=execute(await ready,e.data.records);self.postMessage({id:e.data.id,result});}catch(error){self.postMessage({id:e.data.id,error:String(error.message)});}};
