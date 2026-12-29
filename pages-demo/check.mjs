import assert from "node:assert/strict";import fs from "node:fs";import {chromium} from "playwright";import {compile,execute} from "./engine.mjs";
const data=JSON.parse(fs.readFileSync(process.argv[2],"utf8")),url=process.argv[3],program=compile(fs.readFileSync(process.argv[4],"utf8"));
for(const f of data.cases)for(const [i,out] of f.stages.entries())assert.deepEqual(execute(program,f.records.slice(0,i)),out);
const browser=await chromium.launch({headless:true}),v=(s,n)=>s===1?String(n):s===2?"Absent":"Unavailable";
try{for(const viewport of [{width:1280,height:720},{width:375,height:812}]){
 const p=await browser.newPage({viewport});let errors=[];p.on("pageerror",e=>errors.push(String(e)));await p.goto(url);
 const wait=async n=>{await p.getByText(n+" / 24 operations · native execution complete",{exact:true}).waitFor({timeout:15000});};
 await wait(0);
 for(const f of data.cases){await p.locator("#preset").selectOption(f.id);await p.locator("#load").click();await wait(f.records.length);
 for(let i=f.records.length;i>=0;i--){const tail=f.stages[i].slice(-16);assert.equal(await p.locator("#journal li").count(),i);assert.equal(await p.locator("#flags").textContent(),"Transaction "+(tail[1]?"active":"inactive")+" · Savepoint "+(tail[3]?"active":"inactive"));
 assert.deepEqual(await p.locator(".snapshot").evaluateAll(es=>es.map(e=>[e.dataset.view,...Array.from(e.querySelectorAll(".values span")).map(a=>a.textContent)])),[["Committed",4],["Saved",8],["Visible",12]].map(([t,j])=>[t,"A: "+v(tail[j],tail[j+1]),"B: "+v(tail[j+2],tail[j+3])]));if(i){await p.locator("#undo").click();await wait(i-1);}
 }}
 await p.locator("#operation").selectOption("1");await p.locator("#append").click();await wait(1);
 await p.locator("#operation").selectOption("2");await p.locator("#value").fill("0");await p.locator("#append").click();await wait(2);assert.match(await p.locator('[data-view="Visible"]').textContent(),/A: 0/);
 await p.locator("#reset").click();await wait(0);assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);assert.deepEqual(errors,[]);await p.close();
}}finally{await browser.close()}
console.log("Obelisk: native Tier 0/1 parity for every prefix plus actual fixed BF browser interaction at two viewports");
