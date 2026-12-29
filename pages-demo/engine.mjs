// Interpret only the repository's fixed, bounded teaching program.
const allowed=new Set([1,2,3,4,5,6,7,8,9,10,11,12,20,21,22,23,24,25]);
export const observation=[20,21,22,23,24,25,4,5].map(n=>[n,0]);
export function compile(source){
 const code=Array.from(source).filter(c=>"><+-.,[]".includes(c));if(!code.length||code.length>20000)throw Error("Unexpected fixed program");
 const jumps=new Int32Array(code.length),stack=[];for(let i=0;i<code.length;i++){if(code[i]==="[")stack.push(i);else if(code[i]==="]"){const start=stack.pop();if(start===undefined)throw Error("Unmatched program loop");jumps[start]=i;jumps[i]=start;}}if(stack.length)throw Error("Unmatched program loop");
 return {code,jumps};
}
export function execute(compiled,records){
 if(!Array.isArray(records)||records.length>24||records.some(p=>!Array.isArray(p)||p.length!==2||!allowed.has(p[0])||!Number.isInteger(p[1])||p[1]<0||p[1]>255))throw Error("Unsupported finite operation");
 const input=Uint8Array.from([...records,...observation].flat().concat([0])),tape=new Uint8Array(24),out=[];
 let at=0,ptr=0,steps=0;const {code,jumps}=compiled;
 for(let pc=0;pc<code.length;pc++){
  if(++steps>60000000)throw Error("Instruction budget exhausted");
  switch(code[pc]){
   case ">":if(++ptr>=tape.length)throw Error("Tape boundary");break;
   case "<":if(--ptr<0)throw Error("Tape boundary");break;
   case "+":tape[ptr]++;break;case "-":tape[ptr]--;break;
   case ",":if(at>=input.length)throw Error("Incomplete input");tape[ptr]=input[at++];break;
   case ".":out.push(tape[ptr]);if(out.length>input.length)throw Error("Unexpected output");break;
   case "[":if(!tape[ptr])pc=jumps[pc];break;case "]":if(tape[ptr])pc=jumps[pc];break;
  }
 }
 if(at!==input.length||out.length!==2*(records.length+observation.length))throw Error("Incomplete native receipt");
 return out;
}
