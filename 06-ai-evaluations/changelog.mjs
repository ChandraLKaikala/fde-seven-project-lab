/** Reference changelog and provider-independent evaluation metrics. */
export const dataset=[
 {input:[{id:"a1",message:"feat: add PDF upload"},{id:"a2",message:"fix: reject invalid totals"}],expected:["PDF upload","reject invalid totals"]},
 {input:[{id:"b1",message:"docs: explain local setup"},{id:"b2",message:"test: cover vote endpoint"}],expected:["explain local setup","cover vote endpoint"]},
 {input:[{id:"c1",message:"fix: prevent duplicate votes"},{id:"c2",message:"feat: add profile page"}],expected:["prevent duplicate votes","add profile page"]},
 {input:[],expected:[]},
 {input:[{id:"d1",message:"feat: support OCR"}],expected:["support OCR"]}
];
const summary=c=>c.message.replace(/^(feat|fix|docs|test|chore)(\([^)]*\))?!?:\s*/i,"").trim();
const normalize=s=>s.toLowerCase().replace(/\s+/g,' ').replace(/[.!?]+$/,'').trim();
export function task(input){return input.map(c=>`- ${summary(c)} [${c.id}]`).join("\n")}
export function scorers({input,output}){
 const lines=String(output??'').split("\n").map(x=>x.trim()).filter(Boolean);
 const valid=new Map(input.map(c=>[c.id,normalize(summary(c))]));
 const matched=new Set(),seen=new Set();let supported=0,formatted=0;
 for(const line of lines){
   const m=line.match(/^(?:[-*]\s+)?(.+?)\s*\[([^\]]+)\]$/);
   if(/^[-] .+ \[[^\]]+\]$/.test(line))formatted++;
   if(m&&valid.has(m[2])&&!seen.has(m[2])&&normalize(m[1])===valid.get(m[2])){supported++;matched.add(m[2]);}
   if(m)seen.add(m[2]);
 }
 // Precision, coverage, and formatting are independent; duplicates cannot raise coverage.
 return {accuracy:lines.length?supported/lines.length:Number(input.length===0),
         completeness:input.length?matched.size/input.length:Number(lines.length===0),
         formatting:lines.length?formatted/lines.length:Number(input.length===0)};
}

// Keep the browser-local and HTTP experiment contracts identical.
export function validRun(body) {
  return ['reference','llm','regression'].includes(body.mode)
    && (body.variant === undefined || ['structured','compact'].includes(body.variant))
    && (body.repository === undefined || (typeof body.repository === 'string'
      && body.repository.trim().length > 0 && body.repository.length <= 256));
}

export function validFeedback(body, run) {
  return run?.id === body.run_id && run?.results.some(c => c.case_id === body.case_id)
    && ['pass','fail'].includes(body.rating) && typeof body.reason === 'string'
    && body.reason.trim().length >= 3 && body.reason.length <= 2000;
}

// Only numeric evidence belongs in the optional warehouse reconciliation.
export function scoreReport(run) {
  function scores({accuracy, completeness, formatting}) {
    if (![accuracy, completeness, formatting].every(n => Number.isFinite(n) && n >= 0 && n <= 1))
      throw Error('Invalid evaluation scores');
    return {accuracy, completeness, formatting};
  }
  const results = run.results.map(({case_id, scores: values}, i) => {
    if (case_id !== i + 1) throw Error('Invalid evaluation case sequence');
    return {id:case_id, scores:scores(values)};
  });
  return {cases:results.length, averages:scores(run.averages), results};
}
