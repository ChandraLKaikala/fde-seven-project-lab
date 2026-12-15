import{dataset,task,scorers}from './changelog.mjs';
import{writeFileSync,appendFileSync}from'node:fs';
const regression=process.argv.includes('--regression');
const results=dataset.map((c,i)=>{let start=performance.now();let output=task(c.input);if(regression&&i===0)output='- Added amazing new feature [fabricated]';return{id:i+1,input:c.input,output,latencyMs:performance.now()-start,scores:scorers({...c,output})}});
const averages=Object.fromEntries(['accuracy','completeness','formatting'].map(k=>[k,results.reduce((s,r)=>s+r.scores[k],0)/results.length]));
const report={timestamp:new Date().toISOString(),mode:regression?'intentional_regression':'local_baseline',cases:results.length,averages,results};
console.log(JSON.stringify(report,null,2));writeFileSync('eval-report.json',JSON.stringify(report,null,2));appendFileSync('trace.jsonl',results.map(r=>JSON.stringify({...r,experiment:report.timestamp})).join('\n')+'\n');
if(Object.values(averages).some(v=>v<1))process.exitCode=1;
