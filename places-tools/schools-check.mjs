import fs from 'node:fs';import path from 'node:path';
const [,,dir,file,lat,lon,sq]=process.argv;fs.copyFileSync(process.env.PLACE_SEARCH,'/tmp/ps.mjs');
const {makeSearch,inOrder}=await import('/tmp/ps.mjs');
const s=await makeSearch(sq.split(',').map(x=>path.join(dir,x+'.json')).filter(f=>fs.existsSync(f)).map(f=>JSON.parse(fs.readFileSync(f))));
const box=sq.split(',').map(x=>x.split('_').map(Number));
const km=(a,b)=>Math.hypot((a.lat-b.latitude)*111.2,(a.lon-b.longitude)*111.2*Math.cos(a.lat*Math.PI/180));
const all=JSON.parse(fs.readFileSync(file)).filter(o=>o.status!=='Inactive'&&box.some(([a,b])=>Math.floor(o.lat*10)===a&&Math.floor(o.lon*10)===b));
let first=0,any=0,far=[];const ds=[];
for(const o of all){const q=o.name.replace(/\bEL$/,'Elementary').replace(/\bH S$/,'High School').replace(/\bEL\b/,'Elementary');const g=inOrder(s.find(q).found,{latitude:+lat,longitude:+lon});
 const w=q.toLowerCase().split(/[^a-z]+/).filter(x=>x.length>2);const like=p=>w.filter(x=>p.name.toLowerCase().includes(x)).length>=Math.min(2,w.length);
 const near=g.findIndex(p=>like(p)&&km(o,p.spot)<0.8);const named=g.find(like);
 if(near===0)first++;if(near>=0&&near<8){any++;ds.push(km(o,g[near].spot)*1000)}else console.log('NOT FOUND',o.k,o.name,'|',o.street,o.city,' -> ',g.slice(0,2).map(p=>p.name+' ('+(p.street||'-')+') '+km(o,p.spot).toFixed(1)+' km off').join(' ; '))}
ds.sort((a,b)=>a-b);console.log(`schools ${all.length}: first ${first}, in the top 8 at the right spot ${any}. usual gap to the federal spot ${Math.round(ds[ds.length>>1])} m, 90% within ${Math.round(ds[Math.floor(ds.length*.9)])} m`)
