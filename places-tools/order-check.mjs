// Whole-list order: every search must come back closest to furthest. node order-check.mjs "<App files>/place-search.js" [lists]
import fs from 'node:fs';
const code=process.argv[2],LISTS=process.argv[3]||'../places';fs.copyFileSync(code,'/tmp/po.mjs');const M=await import('/tmp/po.mjs?'+Date.now());
const near=['399_-1054','399_-1053','399_-1052','400_-1054','400_-1053','400_-1052'];const load=x=>JSON.parse(fs.readFileSync(LISTS+'/'+x+'.json'));
const s=await M.makeSearch(near.map(load));const HOME={latitude:39.985,longitude:-105.25};
const nm=x=>x.toLowerCase().normalize('NFD').replace(/[^a-z0-9]/g,'').replace(/^the/,'');
const all=[];for(const f of fs.readdirSync(LISTS)){if(f==='index.json')continue;const[a,b]=f.replace('.json','').split('_').map(Number);if(a<395||a>406||b<-1054||b>-1046)continue;const l=load(f.replace('.json',''));for(const p of l.places)if(p[6]>=0)all.push({name:p[0],street:p[5]+' '+l.streets[p[6]][0],city:l.towns[p[7]][0],state:'Colorado',zip:l.towns[p[7]][1],spot:{latitude:a/10+p[1]/1e5,longitude:b/10+p[2]/1e5},near:near.includes(f.replace('.json','')),kind:l.kinds[p[3]]})}
const c=new Map();for(const p of all){const k=nm(p.name);if(!c.has(k))c.set(k,[]);c.get(k).push(p)}
const chains=[...c.values()].filter(v=>v.length>=3&&v.some(p=>p.near)&&nm(v[0].name).length>3&&!/^(boulder|colorado|louisville|superior|lafayette)$/.test(nm(v[0].name)));
const byStart=new Map();for(const p of all){const k=nm(p.name).slice(0,4);if(!byStart.has(k))byStart.set(k,[]);byStart.get(k).push(p)}
const down=(g)=>g.some((p,i)=>i&&p.miles<g[i-1].miles);
const d=(p)=>Math.hypot((p.spot.latitude-HOME.latitude)*69.1,(p.spot.longitude-HOME.longitude)*69.1*Math.cos(40/57.3));
let bad=0,rows=0,late=0,gone=0,extra=0;const ex=[];
for(const v of chains){const q=v[0].name.toLowerCase(),k=nm(q);
 const pool=(byStart.get(k.slice(0,4))||[]).filter(p=>nm(p.name).startsWith(k)).sort((a,b)=>d(a)-d(b));
 const srv=pool.filter(p=>!p.near).slice(0,10).concat(pool.filter(p=>p.near).slice(0,5)).map(({name,street,city,state,zip,spot})=>({name,street,city,state,zip,spot}));
 const g=M.inOrder([...s.find(q).found,...M.scorePlaces(q,srv)],HOME);rows+=g.length;
 if(down(g)){bad++;ex.push('ORDER '+q+': '+g.slice(0,8).map(p=>p.name+' '+p.miles.toFixed(1)).join(' ; '))}
 const nearest=pool.find(p=>nm(p.name)===k);const at=g.findIndex(p=>Math.abs(p.miles-d(nearest))<0.17&&nm(p.name).slice(0,4)===k.slice(0,4));
 if(at<0){gone++;ex.push('GONE '+q+' nearest '+d(nearest).toFixed(1)+': '+g.slice(0,5).map(p=>p.name+' '+p.miles.toFixed(1)).join(' ; '))}else if(at>0){late++;extra+=at;if(at>2)ex.push('AFTER '+at+' '+q+': '+g.slice(0,6).map(p=>p.name+' '+p.miles.toFixed(1)).join(' ; '))}}
console.log(`businesses with 3 or more locations: ${chains.length}, rows ${rows}. Lists out of order: ${bad}. Nearest location missing: ${gone}. Something else closer above it: ${late}`);
const qs=[...['queries-outside.txt'],...['queries.txt','queries-fresh.txt'].map(f=>f)].flatMap(f=>fs.readFileSync(f,'utf8').split('\n').filter(l=>l.includes(' => ')).map(l=>l.split(' => ')[0]));
let b2=0;for(const q of qs)if(down(M.inOrder(s.find(q).found,HOME)))b2++;console.log(`typed searches ${qs.length}, lists out of order ${b2}`);
console.log(ex.slice(0,+process.argv[4]||10).join('\n'));
