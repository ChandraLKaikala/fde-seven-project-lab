/** Pure local changelog task and scorers. No provider calls needed. */
export const dataset=[
 {input:[{id:"a1",message:"feat: add PDF upload"},{id:"a2",message:"fix: reject invalid totals"}],expected:["PDF upload","reject invalid totals"]},
 {input:[{id:"b1",message:"docs: explain local setup"},{id:"b2",message:"test: cover vote endpoint"}],expected:["explain local setup","cover vote endpoint"]},
 {input:[{id:"c1",message:"fix: prevent duplicate votes"},{id:"c2",message:"feat: add profile page"}],expected:["prevent duplicate votes","add profile page"]},
 {input:[],expected:[]},
 {input:[{id:"d1",message:"feat: support OCR"}],expected:["support OCR"]}
];
export function task(input){
 return input.map(c=>`- ${c.message.replace(/^(feat|fix|docs|test|chore): /i,"")} [${c.id}]`).join("\n");
}
export function scorers({input,expected,output}){
 const lines=output.split("\n").filter(Boolean);
 const ids=lines.map(x=>x.match(/\[([^\]]+)\]$/)?.[1]);
 const allowed=new Set(input.map(x=>x.id));
 return { accuracy:lines.every((line,i)=>allowed.has(ids[i])&&input.some(c=>c.id===ids[i]&&line===task([c])))?1:0,
 completeness:expected.length?expected.filter(s=>output.includes(s)).length/expected.length:Number(lines.length===0),
 formatting:lines.every(x=>/^- .+ \[[^\]]+\]$/.test(x))?1:0 };
}
