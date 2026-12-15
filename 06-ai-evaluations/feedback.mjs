import {appendFileSync} from 'node:fs';
const [caseId,rating,...parts]=process.argv.slice(2);
if(!caseId||!['pass','fail'].includes(rating)||!parts.length)throw Error('Usage: node feedback.mjs CASE_ID pass|fail REASON');
appendFileSync('feedback.jsonl',JSON.stringify({caseId,rating,reason:parts.join(' '),timestamp:new Date().toISOString()})+'\n');
console.log('Feedback recorded locally.');
