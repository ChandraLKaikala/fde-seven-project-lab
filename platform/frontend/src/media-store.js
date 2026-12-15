const database=()=>new Promise((resolve,reject)=>{
 const req=indexedDB.open('fde-media-v1',1);
 req.onupgradeneeded=()=>req.result.createObjectStore('videos',{keyPath:'id'});
 req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);
});
async function operation(mode,fn){
 const db=await database();
 try{return await new Promise((resolve,reject)=>{
  const transaction=db.transaction('videos',mode),store=transaction.objectStore('videos'),request=fn(store);
  transaction.oncomplete=()=>resolve(request.result);transaction.onerror=()=>reject(transaction.error);transaction.onabort=()=>reject(transaction.error);
 })}finally{db.close()}
}
export async function mediaList(){return (await operation('readonly',s=>s.getAll())).map(({blob,...meta})=>meta)}
export async function mediaAdd(title,file){
 if(!file||file.size>10*1024*1024||file.size<12||!(/\.(mp4|webm)$/i.test(file.name))||title.trim().length<3||title.length>150)throw Error('Title 3–150 characters and MP4/WebM <=10 MB required');
 const bytes=new Uint8Array(await file.slice(0,12).arrayBuffer()),mp4=/\.mp4$/i.test(file.name);
 if(mp4&&String.fromCharCode(...bytes.slice(4,8))!=='ftyp'||!mp4&&[26,69,223,163].some((v,i)=>bytes[i]!==v))throw Error('Video header does not match format');
 if((await mediaList()).length>=50)throw Error('Media catalog limit: 50 videos');
 const row={id:crypto.randomUUID(),title:title.trim(),type:mp4?'video/mp4':'video/webm',size:file.size,blob:new Blob([file],{type:mp4?'video/mp4':'video/webm'})};
 await operation('readwrite',s=>s.add(row));const {blob,...meta}=row;return meta;
}
export async function mediaURL(id){
 const row=await operation('readonly',s=>s.get(id));if(!row)throw Error('Video not found');return URL.createObjectURL(row.blob);
}
