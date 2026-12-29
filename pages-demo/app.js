const $=id=>document.getElementById(id),names={1:"Begin",2:"Put A",3:"Put B",4:"Read A",5:"Read B",6:"Commit",7:"Rollback",8:"Delete A",9:"Delete B",10:"Savepoint",11:"Restore",12:"Release",20:"Transaction active?",21:"Savepoint active?",22:"Committed A",23:"Committed B",24:"Saved A",25:"Saved B"};
let data,records=[],serial=0,worker=new Worker(new URL("./worker.mjs",import.meta.url),{type:"module"});const controls=["preset","load","operation","value","append","undo","reset"];
const el=(tag,text)=>{let e=document.createElement(tag);e.textContent=text;return e;};
const val=(s,v)=>s===1?String(v):s===2?"Absent":"Unavailable";
function setBusy(v){for(const id of controls)$(id).disabled=v;}
function render(out){
 const tail=out.slice(-16),snapshots=$("snapshots");snapshots.replaceChildren();
 $("flags").textContent="Transaction "+(tail[1]?"active":"inactive")+" · Savepoint "+(tail[3]?"active":"inactive");
 for(const [title,i] of [["Committed",4],["Saved",8],["Visible",12]]){let box=el("div","");box.className="snapshot";box.dataset.view=title;let values=el("div","");values.className="values";
  const a=val(tail[i],tail[i+1]),b=val(tail[i+2],tail[i+3]);values.append(el("span","A: "+a),el("span","B: "+b));box.append(el("strong",title),values);snapshots.append(box);}
 $("journal").replaceChildren();records.forEach(([op,v],i)=>{const s=out[2*i],value=out[2*i+1],label=names[op]+([2,3].includes(op)?" "+v:"")+" · "+(s===1?"OK "+value:s===2?"Absent":"Rejected");$("journal").append(el("li",label));});
 $("notice").textContent=records.length+" / 24 operations · native execution complete";
}
function run(){setBusy(true);$("notice").textContent="Running fixed tape...";worker.postMessage({id:++serial,records});}
worker.onmessage=e=>{if(e.data.id!==serial)return;setBusy(false);if(e.data.error){$("notice").textContent=e.data.error;return;}render(e.data.result);$("undo").disabled=!records.length;$("append").disabled=records.length>=24;};
worker.onerror=()=>{$("notice").textContent="Native worker unavailable";setBusy(true);};
fetch("capture.json").then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{data=d;if(d.schema!=="obelisk-pages-v1")throw Error();$("source").textContent="Native source "+d.source.slice(0,12)+" · "+d.instructions+" original instructions";
 for(const c of d.cases){const o=el("option",c.id);o.value=c.id;$("preset").append(o);}
 for(const [n,name] of Object.entries(names)){const o=el("option",name);o.value=n;$("operation").append(o);}
 $("load").onclick=()=>{let f=data.cases.find(c=>c.id===$("preset").value);records=f?f.records.map(p=>p.slice()):[];run();};
 $("append").onclick=()=>{let op=Number($("operation").value),v=Number($("value").value);if(!Number.isInteger(v)||v<0||v>255||$("value").value===""){ $("notice").textContent="Enter an integer byte from 0 to 255.";return;}if(records.length>=24)return;records.push([op,[2,3].includes(op)?v:0]);run();};
 $("undo").onclick=()=>{records.pop();run();};$("reset").onclick=()=>{records=[];$("preset").value="manual";run();};run();
}).catch(()=>{$("source").textContent="Native evidence unavailable";setBusy(true);});
