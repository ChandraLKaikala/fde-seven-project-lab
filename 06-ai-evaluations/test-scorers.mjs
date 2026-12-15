import test from 'node:test';
import assert from 'node:assert/strict';
import {dataset,task,scorers} from './changelog.mjs';
test('every reference output passes',()=>{for(const c of dataset)assert.deepEqual(scorers({...c,output:task(c.input)}),{accuracy:1,completeness:1,formatting:1})});
test('empty, duplicate and fabricated answers are penalized',()=>{
 const c=dataset[0];
 assert.deepEqual(scorers({...c,output:''}),{accuracy:0,completeness:0,formatting:0});
 assert.deepEqual(scorers({...c,output:'- add PDF upload [a1]\n- add PDF upload [a1]'}),{accuracy:.5,completeness:.5,formatting:1});
 assert.equal(scorers({...c,output:'- fabricated [a1]'}).accuracy,0);
});
test('coverage and correctness are separate from formatting',()=>{
 const c=dataset[0];
 assert.deepEqual(scorers({...c,output:'* ADD PDF upload [a1]\n* reject invalid totals [a2]'}),{accuracy:1,completeness:1,formatting:0});
});
