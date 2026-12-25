import test from 'node:test';
import assert from 'node:assert/strict';
import {parseRepository,repositoryEvidence} from './github-changelog.mjs';
test('strict public GitHub repository identifiers',()=>{
 assert.equal(parseRepository('https://github.com/demo/project.git'),'demo/project');
 for(const invalid of ['https://evil.example/x/y','https://github.com/demo/project?secret=x','demo/../other','https://github.com@evil.example/demo/project'])assert.throws(()=>parseRepository(invalid));
});
test('fetches releases and commits using fixed GitHub API, retains evidence',async()=>{
 const urls=[];const fetcher=async url=>{urls.push(url);return {ok:true,status:200,json:async()=>url.endsWith('/releases/latest')?{tag_name:'v1.0'}:{total_commits:14,commits:[{sha:'1234567890abcdef',commit:{message:'feat: add PDF support\nDetails'}}]}}};
 const result=await repositoryEvidence('demo/proj',{fetcher});
 assert.equal(result.source,'Commits after release v1.0');
 assert.equal(result.input[0].id,'1234567890ab');
 assert.equal(result.expected[0],'add PDF support');
 assert.match(result.notice,/subset/);assert.match(urls[1],/compare\/v1.0\.\.\.HEAD/);
});
test('fallback when repository has no published release',async()=>{
 const fetcher=async url=>url.endsWith('/releases/latest')?{status:404,ok:false}:{status:200,ok:true,json:async()=>[]};
 const result=await repositoryEvidence('demo/proj',{fetcher});
 assert.deepEqual(result.input,[]);assert.match(result.source,/no published release/);
});

test('malformed GitHub responses cannot become perfect empty benchmarks',async()=>{
 const response=data=>({ok:true,json:async()=>data});
 for(const data of [{total_commits:2,commits:[]},{total_commits:1,commits:[{}]},
                    {total_commits:'1',commits:[]},{total_commits:0,commits:[{}]}]){
  const fetcher=async url=>response(url.endsWith('/releases/latest')?{tag_name:'v1'}:data);
  await assert.rejects(repositoryEvidence('demo/repo',{fetcher}),/GitHub/);
 }
 await assert.rejects(repositoryEvidence('demo/repo',{maxCommits:999}),/12 commits/);
 assert.throws(()=>parseRepository(['demo/repo']));
});
