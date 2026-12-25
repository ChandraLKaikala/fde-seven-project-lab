/** Fetch public GitHub commit evidence; fixed host, no keys and no private repository access. */
export function parseRepository(value){
 if(typeof value!=='string'||value.length>256)throw Error('Invalid repository');
 const raw=value.trim();let slug=raw;
 if(raw.startsWith('https://')){
  const u=new URL(raw);
  if(u.hostname!=='github.com'||u.username||u.password||u.port||u.search||u.hash)throw Error('Enter a public GitHub repository URL or owner/repository');
  slug=u.pathname.replace(/^\/|\/$/g,'');
 }
 const m=slug.match(/^([A-Za-z0-9-]{1,39})\/([A-Za-z0-9_.-]{1,100})$/);
 if(!m||m[2]==='.'||m[2]==='..')throw Error('Enter a public GitHub repository URL or owner/repository');
 const name=m[2].replace(/\.git$/,'');
 if(!name||name==='.'||name==='..')throw Error('Enter a public GitHub repository URL or owner/repository');
 return m[1]+'/'+name;
}
export async function repositoryEvidence(value,{fetcher=fetch,maxCommits=12}={}){
 if(!Number.isInteger(maxCommits)||maxCommits<1||maxCommits>12)throw Error('Expected 1 to 12 commits');
 const repo=parseRepository(value),base='https://api.github.com/repos/'+repo;
 const get=async(path,allow404=false)=>{
  const response=await fetcher(base+path,{headers:{Accept:'application/vnd.github+json'},signal:AbortSignal.timeout(15000),redirect:'error'});
  if(response.status===404&&allow404)return null;
  if(!response.ok)throw Error('Public GitHub API request failed ('+response.status+'); check repository or anonymous rate limits');
  return response.json();
 };
 const release=await get('/releases/latest',true);
 let rows,source,total;
 if(release!==null&&(typeof release?.tag_name!=='string'||!release.tag_name.trim()))throw Error('Invalid GitHub release data');
 if(release?.tag_name){
  const tag=String(release.tag_name);const comparison=await get('/compare/'+encodeURIComponent(tag)+'...HEAD?per_page='+maxCommits);
  rows=comparison?.commits;total=comparison?.total_commits;
  if(!Number.isSafeInteger(total)||total<0||!Array.isArray(rows)||total<rows.length||(total>0&&!rows.length))throw Error('Incomplete GitHub comparison');
  source='Commits after release '+tag;
 }else{
  rows=await get('/commits?per_page='+maxCommits);total=null;source='Recent commits (no published release found)';
 }
 if(!Array.isArray(rows))throw Error('GitHub returned an unexpected commit list');
 const input=rows.slice(0,maxCommits).map(c=>{
  const message = c?.commit?.message;
  if(typeof c?.sha!=='string'||!/^[a-f0-9]{12,64}$/i.test(c.sha)
     ||typeof message!=='string'||!message.split('\n')[0].trim())
   throw Error('GitHub returned incomplete commit evidence');
  return {id:c.sha.slice(0,12),message:message.split('\n')[0].slice(0,300)};
 });
 if(new Set(input.map(c=>c.id)).size!==input.length)throw Error('Ambiguous commit identifiers');
 return {repo,source,total,limit:maxCommits,input,expected:input.map(c=>c.message.replace(/^(feat|fix|docs|test|chore)(\([^)]*\))?!?:\s*/i,'').trim()),notice:total!==null&&total>input.length?'Showing a bounded subset, not a complete release changelog.':total===null?'Showing up to '+maxCommits+' recent commits.':null};
}
